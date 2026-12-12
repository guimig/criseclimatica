"""Actual Chromium checks for topic navigation and rich station data (CI only)."""
from contextlib import ExitStack
from ui_evidence import capture, failure_capture, failure_evidence
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'src')]
from build_site import build
from ui_dashboard import server, OUTPUT
from ui_style_system import check_style_system


def datasets():
    with tempfile.TemporaryDirectory() as directory:
        target=Path(directory)/'site'
        build(target,fixture=ROOT/'tests/fixtures/open_meteo.json',station_fixture=ROOT/'tests/fixtures/inmet_catalog.json')
        result={str(p.relative_to(target)):json.loads(p.read_text()) for p in (target/'data').rglob('*.json')}
    # Test interception only: no synthetic dataset is written to the site.
    for data in result.values():
        if isinstance(data,dict):
            data.pop('fixture_mode',None)
            # Most tests deliberately alter collection clocks independently;
            # use the legacy contract here, and test artifact identity separately.
            data.pop('publication_at',None)
    stamp=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    # The model fixture has fixed historical timestamps. Move only test model
    # references forward so that a current-view interaction can be exercised.
    anchor=datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)
    iso=lambda t:t.isoformat().replace('+00:00','Z')
    for path,model in result.items():
        if path.startswith('data/places/'):
            model['current']['time']=iso(anchor)
            for index,row in enumerate(model['hourly']):row['time']=iso(anchor+timedelta(hours=index))
            for index,row in enumerate(model['daily']):row['time']=(anchor+timedelta(days=index)).date().isoformat()
    for place in result['data/latest.json']['locations']:
        if place.get('current'):place['current']['time']=iso(anchor)
    catalog=[{'code':code,'name':name,'municipality':'Araquari','latitude':-26.37,'longitude':-48.72,'readings':[]}
             for code,name in [('420130701A','Rainha'),('420130702A','Porto Grande'),('420130704A','Centro')]]
    rain=result['data/cemaden.json'];rain.update(status='available',checked_at=stamp)
    for place in rain['locations']:
        place['status']='available' if place['location_id']=='araquari' else 'no_recent_data'
        place['stations']=[{'code':station['code'],'observed_at':stamp,
                            **{f'rain_{h}h_mm':round(value+h/10,1) for h in (1,3,6,12,24,48,72,96,120)}}
                           for station,value in zip(catalog,[0,14,15.2])] if place['location_id']=='araquari' else []
    sensors=result['data/cemaden_sensors.json'];sensors.update(status='available',checked_at=stamp,stations=catalog)
    return result


