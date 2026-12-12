"""Browser-only layout checks; synthetic data is intercepted, never published.

CI installs pinned Playwright in an isolated environment. Run directly after
installing the browser to inspect 390 px and 1440 px layouts and screenshots.
"""
from contextlib import ExitStack, contextmanager
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from ui_style_system import check_style_system
from ui_evidence import capture, failure_capture, failure_evidence

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'ui-artifacts'


def fixture():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    iso = lambda t: t.isoformat().replace('+00:00', 'Z')
    stamp, expiry = iso(now), iso(now + timedelta(hours=3))
    start = now.replace(minute=0, second=0)
    catalog = [{'source': 'cemaden-rain', 'station': code, 'name': name, 'municipality': 'Araquari',
                'latitude': -26.37, 'longitude': -48.72, 'distance_km': 2}
               for code, name in [('420130701A', 'Rainha'), ('420130702A', 'Porto Grande'), ('420130704A', 'Centro')]]
    records = [{'source': 'cemaden-rain', 'station': station['station'], 'observed_at': stamp,
                'rain_1h_mm': value, 'rain_24h_mm': value + 2}
               for station, value in zip(catalog, [0, 20.8, 5.6])]
    signal = {'source': 'cemaden', 'station': '420130702A', 'variable': 'rain_1h_mm', 'value': 20.8,
              'unit': 'mm', 'kind': 'observation', 'band': 1, 'start_at': iso(now-timedelta(hours=1)), 'end_at': stamp}
    wind = {'source': 'open-meteo', 'station': 'araquari', 'variable': 'gust_kmh', 'value': 51.5,
            'unit': 'km/h', 'kind': 'forecast', 'band': 1, 'start_at': iso(start+timedelta(hours=16)), 'end_at': iso(start+timedelta(hours=16))}
    data = {'schema_version': 1, 'kind': 'araquari_weather_dashboard_not_official_decision', 'location_id': 'araquari',
            'decision_automated': False, 'generated_at': stamp, 'valid_until': expiry,
            'assessment': {'valid_until': expiry, 'suggested_level': None, 'monitoring_state': 'technical_attention',
                           'numeric_support': {'valid_until': expiry, 'maximum_band': 1, 'core_complete': True,
                                               'signals': [signal, wind], 'coincidences': []}},
            'station_catalog': catalog, 'source_status': [{'source':'Epagri/Ciram · avisos','status':'available','reference_at':stamp}],
            'regional_rain_context': {'radius_km': 40, 'stations': [{'source': 'cemaden-rain', 'station': 'N', 'name': 'Pirabeiraba', 'municipality': 'Joinville'}],
                                     'records': [{'source': 'cemaden-rain', 'station': 'N', 'observed_at': stamp, 'rain_1h_mm': 3}]},
            'gauge_distribution': {'status': 'available', 'median_mm': 7.6, 'maximum_mm': 22.8, 'station_count': 3},
            'forecast': {'status':'available','collected_at':stamp,'reference_at':stamp,'start_at': iso(start), 'rain': {'status': 'complete', 'total_mm': 18, 'start_at': iso(start), 'end_at': iso(start+timedelta(hours=24))},
                         'wind': {'gust_kmh': {'maximum': 51.5, 'at': wind['start_at']}},
                         'heat': {'maximum_c': 29.3, 'maximum_at': iso(start+timedelta(hours=15))}},
            'forecast_series': [{'time': iso(start+timedelta(hours=i)), 'precipitation_mm': [0.1, 0.2, 1, 5, 9, 3][max(0, min(5, i-13))] if 13 <= i <= 18 else 0.1,
                                 'wind_kmh': 15, 'gust_kmh': 51.5 if i == 16 else 20, 'temperature_c': 24}
                                for i in range(25)]}
    history = {'kind': 'araquari_point_observation_history_not_climatology', 'location_id': 'araquari', 'generated_at': stamp, 'records': records}
    return {'campus_station.json': {'schema_version':1,'kind':'ifc_araquari_campus_observations_not_risk_criteria','location_id':'araquari','risk_criteria':False,'publication_at':stamp,'checked_at':stamp,'status':'unavailable','metrics':{}}, 'latest.json': {'schema_version': 1, 'generated_at': stamp}, 'dashboard.json': data, 'observation_history.json': history}


@contextmanager
def server():
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT/'web')))
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{httpd.server_port}/'
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


