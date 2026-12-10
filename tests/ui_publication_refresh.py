"""Real browser regression for automatic refresh and transient outages."""
from contextlib import ExitStack
from ui_evidence import failure_evidence
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from ui_dashboard import fixture, server
from ui_details import datasets
from ui_forecasts import comparison_fixture


def main():
    from playwright.sync_api import sync_playwright
    data=fixture();offline=False;fail_history=True;counts={}
    def route(request):
        name=request.request.url.split('/')[-1].split('?')[0]
        counts[name]=counts.get(name,0)+1
        if fail_history and name=='observation_history.json':
            request.abort('internetdisconnected');return
        if offline and name=='latest.json':
            request.abort('internetdisconnected');return
        request.fulfill(content_type='application/json',body=json.dumps(data[name]))
    with server() as url,sync_playwright() as p, ExitStack() as evidence:
        browser=p.chromium.launch()
        evidence.enter_context(failure_evidence(browser, "publication_refresh"))
        # A new visitor may arrive while CDN edges serve different artifacts.
        # Reproduce a transient mismatch/network failure and a persistent first
        # load failure; none may be mislabeled as an expired measurement.
        for scenario in ('identity', 'network', 'persistent'):
            cold_data=fixture();cold_counts={};recover=False
            version=cold_data['latest.json']['generated_at']
            for payload in cold_data.values():payload['publication_at']=version
            cold_context=browser.new_context(viewport={'width':390,'height':844})
            def cold_route(request):
                name=request.request.url.split('/')[-1].split('?')[0]
                cold_counts[name]=cold_counts.get(name,0)+1
                if name=='dashboard.json' and not recover and (scenario=='persistent' or cold_counts[name]==1):
                    if scenario!='identity':
                        request.abort('internetdisconnected');return
                    request.fulfill(content_type='application/json',body=json.dumps({**cold_data[name],'publication_at':'2000-01-01T00:00:00Z'}));return
                request.fulfill(content_type='application/json',body=json.dumps(cold_data[name]))
            cold_context.route('**/data/*.json*',cold_route)
            cold=cold_context.new_page();cold.clock.install(time=datetime.now(timezone.utc));cold.goto(url)
            if scenario=='persistent':
                cold.wait_for_function("document.getElementById('level-title').textContent==='Dados indisponíveis'")
                assert 'preservada' not in cold.locator('#publication-status').inner_text()
                assert 'perdeu validade' not in cold.locator('#level-reason').inner_text()
                recover=True;cold.clock.fast_forward(61000)
            cold.wait_for_function("document.getElementById('forecast-value').textContent.includes('18,0')")
            assert cold_counts['dashboard.json']>=2
            assert cold.locator('#publication-status').is_hidden()
            cold_context.close()
        page=browser.new_page(viewport={'width':390,'height':844})
        page.clock.install(time=datetime.now(timezone.utc))
        page.route('**/data/*.json*',route)
        page.goto(url)
        page.wait_for_function("document.getElementById('forecast-value').textContent.includes('18,0')")
        assert page.evaluate('panel.incompleteHistory&&panel.history===null')
        fail_history=False
        page.clock.fast_forward(61000)
        page.wait_for_function('!panel.incompleteHistory&&panel.history!==null')
        initial=counts.get('dashboard.json',0)
        page.clock.fast_forward(61000)
        page.wait_for_function('!panel.loading')
        assert counts.get('dashboard.json',0)==initial
        stamp=(datetime.now(timezone.utc)+timedelta(minutes=1)).isoformat().replace('+00:00','Z')
        for name in data:data[name]['generated_at']=stamp
        data['dashboard.json']['forecast']['rain']['total_mm']=23
        page.locator('#chart-range').select_option('72')
        page.clock.fast_forward(61000)
        page.wait_for_function("document.getElementById('forecast-value').textContent.includes('23,0')")
        assert page.locator('#chart-range').input_value()=='72'
        offline=True
        page.clock.fast_forward(61000)
        page.wait_for_function("document.getElementById('publication-status').textContent.includes('Falha')")
        assert '23,0' in page.locator('#forecast-value').inner_text()
        # Manual refresh also preserves the previous publication during failure.
        page.locator('#refresh').click()
        page.wait_for_function('!panel.loading')
        assert '23,0' in page.locator('#forecast-value').inner_text()
        offline=False
        page.clock.fast_forward(61000)
        page.wait_for_function("document.getElementById('publication-status').hidden")
        # Captions must age while an offline tab stays open, without requiring
        # an interaction to repaint the historical charts.
        offline=True
        page.clock.fast_forward(3*3600000+61000)
        page.wait_for_function("document.getElementById('chart-caption').textContent.includes('Publicação desatualizada')")
        # The detailed multi-model comparison has an independent loader. It
        # must follow publication changes too, retaining the chosen controls.
        details=datasets();comp=comparison_fixture(details['data/latest.json']['generated_at']);fail_cemaden=True
        details['data/forecast_comparison.json']=comp
        context=browser.new_context(viewport={'width':1440,'height':1000})
        def detailed_route(request):
            key='data/'+request.request.url.split('/data/')[-1].split('?')[0]
            if fail_cemaden and key=='data/cemaden.json':
                request.abort('internetdisconnected');return
            request.fulfill(content_type='application/json',body=json.dumps(details.get(key,{})))
        context.route('**/data/**',detailed_route)
        detail=context.new_page();detail.clock.install(time=datetime.now(timezone.utc))
        detail.goto(url+'dados.html#cemaden-title')
        detail.wait_for_function('!state.topicLoading&&state.incompletePublication')
        fail_cemaden=False
        detail.clock.fast_forward(61000)
        detail.wait_for_function('state.cemaden!==null&&!state.incompletePublication')
        # Same publication, one failed secondary request: keep the valid cache
        # but continue retrying until that component has been verified again.
        # A secondary response from another artifact is not accepted even if
        # its individual measurement dates still look recent.
        version=details['data/latest.json']['generated_at']
        for payload in details.values():payload['publication_at']=version
        details['data/cemaden.json']['publication_at']='2000-01-01T00:00:00Z'
        detail.locator('#reload').click()
        detail.wait_for_function('state.incompletePublication')
        assert detail.evaluate('state.cemaden!==null') # verified same-version cache
        details['data/cemaden.json']['publication_at']=version
        detail.clock.fast_forward(61000)
        detail.wait_for_function('!state.incompletePublication')
        # Return to the legacy fixture contract for the independent clock tests.
        for payload in details.values():payload.pop('publication_at',None)
        fail_cemaden=True
        detail.locator('#reload').click()
        detail.wait_for_function('state.incompletePublication')
        assert detail.evaluate('state.cemaden!==null')
        assert detail.locator('#cemaden-data .rain-station').count()==3
        fail_cemaden=False
        detail.clock.fast_forward(61000)
        detail.wait_for_function('!state.incompletePublication')
        detail.get_by_role('tab',name='Previsões',exact=True).click()
        detail.locator('#model-comparison svg.weather-chart').wait_for()
        detail.get_by_label('Variável da comparação',exact=True).select_option('gust_kmh')
        detail.get_by_label('Período da comparação',exact=True).select_option('72')
        newer=(datetime.now(timezone.utc)+timedelta(minutes=1)).isoformat().replace('+00:00','Z')
        details['data/latest.json']['generated_at']=newer
        replacement=comparison_fixture(newer);replacement['cptec']['locality']='Araquari · nova publicação'
        details['data/forecast_comparison.json']=replacement
        detail.clock.fast_forward(61000)
        detail.wait_for_function("document.getElementById('model-comparison').textContent.includes('Araquari · nova publicação')")
        assert detail.get_by_label('Variável da comparação',exact=True).input_value()=='gust_kmh'
        assert detail.get_by_label('Período da comparação',exact=True).input_value()=='72'
        # A malformed comparison response cannot erase the valid comparison.
        details['data/latest.json']['generated_at']=(datetime.now(timezone.utc)+timedelta(minutes=2)).isoformat().replace('+00:00','Z')
        details['data/forecast_comparison.json']={**replacement,'windows':None}
        detail.clock.fast_forward(61000)
        detail.wait_for_function("document.getElementById('model-comparison').textContent.includes('última leitura preservada')")
        assert detail.locator('#model-comparison svg.weather-chart').count()==1
        assert detail.get_by_label('Período da comparação',exact=True).input_value()=='72'
        context.close()
        browser.close()
    print('Automatic publication refresh passed: minute polling, home and detailed comparison versions, stable selections, failed/malformed request preservation and reconnection.')


if __name__=='__main__':main()
