"""Real browser: equal local stations, daily INMET and hourly fallback."""
import json
import os
from contextlib import ExitStack
from ui_evidence import capture, failure_evidence
from datetime import datetime, timedelta, timezone
from copy import deepcopy
from ui_dashboard import fixture, server, OUTPUT
from ui_details import datasets
from ui_forecasts import comparison_fixture
from observatorio.forecast_comparison import merge_archive
from observatorio.risk_classification import classify
from observatorio.multisource import build, STATIONS, evidence
from observatorio.dashboard import gauge_distribution
from observatorio.dashboard_distribution import project
from observatorio.dashboard_series import project as project_series
from ui_campus_station import campus_feed


def main():
    from playwright.sync_api import sync_playwright
    home=fixture();dash=home['dashboard.json'];stamp=dash['generated_at'];now=datetime.fromisoformat(stamp.replace('Z','+00:00'))
    iso=lambda t:t.isoformat().replace('+00:00','Z')
    comp=comparison_fixture(stamp)
    for row in comp['records'][0]['hourly']:row['precipitation_mm']=None
    c={'status':'available','checked_at':stamp,'metrics':{
        'temperature':{'latest':{'time':stamp,'value':23}},'humidity':{'latest':{'time':stamp,'value':75}},
        'wind_avg':{'latest':{'time':stamp,'value':15}},'wind_gust':{'latest':{'time':stamp,'value':50}},
        'rain_daily':{'latest':{'time':stamp,'value':12},'series':[{'time':iso(now-timedelta(minutes=60-5*i)),'value':i} for i in range(13)]}}}
    primary={'observed_rain':{'status':'available','stations':[{'code':s,'observed_at':stamp,'rain_1h_mm':i,'rain_24h_mm':i+2} for i,s in enumerate(list(STATIONS)[:3])]},'recent_observations':[]}
    synth,_,detail=build(dash,primary,c,{},comp,comp['inmet'],{},stamp)
    assert synth['statistics']['rain_1h_mm']['station_count']==4
    dash['gauge_distribution']=gauge_distribution(primary['observed_rain'])
    home['observation_history.json']['records']=[{'source':'cemaden-rain','station':r['code'],'observed_at':stamp,'rain_1h_mm':r['rain_1h_mm'],'rain_24h_mm':r['rain_24h_mm']} for r in primary['observed_rain']['stations']]
    raw=campus_feed(stamp)
    for key,metric in c['metrics'].items():raw['metrics'][key].update(metric)
    home['campus_station.json']=raw
    dash.update(synthesis=synth,forecast=synth['selected_forecast'],forecast_series=detail['hourly'],forecast_comparison=comp,publication_at=stamp)
    dash['risk_classification']=classify(dash,detail,stamp);synth['risk_classification']=dash['risk_classification']
    ds=datasets();ds['data/dashboard.json']=dash;ds['data/latest.json']['generated_at']=stamp
    # These are synthetic browser-only products; never reach real sources.
    manifest=home['latest.json']
    # The home-only fixture has no municipal catalogue; the detailed reader requires it.
    manifest.update(ds['data/latest.json'])
    manifest.update(schema_version=1,generated_at=stamp,publication_at=stamp,system_health_published=True,forecast_verification_published=True,dashboard_summary_published=True,dashboard_series_published=True)
    ds['data/analysis.json']['generated_at']=stamp
    home['observation_history.json']['publication_at']=stamp
    identity={'schema_version':1,'generated_at':stamp,'publication_at':stamp,'fixture_mode':False}
    ids=('open_meteo','ecmwf','gfs','inmet_notices','inmet_forecast','inmet_rain','inmet_archive','inmet_catalog','cemaden_rain','cemaden_sensors','campus_ifc','metar','cptec','epagri_geo','epagri_notices','epagri_bulletins','defesa_sc','nasa_power')
    health={**identity,'kind':'araquari_system_health_not_meteorological_risk','sources':[{'id':key,'status':'stale' if key=='campus_ifc' else 'available','reference_at':stamp,'reference_kind':'station_reading','last_successful_check_at':stamp} for key in ids]}
    verification={**identity,'kind':'araquari_sampled_forecast_observation_verification','location_id':'araquari','captures':[{}],'metrics':[{'model':'best_match','station':'420130701A','variable':'precipitation_mm','horizon_hours':24,'sampled':1,'matched':0,'pending':1,'missing_observation':0,'mae':None,'bias':None,'rmse':None}]}
    original=deepcopy(dash)
    calm_comp=deepcopy(comp)
    for record in calm_comp['records']:
        for row in record['hourly']:row.update(gust_kmh=20,wind_kmh=10)
    calm_c=deepcopy(c);calm_c['metrics']['wind_gust']['latest']['value']=20
    calm_synth,_,calm_detail=build(original,primary,calm_c,{},calm_comp,comp['inmet'],{},stamp)
    calm=deepcopy(original);calm.update(synthesis=calm_synth,forecast=calm_synth['selected_forecast'],forecast_series=calm_detail['hourly'])
    calm['risk_classification']=classify(calm,calm_detail,stamp);calm_synth['risk_classification']=calm['risk_classification']
    assert calm['risk_classification']['level']=='verde'
    # The producer's same-level tie-break may choose a later-listed forecast.
    # Keep the original measurement visible in evidence details.
    same_level=deepcopy(calm)
    short={**evidence('ifc','ifc-araquari','gust_kmh',50,stamp,unit='km/h'),'band':1,
           'valid_until':iso(now+timedelta(minutes=7))}
    long={**evidence('Open-Meteo','model','gust_kmh',51,stamp,unit='km/h'),'band':1,
          'nature':'forecast','valid_until':iso(now+timedelta(hours=4))}
    same_level['synthesis']['signals']=[short,long]
    chosen=classify(same_level,calm_detail,stamp)
    assert chosen['level']=='amarelo' and chosen['valid_until']==long['valid_until']
    assert chosen['candidates'][0]['valid_until']==short['valid_until']
    assert chosen['candidates'][1]['valid_until']==long['valid_until']
    same_level['risk_classification']=chosen
    same_level['synthesis']['risk_classification']=chosen
    qualitative=deepcopy(calm)
    qs,_,qd=build(qualitative,primary,calm_c,{}, {'records':[]},comp['inmet'],{},stamp)
    qualitative.update(synthesis=qs,forecast=qs['selected_forecast'],forecast_series=qd['hourly'])
    qualitative['risk_classification']=classify(qualitative,qd,stamp);qs['risk_classification']=qualitative['risk_classification']
    assert qualitative['risk_classification']['level']=='verde'
    recovered=deepcopy(calm)
    rs,_,rd=build(recovered,primary,calm_c,{}, {'records':[]},comp['inmet'],{},stamp,
                  forecast_archive=merge_archive(None,calm_comp))
    recovered.update(synthesis=rs,forecast=rs['selected_forecast'],forecast_series=rd['hourly'])
    recovered['risk_classification']=classify(recovered,rd,stamp);rs['risk_classification']=recovered['risk_classification']
    assert recovered['risk_classification']['level']=='verde'
    divergent=deepcopy(calm)
    storm_comp=deepcopy(calm_comp)
    for row in storm_comp['records'][-1]['hourly']:row['gust_kmh']=75
    ss,_,sd=build(divergent,primary,calm_c,{},storm_comp,comp['inmet'],{},stamp)
    publication={'source':'Epagri/Ciram','title':'Previsão de temporais','url':'https://ciram.epagri.sc.gov.br/index.php/previsao/',
                 'summary':'Temporais no Litoral Norte.','scope':'regional_reference_not_municipal_confirmation','start_at':stamp,
                 'end_at':iso(now+timedelta(hours=3)),'valid_until':iso(now+timedelta(hours=3)),
                 'collected_at':stamp,'phenomena':['tempestade']}
    ss['publication_evidence']=[publication]
    divergent.update(synthesis=ss,forecast=ss['selected_forecast'],forecast_series=sd['hourly'])
    divergent['risk_classification']=classify(divergent,sd,stamp);ss['risk_classification']=divergent['risk_classification']
    assert divergent['risk_classification']['level']=='amarelo'
    with sync_playwright() as p,server() as url, ExitStack() as visual_evidence_stack:
        browser=p.chromium.launch(headless=True, executable_path=os.environ.get("WEATHER_BROWSER_PATH"))
        visual_evidence_stack.enter_context(failure_evidence(browser, "multisource"))
        for width in (320,390,1440):
            dash.clear();dash.update(deepcopy(original))
            context=browser.new_context(viewport={'width':width,'height':1000})
            for name,payload in home.items():context.route('**/data/'+name,lambda route,request,payload=payload:route.fulfill(json=payload))
            for name,payload in ds.items():
                if name.removeprefix('data/') not in home:context.route('**/'+name,lambda route,request,payload=payload:route.fulfill(json=payload))
            # Keep the original fixture routing for other tabs; publication identity
            # is required for the new products. Give existing details fixtures
            # the same publication identity as the main dashboard.
            for name,payload in ds.items():
                if name.removeprefix('data/') not in home and isinstance(payload,dict):
                    payload['publication_at']=stamp
            requests=[]
            distribution_requests=[]
            def serve_summary(route):
                distribution_requests.append('dashboard_summary.json')
                route.fulfill(json=project(dash))
            def serve_full(route):
                distribution_requests.append('dashboard.json')
                route.fulfill(json=dash)
            series_fault=False
            def serve_series(route):
                distribution_requests.append('dashboard_series.json')
                product=project_series(dash)
                if series_fault:product['publication_at']='2000-01-01T00:00:00Z'
                route.fulfill(json=product)
            context.route('**/data/dashboard_summary.json',serve_summary)
            context.route('**/data/dashboard_series.json',serve_series)
            context.route('**/data/dashboard.json',serve_full)
            for name,payload in [('system_health.json',health),('forecast_verification.json',verification)]:
                def serve(route,request,payload=payload,name=name):
                    requests.append(name)
                    route.fulfill(json=payload)
                context.route('**/data/'+name,serve)
            page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url);page.locator('#forecast-brief').wait_for()
            assert 'chuva' in page.locator('#forecast-brief').inner_text().lower()
            assert 'ECMWF' in page.locator('#forecast-source').inner_text()
            assert page.locator('#forecast-value').inner_text()!='—'
            assert '3,0' in page.locator('#observed-value').inner_text()
            page.locator('#plot .station-bar').first.wait_for()
            assert page.locator('#plot .station-bar').count()==3
            assert distribution_requests==['dashboard_summary.json','dashboard_series.json'],distribution_requests
            assert page.locator('#chart-panels').get_attribute('aria-busy')=='false'
            assert page.locator('#campus-values').count()==0
            assert page.locator('.comparison-metric').count()==3
            assert page.locator('#level-title').inner_text()=='Atenção'
            assert page.locator('#weather-synthesis-home,#campus-station,#forecast-comparison,#memory').count()==0
            assert len(page.locator('#level-reason').inner_text())<180
            assert page.locator('#level-coverage').is_visible()
            assert 'Cobertura informacional' in page.locator('#level-coverage').inner_text()
            page.locator('#level-explain').click();assert page.locator('#detail-dialog').is_visible()
            assert 'Critério utilizado' in page.locator('#dialog-content').inner_text()
            assert 'Evidências atuais' in page.locator('#dialog-content').inner_text()
            page.locator('.risk-explanation-levels > summary').click()
            assert page.locator('.risk-explanation-levels h4').count()==6
            page.keyboard.press('Escape');assert not page.locator('#detail-dialog').is_visible()
            for theme in ('light','dark'):
                if theme=='dark':page.locator('#theme-toggle').click()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                capture(page, path=str(OUTPUT/f'multisource-home-{theme}-{width}.png'),full_page=True)
            distribution_requests.clear()
            page.goto(url+'dados.html');page.locator('#local-synthesis-overview > summary').wait_for()
            assert distribution_requests==['dashboard_summary.json'],distribution_requests
            assert not page.locator('#operational-health-panel').evaluate('el=>el.open')
            assert not page.locator('#verification-panel').evaluate('el=>el.open')
            assert not requests, requests
            page.locator('#tab-sources').click()
            page.wait_for_function("!state.topicLoading&&state.overview?.generated_at&&state.renderedTopics.get('sources')===state.overview.generated_at&&!state.incompletePublication")
            assert page.locator('#source-health .source-health-item').count()>0
            page.locator('#operational-health-panel > summary').click()
            page.locator('#operational-health-data tbody tr').first.wait_for()
            assert page.locator('#operational-health-data tbody tr').count()==18
            assert 'IFC Araquari' in page.locator('#operational-health-data').inner_text()
            assert 'forecast_verification.json' not in requests
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('#operational-health-panel > summary').click()
            page.locator('#tab-forecast').click()
            page.wait_for_function("!state.topicLoading&&state.renderedTopics.get('forecast')===state.overview?.generated_at&&!state.incompletePublication")
            page.locator('#verification-panel > summary').click()
            summary=page.locator('#verification-data .verification-status')
            summary.wait_for()
            assert summary.get_attribute('data-status')=='waiting'
            detail=page.locator('#verification-detail-table')
            assert not detail.evaluate('el=>el.open')
            assert not page.locator('#verification-data tbody tr').first.is_visible()
            capture(page, path=str(OUTPUT/f'verification-summary-{width}.png'),full_page=True)
            detail.locator(':scope > summary').focus();page.keyboard.press('Enter')
            page.locator('#verification-data tbody tr').first.wait_for()
            assert '0/1 pares' in detail.inner_text()
            assert '1 pendentes' in detail.inner_text()
            # Same-publication repaint keeps details and keyboard focus.
            verification['metrics'][0].update(pending=0,missing_observation=1)
            detail.locator(':scope > summary').focus()
            page.evaluate("document.dispatchEvent(new Event('observatorysectionchange'))")
            page.wait_for_function("document.querySelector('#verification-data .verification-status')?.dataset.status==='no_matches'")
            assert detail.evaluate('el=>el.open&&document.activeElement===el.querySelector("summary")')
            assert 'Sem observações comparáveis' in summary.inner_text()
            assert '1 ausentes' in detail.inner_text()
            verification['metrics'][0].update(pending=1,missing_observation=0)
            detail.locator(':scope > summary').click()
            assert not detail.evaluate('el=>el.open')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('#verification-panel > summary').click()
            # Independent modules must remain usable even if the municipal
            # manifest contract fails; do not mistake hidden panels for absence.
            saved_locations=manifest.pop('locations')
            try:
                page.goto(url+'dados.html?scenario=invalid-sources#operational-health-panel')
                page.wait_for_function('!state.topicLoading&&state.manifestFailed')
                assert page.locator('#explore-sources').get_attribute('data-topic-blocked')=='true'
                assert page.locator('#operational-health-panel > summary').is_visible()
                if not page.locator('#operational-health-panel').evaluate('el=>el.open'):
                    page.locator('#operational-health-panel > summary').click()
                page.locator('#operational-health-data tbody tr').first.wait_for()
                assert not page.locator('#source-health').is_visible()
                page.goto(url+'dados.html?scenario=invalid-forecast#verification-panel')
                page.wait_for_function('!state.topicLoading&&state.manifestFailed')
                assert page.locator('#verification-panel > summary').is_visible()
                if not page.locator('#verification-panel').evaluate('el=>el.open'):
                    page.locator('#verification-panel > summary').click()
                page.locator('#verification-data .verification-status').wait_for()
                assert not page.locator('#verification-detail-table').evaluate('el=>el.open')
                page.locator('#verification-detail-table > summary').click()
                page.locator('#verification-data tbody tr').first.wait_for()
                assert page.locator('#model-comparison').is_visible()
            finally:
                manifest['locations']=saved_locations
            page.goto(url+'dados.html')
            page.locator('#local-synthesis-overview > summary').wait_for()
            page.wait_for_function('!state.topicLoading&&!state.incompletePublication')
            page.locator('#tab-overview').click()
            intro=page.locator('#weather-synthesis-detail')
            overview=page.locator('#local-synthesis-overview')
            assert not overview.evaluate('el=>el.open')
            assert not overview.locator('.synthesis-grid').is_visible()
            assert not overview.locator('.synthesis-daily').is_visible()
            assert page.locator('#location-select').is_visible()
            assert 'Classificação de risco' in intro.inner_text()
            initial_height=intro.bounding_box()['height']
            assert initial_height < (370 if width<=390 else 270),initial_height
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            capture(page, path=str(OUTPUT/f'synthesis-collapsed-{width}.png'),full_page=True)
            risk=page.locator('#risk-classification-detail')
            assert risk.locator('.risk-level-name').inner_text()=='Atenção'
            assert not risk.evaluate('el=>el.open')
            assert risk.locator('.risk-summary-reason').is_visible()
            assert not risk.locator('.risk-analysis-body').is_visible()
            collapsed=risk.bounding_box()['height']
            assert collapsed<260,collapsed
            risk.locator(':scope > summary').focus();page.keyboard.press('Enter')
            assert risk.evaluate('el=>el.open')
            assert risk.locator('.risk-analysis-body').is_visible()
            assert risk.locator('.risk-evidence-list').is_visible()
            risk.locator('[data-risk-panel="criteria"] > summary').click()
            assert risk.locator('.risk-level-list li').count()==6
            assert risk.locator('.risk-level-list [aria-current="true"]').count()==1
            assert risk.bounding_box()['height']>collapsed
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            capture(page, path=str(OUTPUT/f'risk-expanded-{width}.png'),full_page=True)
            # An automatic/manual refresh must not close the panel being read.
            with page.expect_response(lambda r: '/data/dashboard_summary.json' in r.url):page.locator('#reload').click()
            page.wait_for_timeout(300)
            assert risk.evaluate('el=>el.open')
            assert risk.locator('[data-risk-panel="criteria"]').evaluate('el=>el.open')
            risk.locator(':scope > summary').click()
            assert not risk.evaluate('el=>el.open')
            assert not overview.evaluate('el=>el.open')
            overview.locator(':scope > summary').focus();page.keyboard.press('Enter')
            assert overview.evaluate('el=>el.open')
            assert overview.locator('.synthesis-daily').is_visible()
            assert 'INMET' in overview.inner_text()
            assert '4 estações' in overview.inner_text()
            assert intro.bounding_box()['height']>initial_height+100
            group=overview.locator('[data-synthesis-panel="forecast-agreement"]')
            group.locator(':scope > summary').click()
            assert group.evaluate('el=>el.open')
            overview.evaluate("el=>el.dataset.refreshProbe='before'")
            with page.expect_response(lambda r: '/data/dashboard_summary.json' in r.url):page.locator('#reload').click()
            page.wait_for_function("!document.getElementById('local-synthesis-overview')?.hasAttribute('data-refresh-probe')")
            assert overview.evaluate('el=>el.open') and group.evaluate('el=>el.open')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            capture(page, path=str(OUTPUT/f'multisource-details-{width}.png'),full_page=True)
            overview.locator(':scope > summary').click()
            assert not overview.evaluate('el=>el.open')
            assert not overview.locator('.synthesis-grid').is_visible()
            assert intro.bounding_box()['height']<=initial_height+2
            dash.clear();dash.update(deepcopy(calm))
            series_fault=True;distribution_requests.clear()
            page.goto(url);page.get_by_role('heading',name='Normalidade',exact=True).wait_for()
            page.wait_for_function("panel.seriesState==='ready'&&!panel.loading")
            assert distribution_requests==['dashboard_summary.json','dashboard_series.json','dashboard.json'],distribution_requests
            series_fault=False
            assert page.locator('#level-card').get_attribute('data-risk')=='verde'
            assert 'acompanhamento das condições' not in page.locator('#level-card').inner_text().lower()
            capture(page, path=str(OUTPUT/f'clear-normality-{width}.png'),full_page=True)
            dash.clear();dash.update(deepcopy(qualitative))
            page.goto(url);page.get_by_role('heading',name='Normalidade',exact=True).wait_for()
            assert 'previsão por turnos' in page.locator('#level-kind').inner_text()
            assert page.locator('#forecast-value').inner_text()=='—'
            assert page.locator('#forecast-brief').is_visible()
            page.locator('#level-explain').click();assert page.locator('#detail-dialog').is_visible()
            assert 'qualitativa' in page.locator('#dialog-content').inner_text()
            page.keyboard.press('Escape')
            page.goto(url+'dados.html');page.locator('#risk-classification-detail .risk-level-name').wait_for();assert page.locator('#risk-classification-detail .risk-level-name').inner_text()=='Normalidade'
            risk=page.locator('#risk-classification-detail')
            assert not risk.evaluate('el=>el.open')
            risk.locator(':scope > summary').click()
            risk.locator('[data-risk-panel="coverage"] > summary').click()
            assert 'INMET diário/por turno' in risk.inner_text()
            dash.clear();dash.update(deepcopy(recovered))
            page.goto(url);page.get_by_role('heading',name='Normalidade',exact=True).wait_for()
            assert 'consulta anterior' in page.locator('#forecast-source').inner_text()
            assert page.locator('#forecast-value').inner_text()!='—'
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            dash.clear();dash.update(deepcopy(divergent))
            page.goto(url);page.get_by_role('heading',name='Atenção',exact=True).wait_for()
            assert not page.locator('#epagri-context').evaluate('el=>el.open')
            assert 'Avisos e previsões' in page.locator('#epagri-notice-summary').inner_text()
            page.locator('#epagri-notice-summary').click()
            assert page.locator('#epagri-notices .notice-entry').count()>=1
            page.locator('#epagri-notices .notice-entry > summary').first.click()
            assert page.get_by_role('link',name='Ler previsão completa ↗').get_attribute('href')==publication['url']
            page.goto(url+'dados.html');page.locator('#risk-classification-detail .risk-level-name').wait_for();assert page.locator('#risk-classification-detail .risk-level-name').inner_text()=='Atenção'
            page.locator('#local-synthesis-overview > summary').click()
            page.get_by_text('Concordância entre previsões',exact=True).click()
            assert 'divergência sobre atenção' in page.locator('#weather-synthesis-detail').inner_text()
            page.get_by_text('Temperaturas diárias por fonte',exact=True).click()
            assert 'INMET: 16–25 °C' in page.locator('#weather-synthesis-detail').inner_text()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors,errors
            if width==390:
                # Separate document and controlled clock: the minute poll must
                # repaint the age-dependent risk without requesting the summary.
                page.close();distribution_requests.clear()
                cache_page=context.new_page();cache_page.on('pageerror',lambda e:errors.append(str(e)))
                cache_page.clock.install(time=now)
                # Hold the shared initial manifest while both deferred
                # consumers boot. Only the active transfer may be reused.
                pending_manifests=[]
                manifest_pattern='**/data/latest.json'
                cache_page.route(manifest_pattern,lambda route:pending_manifests.append(route))
                with cache_page.expect_request(lambda r: '/data/latest.json' in r.url):
                    cache_page.goto(url+'dados.html?scenario=summary-cache',wait_until='domcontentloaded')
                cache_page.wait_for_function('state.topicLoading')
                cache_page.wait_for_timeout(100)
                assert len(pending_manifests)==1,len(pending_manifests)
                pending_manifests[0].fulfill(json=manifest)
                cache_page.unroute(manifest_pattern)
                cache_page.locator('#risk-classification-detail .risk-level-name').wait_for()
                cache_page.wait_for_function('!state.topicLoading')
                assert cache_page.locator('#risk-classification-detail .risk-level-name').inner_text()=='Atenção'
                assert distribution_requests==['dashboard_summary.json'],distribution_requests
                cache_page.locator('#local-synthesis-overview > summary').click()
                focus_group=cache_page.locator('[data-synthesis-panel="forecast-agreement"] > summary')
                focus_group.click()
                focus_group.focus()
                cache_page.locator('#risk-classification-detail').evaluate("el=>el.dataset.cacheProbe='before-poll'")
                cache_page.clock.fast_forward(61000)
                cache_page.wait_for_function("!document.getElementById('risk-classification-detail')?.hasAttribute('data-cache-probe')")
                assert cache_page.locator('#local-synthesis-overview').evaluate('el=>el.open')
                assert focus_group.evaluate('el=>el.parentElement.open&&document.activeElement===el')
                assert cache_page.locator('#risk-classification-detail .risk-level-name').inner_text()=='Atenção'
                assert distribution_requests==['dashboard_summary.json'],distribution_requests
                cache_page.clock.fast_forward(3*3600000)
                cache_page.wait_for_function("document.querySelector('#risk-classification-detail .risk-level-name')?.textContent==='Atualização necessária'")
                assert 'Classificação publicada vencida' in cache_page.locator('#risk-classification-detail').inner_text()
                assert distribution_requests==['dashboard_summary.json'],distribution_requests
                # Explicit refresh must still revalidate the product, even at
                # the same generation. The expired classification stays expired.
                with cache_page.expect_response(lambda r: '/data/dashboard_summary.json' in r.url):
                    cache_page.locator('#reload').click()
                assert distribution_requests==['dashboard_summary.json','dashboard_summary.json'],distribution_requests
                assert cache_page.locator('#risk-classification-detail .risk-level-name').inner_text()=='Atualização necessária'
                cache_page.close()
                # Isolated clock, actual producer-selected candidate, both pages.
                dash.clear();dash.update(deepcopy(same_level))
                selection_page=context.new_page()
                selection_page.on('pageerror',lambda e:errors.append(str(e)))
                selection_page.clock.install(time=now)
                selection_page.goto(url)
                selection_page.get_by_role('heading',name='Atenção',exact=True).wait_for()
                assert chosen['reason'] in selection_page.locator('#level-reason').inner_text()
                selection_page.locator('#level-explain').click()
                expected_deadline=iso(now+timedelta(hours=2))
                expected_home_deadline=selection_page.evaluate("(v)=>date(v)",expected_deadline)
                assert 'Classificação válida até '+expected_home_deadline in selection_page.locator('#dialog-content').inner_text()
                assert 'limite de atualização' in selection_page.locator('#dialog-content').inner_text()
                selection_page.keyboard.press('Escape')
                selection_page.goto(url+'dados.html')
                selection_panel=selection_page.locator('#risk-classification-detail')
                selection_panel.locator('.risk-level-name').wait_for()
                assert selection_panel.locator('.risk-summary-reason').inner_text()==chosen['reason']
                format_deadline="v=>new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}).format(new Date(v))"
                deadline_text=selection_page.evaluate(format_deadline,expected_deadline)
                source_text=selection_page.evaluate(format_deadline,long['valid_until'])
                assert 'Válida até '+deadline_text in selection_panel.locator('.risk-summary-meta').inner_text()
                assert source_text not in selection_panel.locator('.risk-summary-meta').inner_text()
                assert 'Limite de atualização' in selection_panel.locator('.risk-summary-meta').inner_text()
                selection_panel.locator(':scope > summary').click()
                current=selection_panel.locator('[data-risk-panel="evidence"]')
                assert chosen['candidates'][0]['reason'] in current.inner_text()
                assert chosen['reason'] in current.inner_text()
                assert source_text in current.inner_text()
                selection_page.clock.fast_forward(8*60000)
                expired=selection_panel.locator('[data-risk-panel="expired"]')
                expired.wait_for()
                assert selection_panel.locator('.risk-level-name').inner_text()=='Atenção'
                assert selection_panel.locator('.risk-summary-reason').inner_text()==chosen['reason']
                assert chosen['candidates'][0]['reason'] not in current.inner_text()
                expired.locator(':scope > summary').click()
                assert chosen['candidates'][0]['reason'] in expired.inner_text()
                assert selection_page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                selection_page.close()
                assert not errors,errors
            context.close()
        browser.close()
    print('Multisource browser checks passed: home/details, mobile/desktop, INMET, equal stations, fallback and themes.')


if __name__=='__main__':main()