def check_layout(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Horizontal page overflow'
    visible = page.locator('#observed-panel')
    assert visible.is_visible()
    assert page.locator('.station-bar').count() == 3
    assert page.locator('#plot').inner_text().count('4201307') == 0
    assert 'superaç' not in page.locator('.level-card').inner_text()
    assert page.locator('[data-risk-level]').count() == 6
    assert page.locator('[data-mode]').count()==0
    assert page.locator('#chart-range').is_visible()
    assert page.locator('#forecast-variable option').count()==3
    assert page.locator('#level-kind').inner_text()=='Consultivo'
    assert page.locator('#level-card').get_attribute('data-risk') == 'amarelo'
    assert page.locator('#level-title').inner_text()=='Atenção'
    assert page.get_by_role('button', name='Ao longo do tempo', exact=True).is_visible()
    assert page.locator('.station-filter').get_attribute('open') is None
    page.locator('.station-filter summary').click()
    page.get_by_label('Acumulado observado',exact=True).select_option('1')
    # Main controls must remain comfortably operable on mobile.
    for selector in ['#rain-scope', '#station-select', '#rain-window']:
        box = page.locator(selector).bounding_box()
        assert box and box['height'] >= 34
    button=page.get_by_role('button',name='Entenda a classificação de riscos',exact=True)
    button.click();assert page.locator('#detail-dialog').is_visible()
    assert 'Atenção' in page.locator('#dialog-content').inner_text()
    assert page.locator('#dialog-content a').get_attribute('href')=='./dados.html#weather-synthesis-detail'
    check_style_system(page)
    page.keyboard.press('Escape');assert not page.locator('#detail-dialog').is_visible()
    assert button.evaluate('(node) => node === document.activeElement')
    check_style_system(page)
    page.get_by_label('Área', exact=True).select_option('nearby')
    assert page.locator('.station-bar').count() == 1
    assert 'Joinville' in page.locator('#plot').inner_text()
    page.get_by_label('Área', exact=True).select_option('local')
    page.get_by_role('button', name='Ao longo do tempo', exact=True).click()
    assert page.locator('#plot .rain-interval').count() == 0
    assert page.locator('#plot .accumulation-sample').count() == 3
    page.get_by_role('button', name='Por estação', exact=True).click()
    assert page.locator('.station-bar').count() == 3
    page.locator('[data-focus=gust_kmh]').click()
    assert page.locator('#forecast-panel').is_visible()
    assert page.locator('#observed-panel').is_visible()
    assert page.locator('#chart-range').input_value() == '24'
    page.locator('#forecast-variable').select_option('precipitation_mm')
    assert page.locator('#station-details').count()==0
    page.locator('.station-filter summary').click()


def main():
    from playwright.sync_api import sync_playwright
    OUTPUT.mkdir(exist_ok=True)
    data = fixture()
    with server() as url, sync_playwright() as playwright, ExitStack() as evidence:
        browser = playwright.chromium.launch()
        evidence.enter_context(failure_evidence(browser, "dashboard"))
        errors = []
        for width, height in [(1440, 1150), (390, 844)]:
            context = browser.new_context(viewport={'width': width, 'height': height}, color_scheme='light')
            context.route('**/data/*.json*', lambda route: route.fulfill(content_type='application/json', body=json.dumps(data[route.request.url.split('/')[-1].split('?')[0]])))
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(url)
            page.locator('.station-bar').first.wait_for()
            try:
                check_layout(page)
            except Exception:
                failure_capture(page, f'dashboard-{width}', full_page=True)
                raise
            if width == 1440:
                a, b = page.locator('#observed-panel').bounding_box(), page.locator('#forecast-panel').bounding_box()
                assert abs(a['y']-b['y']) < 3, 'Desktop graphs must align'
                left,right=page.locator('#plot').bounding_box(),page.locator('#forecast-plot').bounding_box()
                assert abs(left['y']-right['y'])<4, 'Plot starts must align below shared controls'
            else:
                a, b = page.locator('#observed-panel').bounding_box(), page.locator('#forecast-panel').bounding_box()
                assert b['y'] > a['y'] + a['height'], 'Mobile graphs must stack'
            capture(page, path=str(OUTPUT/f'attention-light-{width}.png'), full_page=True)
            page.locator('#theme-toggle').click()
            assert page.locator('html').get_attribute('data-theme') == 'dark'
            check_style_system(page)
            capture(page, path=str(OUTPUT/f'attention-dark-{width}.png'), full_page=True)
            context.close()
        # Positive routine data may show descriptive green; missing/expired data may not.
        policy = data['dashboard.json']['assessment']
        policy['monitoring_state'] = 'routine'
        policy['numeric_support'].update(maximum_band=0, signals=[{'band': 0}])
        for index, row in enumerate(data['observation_history.json']['records']):
            row.update(rain_1h_mm=index, rain_24h_mm=index+2)
        data['dashboard.json']['forecast']['wind']['gust_kmh']['maximum'] = 25
        data['dashboard.json']['gauge_distribution'].update(median_mm=3, maximum_mm=4)
        context = browser.new_context(viewport={'width': 1440, 'height': 1150})
        context.route('**/data/*.json*', lambda route: route.fulfill(content_type='application/json', body=json.dumps(data[route.request.url.split('/')[-1].split('?')[0]])))
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url)
        page.get_by_role('heading', name='Normalidade').wait_for()
        assert page.locator('#level-card').get_attribute('data-risk') == 'verde'
        # Local normality and a neighboring official danger are independent.
        stamp=data['dashboard.json']['generated_at']
        until=data['dashboard.json']['valid_until']
        data['dashboard.json']['bordering_notice_context']={
            'schema_version':1,'kind':'inmet_bordering_municipality_warning_context_not_araquari_alert',
            'status':'available','effect_on_local_risk':'none','checked_at':stamp,
            'notices':[{'id':'78699','title':'Tempestade','severity':'Perigo','severity_rank':2,
                        'start_at':stamp,'end_at':until,
                        'scope':'bordering_municipalities_only','araquari_included':False,
                        'url':'https://alertas2.inmet.gov.br/78699','retained_previous':False,
                         'risks':['Rajadas de vento e alagamentos.'],
                         'instructions':['Acompanhe a Defesa Civil.'],
                        'municipalities':[{'id':'joinville','name':'Joinville','ibge_code':'4209102'}]}]}
        page.reload()
        page.locator('#bordering-alerts').wait_for(state='visible')
        assert page.locator('#level-card').get_attribute('data-risk')=='verde'
        bordering=page.locator('#bordering-alerts')
        assert bordering.get_attribute('open') is None
        assert bordering.locator(':scope > summary').is_visible()
        assert not page.locator('#bordering-alerts-content').is_visible()
        assert bordering.get_attribute('data-severity')=='perigo'
        assert page.locator('#bordering-alerts-badge').inner_text()=='Perigo'
        assert '1 aviso · 1 vigente' in page.locator('#bordering-alerts-preview').inner_text()
        assert 'Joinville' in page.locator('#bordering-alerts-preview').inner_text()
        assert 'Araquari não incluída' in page.locator('#bordering-alerts-preview').inner_text()
        assert bordering.evaluate("(node) => getComputedStyle(node).borderLeftColor")=='rgb(207, 116, 30)'
        capture(page, path=str(OUTPUT/'bordering-collapsed-orange-light-1440.png'),full_page=True)
        bordering.locator(':scope > summary').click()
        assert bordering.get_attribute('open') is not None
        assert page.locator('#bordering-alerts-content').is_visible()
        assert 'Araquari não consta' in bordering.inner_text()
        assert page.locator('#bordering-alerts a').get_attribute('href')=='https://avisos.inmet.gov.br/'
        assert page.locator('#bordering-alerts a').inner_text()=='Consultar avisos no portal INMET ↗'
        page.locator('#bordering-alerts .inmet-readable-details > summary').click()
        assert 'Acompanhe a Defesa Civil.' in page.locator('#bordering-alerts .inmet-readable-body').inner_text()
        assert 'Rajadas de vento' in page.locator('#bordering-alerts .inmet-readable-body').inner_text()
        page.evaluate('renderBorderingAlerts()')
        assert bordering.get_attribute('open') is not None, 'Refresh must preserve disclosure choice'
        capture(page, path=str(OUTPUT/'normality-with-bordering-danger-light-1440.png'), full_page=True)
        bordering.locator(':scope > summary').click()
        assert bordering.get_attribute('open') is None
        # Mixed severity: strongest official level colors the collapsed frame red.
        data['dashboard.json']['bordering_notice_context']['notices'].append({
            'id':'78698','title':'Vendaval','severity':'Grande Perigo','severity_rank':3,
            'start_at':stamp,'end_at':until,
            'scope':'bordering_municipalities_only','araquari_included':False,
            'url':'https://avisos.inmet.gov.br/','retained_previous':False,
            'municipalities':[{'id':'barra-velha','name':'Barra Velha','ibge_code':'4202107'}]})
        page.reload()
        page.locator('#bordering-alerts').wait_for(state='visible')
        assert page.locator('#bordering-alerts').get_attribute('open') is None
        assert page.locator('#bordering-alerts').get_attribute('data-severity')=='grande-perigo'
        assert page.locator('#bordering-alerts-badge').inner_text()=='Grande Perigo'
        assert '2 avisos · 2 vigentes' in page.locator('#bordering-alerts-preview').inner_text()
        assert 'Barra Velha' in page.locator('#bordering-alerts-preview').inner_text()
        assert page.locator('#bordering-alerts').evaluate("(node) => getComputedStyle(node).borderLeftColor")=='rgb(197, 61, 70)'
        assert not page.locator('#bordering-alerts-content').is_visible()
        capture(page, path=str(OUTPUT/'bordering-collapsed-red-light-1440.png'),full_page=True)
        page.locator('#bordering-alerts > summary').click()
        assert page.locator('#bordering-alerts-content article').count()==2
        assert {row.get_attribute('data-severity') for row in page.locator('#bordering-alerts-content article').all()}=={'perigo','grande-perigo'}
        data['dashboard.json']['bordering_notice_context']['notices'].pop()
        # A second, low-grade official notice must not become a highlight.
        data['dashboard.json']['bordering_notice_context']['notices'].append({
            'id':'78700','title':'Chuva intensa','severity':'Perigo Potencial',
            'severity_rank':1,'start_at':stamp,'end_at':until,
            'scope':'bordering_municipalities_only','araquari_included':False,
            'url':'https://alertas2.inmet.gov.br/78700','retained_previous':False,
            'municipalities':[{'id':'joinville','name':'Joinville','ibge_code':'4209102'}]})
        data['dashboard.json']['inmet_context'] = {
            'status':'available','retrieved_at':stamp,'notices':[{
                'id':'78699','type':'Tempestade','severity':'Perigo','lifecycle':'ongoing',
                'start_at':stamp,'end_at':until,
                'municipalities':[{'location_id':'joinville','name':'Joinville','distance_km':15}],
                'url':'https://alertas2.inmet.gov.br/78699'}]}
        page.reload()
        page.locator('#inmet-context').wait_for(state='visible')
        assert page.locator('#bordering-alerts-content article').count()==1
        assert '78699' not in page.locator('#inmet-notices').inner_text()
        assert page.locator('#inmet-notices .notice-entry').count()==1
        page.locator('#inmet-context > summary').click()
        assert page.locator('#inmet-notices .notice-entry').first.get_attribute('open') is None
        assert 'Perigo Potencial' in page.locator('#inmet-notices').inner_text()
        assert page.locator('#bordering-alerts').is_visible()
        assert page.locator('#level-card').get_attribute('data-risk')=='verde'
        data['dashboard.json']['bordering_notice_context']['notices'].pop()
        data['dashboard.json']['inmet_context']['notices']=[]
        page.reload()
        assert not page.locator('#inmet-context').is_visible()
        assert not page.locator('#epagri-context').is_visible()
        assert not page.locator('#inmet-context').is_visible()
        data['dashboard.json']['inmet_context'] = {'status': 'available', 'retrieved_at': data['dashboard.json']['generated_at'], 'notices': []}
        page.reload()
        page.get_by_role('heading', name='Normalidade').wait_for()
        assert not page.locator('#inmet-context').is_visible()
        assert page.locator('#notice-layout').get_attribute('data-visible')=='0'
        policy['evidence'] = [{'status': 'eligible', 'title': 'Aviso regional de teste',
            'valid_from': data['dashboard.json']['generated_at'], 'valid_until': data['dashboard.json']['valid_until'],
            'scope': 'regional_reference_not_municipal_confirmation', 'regions_text': 'Litoral Norte', 'url': 'https://ciram.epagri.sc.gov.br/'}]
        policy['evidence'][0]['summary']='Chuva intensa e rajadas no Litoral Norte.'
        stamp=data['dashboard.json']['generated_at'];until=data['dashboard.json']['valid_until']
        data['dashboard.json']['inmet_context']['notices']=[{'id':'28680','type':'Tempestade','severity':'Perigo potencial','lifecycle':'unverified','start_at':stamp,'end_at':stamp,'window_as_reported':'Período conforme a publicação original','municipalities':[{'location_id':'araquari','name':'Araquari'},{'location_id':'joinville','name':'Joinville','distance_km':15}],'risks':['Chuva de 20 a 30 mm/h e rajadas de 40 a 60 km/h.'],'instructions':['Evite usar aparelhos eletrônicos ligados à tomada.'],'url':'https://alertas2.inmet.gov.br/'}]
        for width in (320,390,900,1440):
            page.set_viewport_size({'width':width,'height':1000});page.reload()
            page.locator('#epagri-context').wait_for();page.locator('#inmet-context').wait_for()
            assert page.locator('#epagri-context').get_attribute('open') is None
            assert page.locator('#inmet-context').get_attribute('open') is None
            for key in ('epagri','inmet'):page.locator('#'+key+'-context > summary').click()
            assert page.locator('#notice-layout').get_attribute('data-visible')=='2'
            cols=page.locator('#notice-layout').evaluate("(el) => getComputedStyle(el).gridTemplateColumns.trim().split(/\\s+/).length")
            assert cols==(2 if width==1440 else 1)
            metric_cols=page.locator('.comparison-metrics').evaluate("(el) => getComputedStyle(el).gridTemplateColumns.trim().split(/\\s+/).length")
            assert metric_cols==(1 if width<=760 else 2 if width<1024 else 3)
            assert page.locator('#inmet-notices .notice-entry').count()==1
            assert page.locator('#inmet-notices .notice-entry').first.get_attribute('open') is None
            assert not page.locator('#inmet-notices .notice-entry-body').first.is_visible()
            assert 'Horário a conferir' in page.locator('#inmet-notices .notice-entry-subtitle').first.inner_text()
            capture(page, path=str(OUTPUT/f'compact-notices-{width}.png'),full_page=True)
            page.locator('#epagri-notices .notice-entry > summary').first.click()
            page.locator('#inmet-notices .notice-entry > summary').first.click()
            assert page.locator('#bordering-alerts').is_visible()
            assert page.locator('#bordering-alerts').get_attribute('open') is None
            assert page.locator('#bordering-alerts-badge').inner_text()=='Perigo'
            assert 'Joinville' in page.locator('#bordering-alerts-preview').inner_text()
            assert page.locator('#level-card').get_attribute('data-risk')=='verde'
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert 'Chuva intensa e rajadas' in page.locator('#epagri-notices').inner_text()
            assert 'Araquari, Joinville' in page.locator('#inmet-notices').inner_text()
            assert 'validade a confirmar' in page.locator('#inmet-notices').inner_text()
            assert page.locator('#inmet-notices a').get_attribute('href')=='https://avisos.inmet.gov.br/'
            assert page.locator('#inmet-notices a').inner_text()=='Consultar avisos no portal INMET ↗'
            page.locator('#inmet-notices .inmet-readable-details > summary').click()
            assert 'Evite usar aparelhos eletrônicos' in page.locator('#inmet-notices .inmet-readable-body').inner_text()
            assert page.locator('#epagri-notices a').get_attribute('href')=='https://ciram.epagri.sc.gov.br/'
            for theme in ('light','dark'):
                if page.locator('html').get_attribute('data-theme')!=theme:page.locator('#theme-toggle').click()
                check_style_system(page);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                expected_color='rgb(239, 172, 112)' if theme=='dark' else 'rgb(207, 116, 30)'
                assert page.locator('#bordering-alerts').evaluate("(node) => getComputedStyle(node).borderLeftColor")==expected_color
                capture(page, path=str(OUTPUT/f'bordering-collapsed-{theme}-{width}.png'),full_page=True)
                page.locator('#bordering-alerts > summary').click()
                assert page.locator('#bordering-alerts-content').is_visible()
                capture(page, path=str(OUTPUT/f'positive-notices-{theme}-{width}.png'),full_page=True)
                page.locator('#bordering-alerts > summary').click()
                page.locator('#level-explain').click();page.locator('#detail-dialog').wait_for();check_style_system(page)
                capture(page, path=str(OUTPUT/f'risk-explanation-{theme}-{width}.png'))
                page.get_by_role('button',name='Fechar explicação').click()
            # Refresh preserves the reader's source and individual disclosure choices.
            page.locator('#refresh').click();page.wait_for_function('!panel.loading')
            assert page.locator('#inmet-context').get_attribute('open') is not None
            assert page.locator('#inmet-notices .notice-entry').first.get_attribute('open') is not None
        # Multiple INMET notices: expand/collapse all without confusing them
        # with the separate official high-severity bordering warning.
        data['dashboard.json']['inmet_context']['notices'].append({
            'id':'28681','type':'Tempestade','severity':'Perigo Potencial','lifecycle':'ongoing',
            'start_at':stamp,'end_at':until,
            'municipalities':[{'location_id':'araquari','name':'Araquari'}],
            'risks':['Aviso adicional de exemplo.'],'url':'https://alertas2.inmet.gov.br/'})
        page.set_viewport_size({'width':1440,'height':1000});page.reload()
        page.locator('#inmet-context').wait_for(state='visible')
        page.locator('#inmet-context > summary').click()
        assert page.locator('#inmet-notices .notice-entry').count()==2
        assert page.locator('#notice-layout').get_attribute('data-visible')=='2'
        expand=page.locator('#inmet-notices .notice-toggle-all')
        assert expand.inner_text()=='Expandir todos'
        expand.click()
        assert page.locator('#inmet-notices .notice-entry[open]').count()==2
        page.locator('#refresh').click();page.wait_for_function('!panel.loading')
        assert page.locator('#inmet-notices .notice-entry[open]').count()==2
        assert page.locator('#inmet-notices .notice-toggle-all').inner_text()=='Recolher todos'
        page.locator('#inmet-notices .notice-toggle-all').click()
        assert page.locator('#inmet-notices .notice-entry[open]').count()==0
        data['dashboard.json']['inmet_context']['notices']=[]
        data['dashboard.json']['bordering_notice_context']['notices']=[]
        policy['evidence']=[]
        policy['monitoring_state'] = 'partial'
        policy['numeric_support']['core_complete'] = False
        page.reload()
        page.get_by_role('heading', name='Dados insuficientes para classificar').wait_for()
        assert page.locator('#level-card').get_attribute('data-risk') == 'neutral'
        assert not page.locator('#bordering-alerts').is_visible()
        assert page.locator('#bordering-alerts').get_attribute('open') is None
        # Explicit policy: the published candidate is not replaced by a lower
        # still-current candidate when its individual validity expires.
        current_dashboard = data['dashboard.json']
        risk_policy = {
            'version': 1, 'maximum_age_minutes': 120, 'future_tolerance_minutes': 5,
            'expired_snapshot': 'no_automatic_reclassification',
            'retained_notices': 'separate_unconfirmed_official_context',
        }
        orange = {'level': 'laranja', 'basis': 'compatible_observation_and_forecast',
                  'reason': 'Medição e previsão concordantes.', 'valid_until': until,
                  'evidence': [{'source': 'fixture'}]}
        yellow = {'level': 'amarelo', 'basis': 'numeric_attention',
                  'reason': 'Referência individual vigente.', 'valid_until': until,
                  'evidence': [{'source': 'fixture'}]}
        current_dashboard['risk_classification'] = {
            'schema_version': 1, 'method_version': 'araquari-risk-v5',
            'kind': 'consultative_risk_level_not_official_decision',
            'official_level': None, 'generated_at': current_dashboard['generated_at'],
            'publication_policy': risk_policy, **orange, 'candidates': [orange, yellow],
        }
        page.reload()
        page.get_by_role('heading', name='Alerta', exact=True).wait_for()
        assert page.locator('#level-card').get_attribute('data-risk') == 'laranja'
        expired = (datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
        orange['valid_until'] = expired
        current_dashboard['risk_classification']['valid_until'] = expired
        page.reload()
        page.get_by_role('heading', name='Atualização necessária', exact=True).wait_for()
        assert page.locator('#level-card').get_attribute('data-risk') == 'neutral'
        assert page.locator('#level-kind').inner_text() == 'Classificação publicada vencida'
        assert not page.locator('[data-risk-level][aria-current]').count()
        assert not errors, errors
        context.close()
        browser.close()
    print('Browser UX checks passed: mobile/desktop, themes, dialogs, human names, exact rain windows, surrounding isolation, descriptive normality and missing data.')


if __name__ == '__main__':
    main()
