'use strict';
/* Optional, lazy-loaded operational products. No effect on the risk panel. */
(function(){
  const labels={open_meteo:'Open-Meteo',ecmwf:'ECMWF IFS',gfs:'NOAA GFS',inmet_notices:'INMET · avisos',inmet_forecast:'INMET · previsão',inmet_rain:'INMET · chuva recente',inmet_archive:'INMET · arquivo anual',inmet_catalog:'INMET · catálogo',cemaden_rain:'Cemaden · chuva',cemaden_sensors:'Cemaden · sensores',campus_ifc:'IFC Araquari',metar:'NOAA · METAR',cptec:'CPTEC/INPE',epagri_geo:'Epagri · cadastro',epagri_notices:'Epagri · avisos',epagri_bulletins:'Epagri · boletins',defesa_sc:'Defesa Civil SC',nasa_power:'NASA POWER'};
  const statuses={available:'Disponível',partial:'Parcial',cached:'Em cache',stale:'Desatualizado',unavailable:'Indisponível',not_configured:'Não configurado',access_restricted:'Acesso restrito',no_recent_data:'Sem leituras recentes',no_recent_reports:'Sem boletins recentes',no_recent_notices:'Sem avisos recentes',no_recent_bulletins:'Sem boletins recentes',no_recent_publications:'Sem publicações recentes',no_nearby_catalog_stations:'Sem estações próximas',no_nearby_stations:'Sem estações próximas',unknown:'Não confirmado'};
  const models={best_match:'Open-Meteo · seleção automática',ecmwf_ifs025:'ECMWF IFS',ncep_gfs_global:'NOAA GFS'};
  const stations={'420130701A':'Rainha','420130702A':'Porto Grande','420130704A':'Centro'};
  const refs={araquari_model_reference:'Referência do modelo',model_run:'Rodada do modelo',araquari_observation:'Observação local',regional_observation:'Observação regional',forecast_issue:'Emissão da previsão',delayed_regional_observation:'Observação histórica',official_publication:'Publicação oficial',notice_publication:'Publicação do aviso',bulletin_publication:'Publicação do boletim',metadata_retrieval:'Consulta de cadastro',station_reading:'Leitura instrumental'};
  const units={locations:'localidades',aerodromes:'aeródromos',validated_rain_minutes_24h:'min de chuva validada em 24 h'};
  const date=v=>Number.isFinite(Date.parse(v))?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}).format(new Date(v)):'não informado';
  const num=v=>Number.isFinite(v)?v.toLocaleString('pt-BR',{maximumFractionDigits:3}):'—';
  const validClock=v=>typeof v==='string'&&Number.isFinite(Date.parse(v));
  function matches(data,manifest,kind,now=Date.now()){
    return !!(manifest&&!manifest.fixture_mode&&manifest.schema_version===1&&validClock(manifest.generated_at)&&Date.parse(manifest.generated_at)<=now+600000
      &&manifest.publication_at===manifest.generated_at&&data&&!data.fixture_mode&&data.schema_version===1&&data.kind===kind&&data.generated_at===manifest.generated_at&&data.publication_at===manifest.generated_at);
  }
  function healthRows(data){
    if(!Array.isArray(data?.sources)||data.sources.length!==18||new Set(data.sources.map(r=>r?.id)).size!==18||data.sources.some(r=>!labels[r?.id]||!statuses[r.status]))return null;
    return data.sources.map(r=>({source:labels[r.id],status:statuses[r.status],
      reference:r.reference_at?(refs[r.reference_kind]||'Referência')+': '+date(r.reference_at):'Referência original não informada',
      lastSuccess:'Última consulta bem-sucedida conhecida: '+date(r.last_successful_check_at),
      coverage:r.coverage&&Number.isInteger(r.coverage.available)&&Number.isInteger(r.coverage.expected)&&r.coverage.available>=0&&r.coverage.available<=r.coverage.expected&&units[r.coverage.unit]?`${r.coverage.available}/${r.coverage.expected} ${units[r.coverage.unit]}`:'Cobertura não quantificada',
      metricCoverage:Array.isArray(r.metric_coverage)?r.metric_coverage.filter(m=>m&&typeof m.fresh==='boolean').length?`${r.metric_coverage.filter(m=>m.fresh).length}/${r.metric_coverage.length} variáveis recentes; ${r.metric_coverage.filter(m=>m.fresh&&m.instrument_quality==='confirmed').length} com flags conferidas`:'' : '',
      failures:Number.isInteger(r.consecutive_failed_publications)&&r.consecutive_failed_publications>0?`${r.consecutive_failed_publications} publicação(ões) seguidas com falha/desatualização`:'',
      retry:r.attempt_state==='retry_deferred'?'Retentativa adiada'+(validClock(r.next_attempt_at)?' até '+date(r.next_attempt_at):''):''}));
  }
  function cadenceSummary(data){
    const c=data?.publication_cadence;
    if(!c)return null; // legacy product or missing diagnostic
    const step=1800000,first=Date.parse(c.first_slot_at),last=Date.parse(c.open_slot_at),generated=Date.parse(data.generated_at);
    if(c.kind!=='nominal_generation_slots_not_continuous_availability'||c.version!==1||c.slot_minutes!==30
      ||c.retention_slots!==1440||!['initialized','continued','restarted_after_unavailable'].includes(c.continuity_status)
      ||![first,last,generated].every(Number.isFinite)||first%step!==0||last%step!==0
      ||last!==Math.floor(generated/step)*step||first>last||(last-first)/step>=1440
      ||!Array.isArray(c.observed_slot_ids)||!c.observed_slot_ids.length||c.observed_slot_ids.length>1440)return null;
    const slots=c.observed_slot_ids,start=first/step,current=last/step,expected=current-start;
    if(slots.some((v,i)=>!Number.isInteger(v)||v<start||v>current||(i>0&&slots[i-1]>=v))||slots.at(-1)!==current
      ||c.closed_slots_expected!==expected||c.closed_slots_observed!==slots.length-1
      ||c.closed_slots_without_generation!==expected-slots.length+1)return null;
    const prefix='Desde '+date(c.first_slot_at)+': ';
    return {status:expected?'measured':'initializing',continuity:c.continuity_status,
      label:expected?prefix+c.closed_slots_observed+'/'+expected+' janelas fechadas de 30 min com geração registrada; '+c.closed_slots_without_generation+' sem geração registrada.'
        :prefix+'ainda não há janelas fechadas para avaliar.',
      note:'A janela atual não entra na contagem. Trata-se de cobertura nominal de gerações, não de disponibilidade contínua do site.'};
  }
  const minimumPairs=10;
  function validVerification(data){
    if(data?.location_id!=='araquari'||!Array.isArray(data.captures)||data.captures.length>450||!Array.isArray(data.metrics)||data.metrics.length>54
      ||(data.min_pairs!==undefined&&data.min_pairs!==minimumPairs))return false;
    if(data.metrics.some(m=>!m||!Object.hasOwn(models,m.model)||!Object.hasOwn(stations,m.station)||![24,48,72].includes(m.horizon_hours)||!['precipitation_mm','temperature_c'].includes(m.variable)
      ||!['sampled','matched','missing_observation','pending'].every(k=>Number.isSafeInteger(m[k])&&m[k]>=0&&m[k]<=data.captures.length)||m.sampled!==m.matched+m.missing_observation+m.pending
      ||(m.matched<minimumPairs?[m.mae,m.bias,m.rmse].some(x=>x!==null):![m.mae,m.bias,m.rmse].every(Number.isFinite))))return false;
    return new Set(data.metrics.map(m=>[m.model,m.station,m.horizon_hours,m.variable].join('|'))).size===data.metrics.length;
  }
  function verificationSummary(data){
    if(!validVerification(data))return null;
    const totals={sampled:0,matched:0,missing:0,pending:0,reportable:0,groups:data.metrics.length};
    for(const m of data.metrics){
      totals.sampled+=m.sampled;totals.matched+=m.matched;totals.missing+=m.missing_observation;totals.pending+=m.pending;
      if(m.matched>=minimumPairs)totals.reportable++;
    }
    const mature=totals.matched+totals.missing;
    const status=!totals.sampled?'no_samples':!mature?'waiting':!totals.matched?'no_matches':!totals.reportable?'insufficient':totals.reportable<totals.groups?'partial':'ready';
    return {...totals,mature,status};
  }
  function verificationRows(data){
    if(!validVerification(data))return null;
    return data.metrics.map(m=>({model:models[m.model],station:stations[m.station],horizon:m.horizon_hours+' h',variable:m.variable==='precipitation_mm'?'Chuva 1 h (mm)':'Temperatura (°C)',
      sample:m.matched+'/'+m.sampled+' pares',missing:m.missing_observation+' ausentes · '+m.pending+' pendentes',mae:num(m.mae),bias:num(m.bias),rmse:num(m.rmse)}));
  }
  function el(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;}
  function table(host,headers,rows){
    const wrap=el('div');wrap.className='operational-table-wrap';wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Tabela rolável de dados');
    const t=el('table');t.className='operational-table';const head=el('thead'),h=el('tr');
    for(const title of headers){const cell=el('th',title);cell.scope='col';h.append(cell);}head.append(h);t.append(head);
    const body=el('tbody');for(const row of rows){const tr=el('tr');for(const parts of row){const td=el('td',parts[0]);for(const part of parts.slice(1))if(part)td.append(el('small',part));tr.append(td);}body.append(tr);}t.append(body);wrap.append(t);host.append(wrap);return wrap;
  }
  const verificationMessages={
    no_samples:'Ainda não há amostras para avaliação.',
    waiting:'Aguardando o prazo de maturação das observações.',
    no_matches:'Sem observações comparáveis nos pares maduros.',
    insufficient:'Há pares válidos, mas nenhum grupo atingiu o mínimo para calcular erros.',
    partial:'Apenas parte dos grupos atingiu o mínimo para calcular erros.',
    ready:'Todos os grupos amostrados atingiram o mínimo para calcular erros.'
  };
  function render(host,data,type){
    const prior=type==='verification'?host.querySelector('#verification-detail-table'):null;
    const priorWrap=prior?.querySelector('.operational-table-wrap');
    const focus=prior&&document.activeElement===prior.querySelector('summary')?'summary':priorWrap&&document.activeElement===priorWrap?'table':null;
    const scroll=priorWrap?[priorWrap.scrollLeft,priorWrap.scrollTop]:null;
    host.replaceChildren();
    host.append(el('p','Publicação: '+date(data.generated_at)+'. '+(Date.now()-Date.parse(data.generated_at)>10800000?'Dados desatualizados. ':'')));
    if(type==='health'){
      const rows=healthRows(data);if(!rows)throw Error('contrato');
      if(data.history_status==='previous_unavailable')host.append(el('p','Histórico operacional anterior indisponível; continuidade interrompida.'));
      table(host,['Produto','Estado na publicação','Referência e consulta','Cobertura'],rows.map(r=>[[r.source],[r.status,r.failures,r.retry],[r.reference,r.lastSuccess],[r.coverage,r.metricCoverage]]));
      const last=Array.isArray(data.daily)?data.daily.at(-1):null;
      if(Number.isInteger(last?.publications))host.append(el('p',`${last.publications} publicação(ões) registradas no último dia amostrado.`));
      const cadence=cadenceSummary(data);
      if(cadence){
        if(cadence.continuity==='restarted_after_unavailable')host.append(el('p','A cobertura de janelas foi reiniciada após indisponibilidade do histórico.'));
        host.append(el('p',cadence.label),el('p',cadence.note));
      }else if(data.publication_cadence!==undefined&&data.publication_cadence!==null)host.append(el('p','Cobertura nominal de gerações não verificável.'));
    }else{
      const rows=verificationRows(data),overview=verificationSummary(data);if(!rows||!overview)throw Error('contrato');
      if(['history_unavailable','invalid_previous'].includes(data.recovery_status))host.append(el('p','Continuidade amostral reiniciada: histórico anterior indisponível.'));
      const status=el('p');status.className='verification-status';status.dataset.status=overview.status;status.append(el('strong',verificationMessages[overview.status]));host.append(status);
      host.append(el('p',`${num(data.captures.length)} capturas preservadas · ${num(overview.sampled)} pares potenciais · ${num(overview.mature)} maduros.`));
      if(!rows.length)return;
      const counts=el('dl');counts.className='verification-counts';
      for(const [label,value] of [['Pares válidos',overview.matched],['Sem observação comparável',overview.missing],['Ainda pendentes',overview.pending]]){
        const item=el('div');item.append(el('dt',label),el('dd',num(value)));counts.append(item);
      }
      host.append(counts,el('p',`${num(overview.reportable)}/${num(overview.groups)} grupos com pelo menos ${minimumPairs} pares válidos. A contagem inclui combinações de modelo, estação, variável e antecedência; não são observações independentes.`));
      host.append(el('p','Chuva de 1 h exige fim de intervalo idêntico; temperatura, diferença de até 5 min. Ausência de par não é chuva zero. Antecedência da captura, não da rodada.'));
      const detail=el('details');detail.id='verification-detail-table';detail.className='source-disclosure verification-details';detail.open=prior?.open===true;
      const heading=el('summary');heading.append(el('span',`Resultados por grupo (${rows.length})`));detail.append(heading);host.append(detail);
      const wrap=table(detail,['Modelo / estação','Variável / antecedência','Pares','MAE','Viés','RMSE'],rows.map(r=>[[r.model,r.station],[r.variable,r.horizon],[r.sample,r.missing],[r.mae],[r.bias],[r.rmse]]));
      host.append(el('p','Amostras podem diferir entre grupos. Não extrapolar para o município ou usar como ranking.'));
      if(detail.open&&scroll){wrap.scrollLeft=scroll[0];wrap.scrollTop=scroll[1];}
      if(focus==='summary')heading.focus({preventScroll:true});
      else if(focus==='table'&&detail.open)wrap.focus({preventScroll:true});
    }
  }
  async function json(path){
    const c=new AbortController(),timer=setTimeout(()=>c.abort(),15000);
    try{const r=await fetch(path,{cache:'no-store',signal:c.signal});if(!r.ok)throw Error('HTTP');return await r.json();}finally{clearTimeout(timer);}
  }
  function readLatest(){
    const read=()=>json('./data/latest.json');
    return typeof PublicationRefresh!=='undefined'&&typeof PublicationRefresh.shareLatest==='function'?PublicationRefresh.shareLatest(read):read();
  }
  function attach(panelId,hostId,flag,path,kind,type){
    const panel=document.getElementById(panelId),host=document.getElementById(hostId);if(!panel||!host)return;
    let loading=false,version=null;
    async function load(){
      if(loading||!panel.open||document.hidden||panel.closest('[hidden]'))return;loading=true;
      try{
        const manifest=await readLatest();
        if(!manifest||manifest.fixture_mode||manifest.schema_version!==1||!validClock(manifest.generated_at)||Date.parse(manifest.generated_at)>Date.now()+600000||manifest.publication_at!==manifest.generated_at)throw Error('manifest');
        if(manifest[flag]!==true){version=null;host.replaceChildren(el('p','Produto ainda não publicado nesta versão.'));return;}
        if(version&&Date.parse(manifest.generated_at)<Date.parse(version))throw Error('publicação anterior');
        // Re-render same-version data when opened again so the age label updates.
        const data=await json(path);
        if(!matches(data,manifest,kind))throw Error('publicação');
        render(host,data,type);version=data.generated_at;
      }catch{host.replaceChildren(el('p','Não foi possível consultar um produto coerente com a publicação. Nova tentativa automática.'));version=null;}
      finally{loading=false;}
    }
    panel.addEventListener('toggle',()=>{if(panel.open)load();});
    document.getElementById('reload')?.addEventListener('click',load);
    setInterval(load,60000);
    document.addEventListener('visibilitychange',load);
    document.addEventListener('observatorysectionchange',load);
    window.addEventListener('online',load);
    // The hash handler can already have opened an ancestor disclosure before
    // this module is attached. The same visibility/expanded guard applies.
    if(panel.open)load();
  }
  window.OperationalData={matches,healthRows,verificationRows,verificationSummary,cadenceSummary};
  attach('operational-health-panel','operational-health-data','system_health_published','./data/system_health.json','araquari_system_health_not_meteorological_risk','health');
  attach('verification-panel','verification-data','forecast_verification_published','./data/forecast_verification.json','araquari_sampled_forecast_observation_verification','verification');
})();