def main():
    from playwright.sync_api import sync_playwright
    data=datasets();OUTPUT.mkdir(exist_ok=True)
    from observatorio.defesa_civil_sc import event_window
    from zoneinfo import ZoneInfo
    now=datetime.now(timezone.utc);start=now-timedelta(hours=3)
    local=start.astimezone(ZoneInfo('America/Sao_Paulo'))
    alert={'title':'ATENÇÃO – '+local.strftime('%d/%m %H:%M')+' – Temporais nas próximas 2 horas.',
           'url':'https://www.defesacivil.sc.gov.br/'+local.strftime('%Y/%m/%d')+'/aviso-ui/',
           'published_at':(start+timedelta(minutes=4)).isoformat(),'category':'alerta_publicado',
           'mentioned_location_ids':['araquari'],'summary':'Resumo de teste.',
           'assessment_text':'Temporais para os municípios de Araquari e Joinville nas próximas 2 horas.',
           'validity_status':'not_verified_from_publication_date'}
    alert['event_window']=event_window(alert)
    monitor={'title':'Monitoramento Meteorológico DC/SC','url':'https://www.defesacivil.sc.gov.br/'+local.strftime('%Y/%m/%d')+'/monitor-ui/',
             'published_at':now.isoformat(),'category':'monitoramento_publicado','mentioned_location_ids':[],
             'regional_references':['state_context_not_municipal_confirmation'],
             'summary':'Contexto regional de teste.','assessment_text':'Informações regionais para Santa Catarina.',
             'validity_status':'not_verified_from_publication_date'}
    data['data/defesa_civil_sc.json'].update(status='available',checked_at=now.isoformat(),last_successful_check=now.isoformat(),publications=[alert,monitor])
    with server() as url,sync_playwright() as playwright, ExitStack() as evidence:
        browser=playwright.chromium.launch()
        evidence.enter_context(failure_evidence(browser, "details"))
        for width,height in [(1440,1100),(768,1050),(390,844),(320,900)]:
            context=browser.new_context(viewport={'width':width,'height':height},color_scheme='light')
            requests=[]
            def route_data(route):
                name=route.request.url.split('/data/')[-1].split('?')[0]
                requests.append(name)
                route.fulfill(content_type='application/json',body=json.dumps(data.get('data/'+name,{})))
            context.route('**/data/**',route_data)
            page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.clock.install(time=now)
            try:
                page.goto(url+'dados.html#cemaden-title')
                page.locator('#cemaden-data .rain-station').first.wait_for()
                page.wait_for_function('!state.topicLoading')
                assert all(name in requests for name in ('cemaden.json','cemaden_sensors.json','observations.json','rain_gauges.json')),requests
                assert not any(name in requests for name in ('analysis.json','coverage.json','notice_history.json','history.json','stations.json','places/araquari.json','forecast_comparison.json')),requests
                assert 'campus_station.json' in requests,requests
                assert page.get_by_role('tab',name='Medições',exact=True).get_attribute('aria-selected')=='true'
                assert page.locator('[data-explore-panel]:visible').count()==1
                assert page.locator('#cemaden-data .rain-station').count()==3
                assert 'Rainha' in page.locator('#cemaden-data').inner_text()
                assert '420130701A' in page.locator('#cemaden-data').inner_text() # retained in the detailed area
                extra=page.locator('#cemaden-data .accumulation-more').first
                assert not extra.get_attribute('open')
                extra.locator('summary').click()
                assert '120H' in extra.inner_text()
                extra.locator('summary').click()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Details overflow'
                capture(page, path=str(OUTPUT/f'details-observations-light-{width}.png'),full_page=True)
                page.locator('#theme-toggle').click()
                capture(page, path=str(OUTPUT/f'details-observations-dark-{width}.png'),full_page=True)
                # First visit requests topic dependencies; revisits reuse the same publication.
                for name in ['Visão geral','Previsões','Avisos','Histórico e redes','Fontes','Medições']:
                    page.get_by_role('tab',name=name,exact=True).click()
                    page.wait_for_function('!state.topicLoading')
                    assert page.locator('[data-explore-panel]:visible').count()==1
                    assert page.locator('[data-explore-panel]:visible').get_attribute('aria-busy')=='false'
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),name+' overflow'
                    for theme in ('light','dark'):
                        if page.locator('html').get_attribute('data-theme')!=theme:page.locator('#theme-toggle').click()
                        check_style_system(page)
                        # Reveal nested controls as well as the collapsed topic view.
                        panel=page.locator('[data-explore-panel]:visible')
                        panel.locator('details').evaluate_all("els=>els.forEach(el=>el.open=true)")
                        check_style_system(page)
                        capture(page, path=str(OUTPUT/f'style-{page.locator("[data-explore-panel]:visible").get_attribute("data-explore-panel")}-{theme}-{width}.png'),full_page=True)
                        panel.locator('details').evaluate_all("els=>els.forEach(el=>el.open=false)")
                before=requests.count('cptec.json')
                page.get_by_role('tab',name='Previsões',exact=True).click()
                page.locator('#chart svg').wait_for()
                page.wait_for_function('!state.topicLoading')
                assert requests.count('cptec.json')==before
                assert requests.count('cemaden.json')==1,requests
                hint=page.locator('.chart-panel .chart-hint').inner_text()
                assert all(key in hint for key in ('Tab','setas','Enter','Esc')),hint
                page.locator('#chart svg').focus();page.keyboard.press('Home')
                assert page.locator('#detail-chart-tooltip').is_visible()
                page.locator('#location-select').select_option('joinville')
                assert 'Joinville' in page.locator('#place-title').inner_text()
                assert 'Araquari' in page.locator('#place-subtitle').inner_text()
                page.locator('#location-select').select_option('araquari')
                page.get_by_role('tab',name='Avisos',exact=True).click()
                page.get_by_role('tab',name='Avisos',exact=True).focus()
                assert page.locator('#explore-tabs').get_attribute('aria-orientation')==('horizontal' if width<=900 else 'vertical')
                page.keyboard.press('ArrowDown' if width<=900 else 'ArrowRight')
                assert page.get_by_role('tab',name='Avisos',exact=True).get_attribute('aria-selected')=='true'
                page.keyboard.press('ArrowRight' if width<=900 else 'ArrowDown')
                assert page.get_by_role('tab',name='Histórico e redes',exact=True).get_attribute('aria-selected')=='true'
                assert page.evaluate("document.activeElement.id")=='tab-history'
                selected_url=page.url
                page.locator('a.skip-link').focus();page.keyboard.press('Enter')
                assert page.evaluate("document.activeElement.id")=='main'
                assert page.url==selected_url
                assert page.get_by_role('tab',name='Histórico e redes',exact=True).get_attribute('aria-selected')=='true'
                assert page.locator('[data-explore-panel]:visible').count()==1
                page.go_back()
                assert page.get_by_role('tab',name='Avisos',exact=True).get_attribute('aria-selected')=='true'
                page.goto(url+'dados.html#defesa-title')
                page.locator('#defesa-list .defesa-entry').first.wait_for()
                assert page.locator('#defesa-list .defesa-entry').count()==2
                assert 'encerrada' in page.locator('#defesa-list').inner_text()
                assert 'Contexto regional; abrangência municipal não confirmada' in page.locator('#defesa-list').inner_text()
                full=page.locator('#defesa-list .defesa-entry details').first
                assert not full.evaluate('el=>el.open')
                full.locator('summary').click()
                assert 'para os municípios de Araquari' in full.inner_text()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.goto(url+'dados.html#archive-title')
                page.locator('#archive-title').wait_for(state='visible')
                assert page.get_by_role('tab',name='Histórico e redes',exact=True).get_attribute('aria-selected')=='true'
                assert page.locator('#archive-title').evaluate("el=>el.closest('details').open")
                page.goto(url+'dados.html#not-a-section')
                assert page.get_by_role('tab',name='Visão geral',exact=True).get_attribute('aria-selected')=='true'
                assert not errors,errors
            except Exception:
                failure_capture(page, f'details-{width}', full_page=True)
                raise
            finally:
                context.close()
        browser.close()
    print('Detailed UX passed: preserved anchors and station values, progressive disclosure, six topics, municipality selection, keyboard, history/back, chart interaction, mobile and dark/light layouts.')


if __name__=='__main__':main()
