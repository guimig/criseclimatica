import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch, MagicMock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from check_refresh import documentation_only_push, refresh_needed, main, KIND

NOW=datetime(2026,11,8,14,tzinfo=timezone.utc)


class RefreshScheduleTests(unittest.TestCase):
    def sample(self,age=10):
        return {'schema_version':1,'kind':KIND,'generated_at':(NOW-timedelta(minutes=age)).isoformat(),
                'valid_until':(NOW+timedelta(hours=2)).isoformat()}

    def test_fresh_publication_skips_but_missed_triggers_are_reconciled(self):
        self.assertFalse(refresh_needed(self.sample(),NOW))
        self.assertFalse(refresh_needed(self.sample(24),NOW))
        self.assertTrue(refresh_needed(self.sample(25),NOW))
        self.assertTrue(refresh_needed(self.sample(300),NOW))

    def test_missing_invalid_synthetic_or_expired_never_skip(self):
        for d in [None,{},self.sample(-11),{**self.sample(),'fixture_mode':True},
                  {**self.sample(),'generated_at':'2026-11-08T13:55:00'},
                  {**self.sample(),'valid_until':NOW.isoformat()}]:
            with self.subTest(data=d):self.assertTrue(refresh_needed(d,NOW))

    def test_failed_probe_collects_and_force_does_not_probe(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'output'
            with patch('sys.argv',['check_refresh','--github-output',str(path)]), patch('check_refresh.urlopen',side_effect=OSError('network')):
                main()
            self.assertEqual(path.read_text(),'refresh=true\n')
            path.unlink()
            with patch('sys.argv',['check_refresh','--force','true','--github-output',str(path)]),patch('check_refresh.urlopen') as fetch:
                main();fetch.assert_not_called()
            self.assertEqual(path.read_text(),'refresh=true\n')

    def test_successful_fresh_probe_outputs_skip(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'output'
            response=MagicMock();response.__enter__.return_value.read.return_value=json.dumps(self.sample()).encode()
            with patch('sys.argv',['check_refresh','--github-output',str(path)]),patch('check_refresh.urlopen',return_value=response),patch('check_refresh.datetime') as clock:
                clock.now.return_value=NOW;clock.fromisoformat.side_effect=datetime.fromisoformat
                main()
            self.assertEqual(path.read_text(),'refresh=false\n')


    def test_documentation_only_git_diff_and_fail_open(self):
        with tempfile.TemporaryDirectory() as directory:
            repo=Path(directory)
            def git(*args):
                return subprocess.check_output(['git','-C',str(repo),*args],
                                               stderr=subprocess.DEVNULL,timeout=10).decode().strip()
            def commit(message):
                git('add','-A')
                git('-c','user.name=Test','-c','user.email=test@example.invalid',
                    '-c','commit.gpgsign=false','commit','-m',message)
                return git('rev-parse','HEAD')
            git('init')
            (repo/'docs').mkdir()
            (repo/'web').mkdir()
            (repo/'docs'/'guide.md').write_text('one')
            (repo/'web'/'index.html').write_text('site')
            first=commit('initial')
            (repo/'docs'/'guide.md').write_text('two')
            (repo/'docs'/'guide with spaces.md').write_text('new')
            doc=commit('only documentation')
            self.assertTrue(documentation_only_push(first,doc,repo=repo))
            self.assertFalse(documentation_only_push(doc,doc,repo=repo))
            self.assertFalse(documentation_only_push('0'*40,doc,repo=repo))
            self.assertFalse(documentation_only_push('f'*40,doc,repo=repo))
            self.assertFalse(documentation_only_push('--invalid',doc,repo=repo))
            self.assertFalse(documentation_only_push(first,first,repo=repo))
            (repo/'web'/'index.html').write_text('changed')
            (repo/'docs'/'guide.md').write_text('three')
            mixed=commit('mixed')
            self.assertFalse(documentation_only_push(doc,mixed,repo=repo))
            self.assertFalse(documentation_only_push(first,doc,repo=repo))  # wrong HEAD
            (repo/'web'/'index.html').rename(repo/'docs'/'moved.md')
            moved=commit('rename from production')
            self.assertFalse(documentation_only_push(mixed,moved,repo=repo))
            (repo/'docs'/'schema.json').write_text('{}')
            nonmarkdown=commit('not Markdown')
            self.assertFalse(documentation_only_push(moved,nonmarkdown,repo=repo))
            with patch('check_refresh.subprocess.check_output',side_effect=subprocess.TimeoutExpired('git',5)):
                self.assertFalse(documentation_only_push(moved,nonmarkdown,repo=repo))

    def test_documentation_push_uses_existing_freshness_check_only_when_proven(self):
        args=['check_refresh','--force','true','--push-before','a'*40,'--push-after','b'*40]
        for proof,age,expired,network_failure,expected in [
                (True,10,False,False,False),
                (True,25,False,False,True),
                (True,10,True,False,True),
                (True,10,False,True,True),
                (False,10,False,False,True)]:
            with self.subTest(proof=proof,age=age,expired=expired,network_failure=network_failure):
                with tempfile.TemporaryDirectory() as directory:
                    path=Path(directory)/'output'
                    sample=self.sample(age)
                    if expired:sample['valid_until']=NOW.isoformat()
                    response=MagicMock()
                    response.__enter__.return_value.read.return_value=json.dumps(sample).encode()
                    with patch('sys.argv',args+['--github-output',str(path)]), \
                            patch('check_refresh.documentation_only_push',return_value=proof), \
                            patch('check_refresh.urlopen',return_value=response,
                                  side_effect=OSError('network') if network_failure else None) as fetch, \
                            patch('check_refresh.datetime') as clock:
                        clock.now.return_value=NOW
                        clock.fromisoformat.side_effect=datetime.fromisoformat
                        main()
                    self.assertEqual(path.read_text(),f'refresh={str(expected).lower()}\n')
                    if proof:fetch.assert_called_once()
                    else:fetch.assert_not_called()

    def test_external_dispatch_always_collects_and_schedule_is_backup(self):
        workflow=(ROOT/'.github/workflows/pages.yml').read_text()
        self.assertIn("cron: '7,37 * * * *'", workflow)
        self.assertIn("PUSH_BEFORE: ${{ github.event_name == 'push' && github.event.before || '' }}",workflow)
        self.assertIn("PUSH_AFTER: ${{ github.event_name == 'push' && github.sha || '' }}",workflow)
        self.assertIn('--push-before "$PUSH_BEFORE" --push-after "$PUSH_AFTER"',workflow)
        self.assertIn('fetch-depth: 2',workflow)
        self.assertIn("--force \"${{ github.event_name != 'schedule' }}\"",workflow)
        self.assertTrue(refresh_needed(self.sample(200),NOW))
        self.assertTrue(refresh_needed({**self.sample(), 'valid_until':NOW.isoformat()},NOW))

    def test_dashboard_limit_matches_staged_and_contingency_read(self):
        from observatorio.data_budget import RECOVERY_LIMITS,DASHBOARD_MAX_BYTES
        self.assertEqual(RECOVERY_LIMITS['dashboard.json'],DASHBOARD_MAX_BYTES)
        with tempfile.TemporaryDirectory() as directory:
            response=MagicMock()
            response.__enter__.return_value.read.return_value=b' '* (DASHBOARD_MAX_BYTES+1)
            path=Path(directory)/'out'
            with patch('sys.argv',['check_refresh','--github-output',str(path)]),patch('check_refresh.urlopen',return_value=response):
                main()
            response.__enter__.return_value.read.assert_called_once_with(DASHBOARD_MAX_BYTES+1)
            self.assertEqual(path.read_text(),'refresh=true\n')

    def test_probe_url_has_a_new_clock_key(self):
        with tempfile.TemporaryDirectory() as directory:
            response=MagicMock();response.__enter__.return_value.read.return_value=json.dumps(self.sample()).encode()
            with patch('sys.argv',['check_refresh','--github-output',str(Path(directory)/'out')]),patch('check_refresh.urlopen',return_value=response) as fetch:
                main()
            self.assertRegex(fetch.call_args.args[0].full_url,r'dashboard\.json\?check_at=\d+$')

    def test_repeated_build_and_deploy_use_the_same_attempt_artifact(self):
        workflow=(ROOT/'.github/workflows/pages.yml').read_text()
        self.assertIn('artifact_name: github-pages-${{ github.run_attempt }}',workflow)
        self.assertIn('name: github-pages-${{ github.run_attempt }}',workflow)
        self.assertIn('artifact_name: ${{ needs.build.outputs.artifact_name }}',workflow)


if __name__=='__main__':unittest.main()
