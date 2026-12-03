'use strict';
/* Same deterministic evidence presentation on home and detailed pages. */
(function(){
  const names={rain:'Chuva',wind:'Vento',temperature:'Temperatura'};
  const fieldNames={rain_1h_mm:'chuva em 1 h',rain_24h_mm:'chuva em 24 h',wind_kmh:'vento',gust_kmh:'rajada'};
  const number=v=>Number.isFinite(v)?v.toLocaleString('pt-BR',{maximumFractionDigits:1}):'—';
  const date=v=>Number.isFinite(Date.parse(v))?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}).format(new Date(v)):'horário não informado';
  const live=(r,now)=>Number.isFinite(Date.parse(r?.valid_until))&&now<Date.parse(r.valid_until);
  function valid(data){return data?.schema_version===1&&data.kind==='araquari_multisource_weather_not_institutional_level'&&data.location_id==='araquari'&&Array.isArray(data.observations)&&Array.isArray(data.signals)&&Array.isArray(data.notices)&&Array.isArray(data.station_registry)&&data.formal_level===null;}
  const thermoFields=new Set(['temperature_c','humidity_pct','pressure_hpa']);
  const isCampus=r=>r?.source==='ifc'||r?.station==='ifc-araquari';
  const thermoEligible=(r,field)=>!thermoFields.has(field)||!isCampus(r)||r.instrument_quality==='confirmed';
  function unconfirmedLocal(data,field,now=Date.now()){
    if(!thermoFields.has(field))return [];
    return (Array.isArray(data?.observations)?data.observations:[]).filter(r=>isCampus(r)&&r.variable===field&&Number.isFinite(r.value)
      &&r.instrument_quality!=='rejected'&&!thermoEligible(r,field)&&live(r,now)
      &&Number.isFinite(Date.parse(r.end_at))&&Date.parse(r.end_at)<=now);
  }
  function currentStats(data,field,now=Date.now()){
    const members=data?.statistics?.[field]?.members;
    const rows=(Array.isArray(members)?members:[]).filter(r=>live(r,now)&&Number.isFinite(r?.value)&&thermoEligible(r,field));
    if(!rows.length)return null;
    const values=rows.map(r=>r.value).sort((a,b)=>a-b),mid=Math.floor(values.length/2);
    return {members:rows,count:rows.length,mean:values.reduce((a,b)=>a+b,0)/values.length,median:values.length%2?values[mid]:(values[mid-1]+values[mid])/2,max:values.at(-1),min:values[0],unit:rows[0].unit};
  }
  const riskNames={verde:'Normalidade',azul:'Preparação',amarelo:'Atenção',laranja:'Alerta',vermelho:'Alerta máximo',roxo:'Calamidade'};
  const hasPublicationPolicy=product=>!!product&&Object.prototype.hasOwnProperty.call(product,'publication_policy');
  function riskPublicationCurrent(product,now=Date.now()){
    if(!hasPublicationPolicy(product))return true; // pre-policy historical products
    const p=product.publication_policy,t=Date.parse(product.generated_at);
    return !!p&&p.version===1&&p.maximum_age_minutes===120&&p.future_tolerance_minutes===5
      &&p.expired_snapshot==='no_automatic_reclassification'
      &&p.retained_notices==='separate_unconfirmed_official_context'
      &&Number.isFinite(t)&&now-t>=-300000&&now-t<=7200000;
  }
  function coverageSummary(product,now=Date.now(),publicationCurrent=true){
    if(!product||product.method_version!=='araquari-risk-v5'||product.information_sufficiency?.kind!=='coverage_of_normality_requirements_not_risk_or_probability')return null;
    const rows=product.requirements;
    if((!hasPublicationPolicy(product)&&!publicationCurrent)||!riskPublicationCurrent(product,now))return {status:'stale',label:'Cobertura informacional: atualização necessária'};
    if(!Array.isArray(rows)||!rows.length||rows.some(r=>!r||typeof r.id!=='string')||new Set(rows.map(r=>r.id)).size!==rows.length)return null;
    const covered=rows.filter(r=>r.available===true&&live(r,now)).length;
    const status=covered===rows.length?'complete':'limited';
    return {status,covered,total:rows.length,label:'Cobertura informacional: '+(status==='complete'?'completa nos requisitos monitorados':'limitada')+' ('+covered+'/'+rows.length+')'};
  }
  function riskLevel(product,now=Date.now()){
    const neutral={color:'neutral',active:null,title:'Sem classificação',kind:'Dados parciais',reason:'Faltam referências atuais para definir o nível.'};
    if(!product||!['araquari-risk-v2','araquari-risk-v3','araquari-risk-v4','araquari-risk-v5'].includes(product.method_version)||product.kind!=='consultative_risk_level_not_official_decision'||product.official_level!==null||!Array.isArray(product.candidates))return neutral;
    if(hasPublicationPolicy(product)){
      const stale={...neutral,title:'Atualização necessária',kind:'Classificação publicada vencida',reason:'A classificação publicada perdeu atualidade ou validade. Consulte os avisos oficiais e aguarde nova avaliação.'};
      if(!riskPublicationCurrent(product,now))return stale;
      if(product.level===null)return product.valid_until===null?neutral:stale;
      const selected=product.candidates.find(c=>c&&c.level===product.level&&c.reason===product.reason
        &&c.basis===product.basis&&c.valid_until===product.valid_until&&Array.isArray(c.evidence)&&c.evidence.length);
      if(!selected||!live(selected,now)||!riskNames[product.level]||product.level==='roxo')return stale;
      return {color:product.level,active:product.level,title:riskNames[product.level],kind:'Consultivo',reason:product.reason};
    }
    if(!Number.isFinite(Date.parse(product.generated_at))||Date.parse(product.generated_at)>now+600000)return neutral;
    const order=Object.keys(riskNames);
    const candidates=product.candidates.filter(c=>c&&order.includes(c.level)&&c.level!=='roxo'&&typeof c.reason==='string'&&Array.isArray(c.evidence)&&c.evidence.length&&live(c,now)).sort((a,b)=>order.indexOf(b.level)-order.indexOf(a.level));
    const c=candidates[0];return c?{color:c.level,active:c.level,title:riskNames[c.level],kind:'Consultivo',reason:c.reason}:neutral;
  }
  // Display the deadline of the published decision, not the longer
  // validity of its individual source. Never extend or recalculate risk.
  function riskPublicationDeadline(product,now=Date.now()){
    if(!hasPublicationPolicy(product)||!riskLevel(product,now).active)return null;
    const evidence=Date.parse(product.valid_until);
    const limit=Date.parse(product.generated_at)+product.publication_policy.maximum_age_minutes*60000;
    return evidence<=limit?product.valid_until:new Date(limit).toISOString();
  }
  function presentation(data,now=Date.now()){
    return data?.risk_classification?riskLevel(data.risk_classification,now):null;
  }
  function element(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;}
  const riskBasisNames={
    numeric_attention:'Medição ou previsão quantitativa',
    approximate_local_observation:'Medição local aproximada',
    compatible_observation_and_forecast:'Medição e previsão concordantes',
    compatible_observation_and_additional_model:'Medição e previsão concordantes',
    applicable_official_notice:'Aviso oficial aplicável',
    positive_notice_pending_time_verification:'Aviso com validade a confirmar',
    qualitative_epagri_evidence:'Publicação Epagri/Ciram',
    inmet_qualitative_forecast_attention:'Previsão qualitativa do INMET',
    cptec_qualitative_forecast_attention:'Previsão qualitativa do CPTEC/INPE',
    scoped_dated_publication_attention:'Boletim meteorológico',
    observed_shorter_window_lower_bound_24h:'Chuva observada em intervalo menor',
    complete_monitored_coverage:'Cobertura das fontes monitoradas',
    qualitative_monitored_coverage:'Cobertura com previsão qualitativa'
  };
  const rowsOf=value=>Array.isArray(value)?value.filter(r=>r&&typeof r==='object'):[];
  function riskDetailModel(product,now=Date.now()){
    const risk=riskLevel(product,now);
    const order=Object.keys(riskNames);
    const candidates=rowsOf(product?.candidates).filter(c=>order.includes(c.level)&&c.level!=='roxo'&&typeof c.reason==='string'&&Array.isArray(c.evidence)&&c.evidence.length);
    const active=[],expired=[];
    // Group repeating reasons without dropping the individual validity or source.
    const groups=new Map();
    for(const c of candidates){
      const current=live(c,now),key=JSON.stringify([current,c.level,c.basis,c.reason]);
      if(!groups.has(key)){
        const g={level:c.level,basis:c.basis,reason:c.reason,entries:[]};
        groups.set(key,g);(current?active:expired).push(g);
      }
      groups.get(key).entries.push(c);
    }
    const sort=(a,b)=>order.indexOf(b.level)-order.indexOf(a.level);
    active.sort(sort);expired.sort(sort);
    const requirements=rowsOf(product?.requirements).map(r=>({...r,current:!!r.available&&live(r,now)}));
    const levels=rowsOf(product?.levels).filter(r=>order.includes(r.id)&&typeof r.criterion==='string');
    return {risk,active,expired,requirements,levels,
      activeCount:candidates.filter(c=>live(c,now)).length,expiredCount:candidates.filter(c=>!live(c,now)).length,
      covered:requirements.filter(r=>r.current).length,
      validUntil:risk.active?(hasPublicationPolicy(product)?product.valid_until:active.find(g=>g.level===risk.active&&g.reason===risk.reason)?.entries[0]?.valid_until):null};
  }
  function riskSource(e,registry){
    if(!e||typeof e!=='object')return '';
    const station=registry.find(r=>r.id===e.station||r.id===e.code)?.name;
    if(station)return station;
    const source=e.source||e.name||e.label||'';
    const aliases={'ifc':'IFC Araquari','cemaden-rain':'Cemaden','cemaden-sensors':'Cemaden','open_meteo':'Open-Meteo','best_match':'Open-Meteo','metar':'NOAA/METAR'};
    return aliases[source]||String(source);
  }
  function riskRequirementNote(r){
    const notes=[];
    if(r.resolution==='qualitative_daily_or_period'){
      const sources=[...new Set(rowsOf(r.evidence).filter(e=>e.period&&e.source).map(e=>e.source))];
      notes.push((sources.length?sources.join('/')+' ':'Previsão ')+'diário/por turno');
    }else if(r.resolution==='hourly_quantitative')notes.push('Previsão horária');
    if(r.spatial_scope==='regional_reference')notes.push('Referência regional');
    if(rowsOf(r.evidence).some(e=>e.retained_previous))notes.push('Consulta anterior válida');
    if(r.current)notes.push('Até '+date(r.valid_until));
    else if(r.valid_until)notes.push('Última validade: '+date(r.valid_until));
    return notes.join(' · ');
  }
  function sourceLimitations(data){
    const labels={open_meteo:'Open-Meteo',cemaden_rain:'Cemaden chuva',cemaden_sensors:'Cemaden sensores',campus_ifc:'IFC',inmet_notices:'INMET avisos',inmet_forecast:'INMET previsão',inmet_rain:'INMET horário',defesa_sc:'Defesa Civil SC',epagri_notices:'Epagri avisos'};
    const status={partial:'parcial',stale:'desatualizado',unavailable:'indisponível',not_configured:'não configurado',access_restricted:'acesso restrito',unknown:'não confirmado'};
    return [...new Set(rowsOf(data?.source_limitations).filter(r=>labels[r.id]&&status[r.status]).map(r=>labels[r.id]+' '+status[r.status]))];
  }
  function renderRisk(target,data,now,saved,focused){
    const product=data.risk_classification,model=riskDetailModel(product,now),{risk}=model;
    const registry=rowsOf(data.station_registry);
    const box=element('details','risk-analysis');
    box.id='risk-classification-detail';box.dataset.risk=risk.color;box.dataset.riskPanel='main';
    box.open=saved.get('main')===true;
    const summary=element('summary','risk-summary');
    const heading=element('span','risk-summary-heading','Classificação de risco');
    const level=element('span','risk-summary-level');
    const dot=element('span','risk-indicator');dot.setAttribute('aria-hidden','true');
    level.append(dot,element('strong','risk-level-name',risk.title));
    const main=element('span','risk-summary-main');
    main.append(heading,level,element('span','risk-summary-reason',risk.reason));
    const meta=element('span','risk-summary-meta');
    meta.append(element('span','risk-summary-kind','Araquari · '+risk.kind));
    const deadline=riskPublicationDeadline(product,now)||model.validUntil;
    if(deadline)meta.append(element('span','','Válida até '+date(deadline)));
    if(deadline&&Date.parse(deadline)<Date.parse(model.validUntil))meta.append(element('span','','Limite de atualização da classificação'));
    const information=coverageSummary(product,now,Number.isFinite(Date.parse(product.generated_at))&&now-Date.parse(product.generated_at)<=10800000);
    if(information)meta.append(element('span','',information.label));
    else if(model.requirements.length)meta.append(element('span','',model.covered+'/'+model.requirements.length+' requisitos de normalidade disponíveis'));
    const limitations=sourceLimitations(data);
    if(limitations.length)meta.append(element('span','','Limitações das fontes na publicação: '+limitations.join('; ')+'.'));
    const action=element('span','risk-summary-action');
    action.append(element('span','risk-closed-label','Ver detalhes'),element('span','risk-open-label','Recolher'));
    summary.append(main,meta,action);box.append(summary);
    const body=element('div','risk-analysis-body');
    body.append(element('p','risk-note','Classificação consultiva de Araquari, baseada nas categorias da PN 13/2026. A decisão sobre atividades cabe à autoridade institucional competente.'));
    const criterion=model.levels.find(l=>l.id===risk.active);
    if(criterion){
      const current=element('div','risk-current-criterion');
      current.append(element('h3','','Critério do nível atual'),element('p','',criterion.criterion));
      body.append(current);
    }
    function disclosure(key,label,initial=false){
      const panel=element('details','risk-subpanel');panel.dataset.riskPanel=key;
      panel.open=saved.has(key)?saved.get(key):initial;
      panel.append(element('summary','',label));body.append(panel);return panel;
    }
    function evidenceList(groups,host,current){
      if(!groups.length){
        host.append(element('p','risk-note',current?'Nenhuma evidência classificatória vigente. Consulte a cobertura das fontes.':'Nenhum registro vencido nesta publicação.'));
        return;
      }
      const list=element('ul','risk-evidence-list');
      for(const g of groups){
        const item=element('li','risk-evidence-item');
        const h=element('div','risk-evidence-heading');
        const tag=element('span','risk-evidence-level',riskNames[g.level]);tag.dataset.risk=g.level;
        h.append(tag,element('span','risk-evidence-basis',riskBasisNames[g.basis]||'Referência meteorológica'));
        if(g.entries.length>1)h.append(element('span','risk-evidence-count',g.entries.length+' referências'));
        item.append(h,element('p','risk-evidence-reason',g.reason));
        const details=element('ul','risk-reference-list');
        const seen=new Set();
        for(const c of g.entries){
          const sources=[...new Set(rowsOf(c.evidence).map(e=>riskSource(e,registry)).filter(Boolean))];
          // Coverage candidates already have their requirements listed below.
          const sourceText=g.level==='verde'?'Cobertura avaliada':sources.join(' · ')||'Referência sem fonte detalhada';
          const line=sourceText+' · '+(current?'Até ':'Venceu em ')+date(c.valid_until);
          if(!seen.has(line)){details.append(element('li','',line));seen.add(line);}
        }
        item.append(details);list.append(item);
      }
      host.append(list);
    }
    const active=disclosure('evidence','Evidências vigentes · '+model.activeCount,!!risk.active);
    evidenceList(model.active,active,true);
    if(hasPublicationPolicy(product)&&!risk.active&&model.activeCount)body.append(element('p','risk-note','Há referências individuais ainda vigentes; elas não constituem uma nova classificação publicada.'));
    const coverage=disclosure('coverage','Cobertura para Normalidade'+(model.requirements.length?' · '+model.covered+'/'+model.requirements.length:''),!risk.active);
    coverage.append(element('p','risk-note','A ausência de uma referência não é indicação de segurança. Esta cobertura informa os requisitos de Normalidade, não a intensidade do risco.'));
    if(model.requirements.length){
      const list=element('ul','risk-coverage-list');
      for(const r of model.requirements){
        const item=element('li','risk-coverage-item');
        const status=element('span','risk-coverage-status',r.current?'Disponível':'Ausente ou vencida');status.dataset.available=String(r.current);
        item.append(element('strong','',r.label||'Referência'),status);
        const note=riskRequirementNote(r);if(note)item.append(element('small','',note));
        list.append(item);
      }
      coverage.append(list);
    }else coverage.append(element('p','risk-note','Cobertura não informada nesta publicação.'));
    const criteria=disclosure('criteria','Critérios dos seis níveis');
    const levels=element('ol','risk-level-list');
    for(const r of model.levels){
      const item=element('li','risk-level-item');item.dataset.risk=r.id;
      const title=element('strong','',riskNames[r.id]||r.name);
      if(r.id===risk.active){title.append(element('span','risk-current-tag','Atual'));item.setAttribute('aria-current','true');}
      item.append(title,element('p','',r.criterion));levels.append(item);
    }
    criteria.append(levels);
    if(model.expiredCount)evidenceList(model.expired,disclosure('expired','Referências vencidas · '+model.expiredCount),false);
    const link=element('a','risk-method-link','Critérios completos e limites do algoritmo ↗');link.href='https://github.com/guimig/criseclimatica/blob/main/docs/CLASSIFICACAO_CONSULTIVA.md';link.target='_blank';link.rel='noopener noreferrer';
    body.append(link);box.append(body);target.append(box);
    if(focused){const panel=Array.from(box.querySelectorAll('details[data-risk-panel]')).find(d=>d.dataset.riskPanel===focused);const node=focused==='main'?summary:panel?.querySelector('summary');node?.focus({preventScroll:true});}
  }
  function render(target,data,detailed=false){
    if(!target)return;
    const saved=new Map(Array.from(target.querySelectorAll('details[data-risk-panel]')).map(d=>[d.dataset.riskPanel,d.open]));
    const savedSynthesis=new Map(Array.from(target.querySelectorAll('details[data-synthesis-panel]')).map(d=>[d.dataset.synthesisPanel,d.open]));
    const activeElement=document.activeElement,focused=activeElement?.tagName==='SUMMARY'&&target.contains(activeElement)?activeElement.parentElement?.dataset.riskPanel:null;
    const focusedSynthesis=activeElement?.tagName==='SUMMARY'&&target.contains(activeElement)?activeElement.parentElement?.dataset.synthesisPanel:null;
    target.replaceChildren();
    if(!valid(data)){target.append(element('p','','Síntese local indisponível nesta publicação.'));return;}
    const now=Date.now();
    if(detailed&&data.risk_classification)renderRisk(target,data,now,saved,focused);
    let content=target,overview=null;
    const evidenceGroups=element('div','synthesis-evidence-groups');
    function disclosure(key,title,cls='synthesis-method'){
      const panel=element('details',cls);
      panel.dataset.synthesisPanel=key;
      panel.open=savedSynthesis.get(key)===true;
      panel.append(element('summary','',title));
      return panel;
    }
    if(detailed){
      // Keep the consultative classification visible; detailed analysis is optional.
      overview=disclosure('overview','Síntese meteorológica de Araquari','synthesis-overview');
      overview.id='local-synthesis-overview';
      const summary=overview.querySelector('summary');
      summary.replaceChildren(element('span','synthesis-overview-title','Síntese meteorológica de Araquari'),element('span','synthesis-overview-description','Observações, previsões, fontes e histórico'));
      content=element('div','synthesis-overview-content');
      overview.append(content);target.append(overview);
      const group=(key,title)=>{const panel=disclosure(key,title);evidenceGroups.append(panel);return panel;};
      if(data.forecast_ranges?.length){const box=group('forecast-agreement','Concordância entre previsões');for(const r of data.forecast_ranges){
        const members=(r.members||[]).filter(m=>live(m,now));if(!members.length)continue;
        box.append(element('p','small',`${fieldNames[r.variable]||r.variable}: ${number(Math.min(...members.map(m=>m.value)))}–${number(Math.max(...members.map(m=>m.value)))} ${members[0].unit}${r.attention_disagreement?' · divergência sobre atenção':''}.`));
        for(const m of members)box.append(element('p','small',`${m.source}: ${number(m.value)} ${m.unit}${m.retained_previous?' · consulta anterior válida':''}.`));
      }box.append(element('p','small','Modelos compartilham o Open-Meteo. A faixa não representa probabilidade; um sinal válido de atenção não é diluído pelos demais.'));}
      const daily=(data.daily_quantitative||[]).filter(r=>live(r,now));
      if(daily.length){const box=group('daily-temperature','Temperaturas diárias por fonte');for(const r of daily.slice(0,14))box.append(element('p','small',`${r.day.split('-').reverse().join('/')} · ${r.source}: ${number(r.minimum_c)}–${number(r.maximum_c)} °C${r.kind==='extremes_of_24_hourly_samples'?' · extremos de 24 amostras horárias':' · extremos diários informados'}.`));}
      if(data.antecedent_rain?.windows?.length){const box=group('antecedent-rain','Chuva antecedente');for(const r of data.antecedent_rain.windows){const members=r.members.filter(m=>live(m,now));if(!members.length)continue;
        box.append(element('p','small',`${r.hours} h · ${members.length} estações · maior: ${number(Math.max(...members.map(m=>m.value)))} mm${members.some(m=>m.quality==='estimated')?' · inclui estimativa IFC':''}.`));
        for(const m of members)box.append(element('p','small',`${data.station_registry.find(s=>s.id===m.station)?.name||m.station}: ${number(m.value)} mm · ${date(m.end_at)}.`));
      }box.append(element('p','small','Janelas diferentes permanecem separadas. Não são novos limites da norma.'));}
      if(data.publication_evidence?.length||data.pending_publications?.length){const box=group('publications','Boletins e publicações avaliados');
        for(const r of data.publication_evidence||[]){box.append(element('p','small',`${r.source}: ${r.title} · ${live(r,now)?'evidência válida':'vencida'} · ${r.scope==='municipality_explicit'?'Araquari':'referência regional'} · até ${date(r.valid_until)}.`));box.append(element('p','small',r.summary));
          if(/^https:\/\/(?:ciram\.epagri\.sc\.gov\.br|(?:www\.)?defesacivil\.sc\.gov\.br)\//.test(r.url)){const a=element('a','','Ler publicação completa ↗');a.href=r.url;a.target='_blank';a.rel='noopener noreferrer';box.append(a);}}
        for(const r of data.pending_publications||[])box.append(element('p','small',`${r.source}: ${r.title} · ${r.reason==='expired_event_window'?'janela do evento encerrada':'contexto; sem região, período ou indicação positiva suficientes para classificação'}.`));
      }
      if(data.sensor_inventory?.length){const box=group('sensor-inventory','Sensores locais avaliados');for(const r of data.sensor_inventory)box.append(element('p','small',`${data.station_registry.find(s=>s.id===r.station)?.name||r.station} · ${r.name||'Sensor '+r.sensor_id}: ${number(r.value)} ${r.unit||'unidade não confirmada'} · ${r.use==='temperature_observation'?'temperatura na síntese':'contexto; unidade, intervalo ou referência de risco não confirmados'}.`));}
    }
    content.append(element(detailed?'h2':'h3','','Observações e previsões'));
    const grid=element('div','synthesis-grid');
    for(const [name,fields] of Object.entries({rain:['rain_24h_mm','rain_1h_mm'],wind:['gust_kmh','wind_kmh'],temperature:['temperature_c']})){
      const box=element('article','synthesis-item');box.append(element('h4','',names[name]));
      const field=fields.find(f=>currentStats(data,f,now)),stat=field?currentStats(data,field,now):null;
      if(stat){box.append(element('p','',`${detailed||name==='rain'?(fieldNames[field]||'Temperatura')+': ':''}${number(stat.median)} ${stat.unit}${stat.count>1?' · mediana':''}`),element('p','small',`${stat.count} ${stat.count>1?'estações':'estação'} · maior: ${number(stat.max)} ${stat.unit}`));}
      else box.append(element('p','small','Sem medição local comparável e atual.'));
      if(name==='temperature'){
        const context=unconfirmedLocal(data,'temperature_c',now);
        if(context.length){
          box.append(element('p','small','IFC Araquari: leitura local com qualidade instrumental não confirmada; fora das estatísticas.'));
          if(detailed)for(const r of context.slice(0,1))box.append(element('p','small',number(r.value)+' '+r.unit+' · '+date(r.end_at)+' · somente contexto.'));
        }
      }
      const forecastFields={rain:['precipitation_mm'],wind:['wind_kmh','gust_kmh'],temperature:['temperature_c']}[name];
      const products=[...new Set(forecastFields.map(f=>data.selected_forecast?.sources_by_variable?.[f]).filter(r=>live(r,now)).map(r=>r.name+(r.retained_previous?' · consulta anterior válida':r.fallback?' · substituição ativa':'')))];
      if(detailed||!products.length)box.append(element('p','small',products.length?'Previsão horária: '+products.join('; '):'Sem previsão horária completa para esta variável.'));
      if(detailed&&stat){box.append(element('p','small',`Média: ${number(stat.mean)} ${stat.unit} · intervalo: ${number(stat.min)}–${number(stat.max)} ${stat.unit}. Pesos iguais por estação.`));for(const r of stat.members)box.append(element('p','small',`${r.name}: ${number(r.value)} ${r.unit} · ${date(r.end_at)}${r.method.includes('approximation')?' · intervalo aproximado em 5 min':''}`));}
      if(detailed)for(const other of fields.filter(f=>f!==field)){
        const extra=currentStats(data,other,now);if(!extra)continue;
        box.append(element('p','small',`${fieldNames[other]||other}: ${number(extra.median)} ${extra.unit} · ${extra.count} ${extra.count>1?'estações':'estação'} · média ${number(extra.mean)} ${extra.unit} · maior ${number(extra.max)} ${extra.unit}.`));
        for(const r of extra.members)box.append(element('p','small',`${r.name}: ${number(r.value)} ${r.unit} · ${date(r.end_at)}${r.method.includes('approximation')?' · intervalo aproximado em 5 min':''}`));
      }
      grid.append(box);
    }
    content.append(grid);
    const parts=Object.fromEntries(new Intl.DateTimeFormat('en',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date(now)).map(p=>[p.type,p.value]));
    const today=`${parts.year}-${parts.month}-${parts.day}`;
    const days=(data.forecast_context?.days||[]).filter(r=>live(r,now)&&r.day>=today);
    const inmet=days.find(r=>r.source==='INMET');
    if(inmet){
      const periods={manha:'manhã',tarde:'tarde',noite:'noite',dia:'dia'};
      const grouped=new Map();for(const p of inmet.periods||[]){const text=`${p.summary}${p.wind_intensity_text?'; vento '+p.wind_intensity_text:''}`;if(!grouped.has(text))grouped.set(text,[]);grouped.get(text).push(periods[p.period]||p.period);}
      const descriptions=[...grouped].map(([text,labels])=>labels.join(', ')+': '+text).join(' · ');
      content.append(element('p','synthesis-daily',`INMET · ${inmet.day.split('-').reverse().join('/')} · mín. ${number(inmet.minimum_c)} °C / máx. ${number(inmet.maximum_c)} °C${inmet.cached?' · consulta anterior':''}. `+descriptions));
    }
    const cp=days.find(r=>r.source==='CPTEC/INPE');
    if(cp)content.append(element('p','small',`CPTEC/INPE · ${cp.day.split('-').reverse().join('/')} · ${cp.locality||'localidade de referência'}: ${number(cp.minimum_c)}–${number(cp.maximum_c)} °C. Previsão diária; não é série horária.`));
    if(detailed&&evidenceGroups.childElementCount)content.append(evidenceGroups);
    const details=disclosure('sources','Fontes, cobertura e critérios');
    details.append(element('p','small','Rainha, Porto Grande, Centro e IFC Araquari têm igual importância. Cada variável participa quando há leitura compatível e válida. Chuva diária e acumulado móvel de 24 h permanecem separados.'));
    details.append(element('p','small','Epagri/Ciram e INMET têm igual relevância meteorológica. A norma institucional cita Epagri/Ciram; avisos INMET não são convertidos em níveis institucionais.'));
    details.append(element('p','small','As previsões contribuem pelos períodos e variáveis disponíveis, sem média de textos ou votação. ECMWF, GFS e seleção automática compartilham o provedor Open-Meteo.'));
    for(const r of data.rejected||[])details.append(element('p','small',`${data.station_registry.find(s=>s.id===r.station)?.name||r.station} · ${r.variable}: ${r.reason==='simultaneous_temperature_humidity_zero'?'temperatura e umidade simultaneamente zeradas; possível falha do sensor':r.reason==='instrument_quality_rejected'?'leitura rejeitada pelas flags instrumentais':'leitura ausente, inválida ou vencida'}.`));
    if(detailed){
      for(const r of data.regional_observations||[])if(live(r,now))details.append(element('p','small',`Contexto regional: ${r.name} · ${r.distance_km} km · ${number(r.value)} ${r.unit} · ${date(r.end_at)}. Não participa da média das quatro estações locais.`));
      for(const r of data.unit_inference||[])details.append(element('p','small',`Sensor ${r.sensor_id}: ${r.suggested_unit?'unidade provável '+r.suggested_unit:'unidade ainda ambígua'} · ${r.sample_count} leituras, ${r.nonzero_count} não nulas. Inferência não habilitada para limiares.`));

    }
    content.append(details);
    if(detailed&&data.alert_history?.episodes?.length){
      const history=disclosure('history','Histórico de níveis');history.append(element('p','small','Registros por coleta; os intervalos não representam duração contínua de um evento.'));
      for(const row of data.alert_history.episodes.slice(0,12))history.append(element('p','small',`${row.label||riskNames[row.state]||'Sem classificação'} · ${date(row.first_seen_at)} a ${date(row.last_seen_at)} · ${row.samples} coletas.`));
      content.append(history);
    }
    if(focusedSynthesis){
      const panel=Array.from(content.querySelectorAll('details[data-synthesis-panel]')).find(d=>d.dataset.synthesisPanel===focusedSynthesis);
      const restored=panel?.querySelector('summary');
      if(restored&&(!overview||overview.open))restored.focus({preventScroll:true});
      else overview?.querySelector('summary')?.focus({preventScroll:true});
    }
  }
  const fullDashboardKind='araquari_weather_dashboard_not_official_decision';
  const summaryKind='araquari_dashboard_summary_not_official_decision';
  const omittedSeries=['forecast_series','synthesis.campus_history','synthesis.observation_history'];
  const owns=(value,key)=>Object.prototype.hasOwnProperty.call(value,key);
  function detailPublicationMatches(feed,latest,compact=false){
    if(!feed||feed.schema_version!==1||feed.fixture_mode||feed.location_id!=='araquari'||feed.decision_automated!==false
      ||feed.generated_at!==latest.generated_at||feed.publication_at!==latest.generated_at||!valid(feed.synthesis)
      ||(feed.synthesis.generated_at!==undefined&&feed.synthesis.generated_at!==feed.generated_at)
      ||(feed.synthesis.risk_classification?.generated_at!==undefined&&feed.synthesis.risk_classification.generated_at!==feed.generated_at))return false;
    if(!compact)return feed.kind===fullDashboardKind;
    const d=feed.distribution;
    return latest.dashboard_summary_published===true&&latest.publication_at===latest.generated_at&&feed.fixture_mode===false
      &&feed.kind===summaryKind&&feed.source_kind===fullDashboardKind&&d?.version===1&&d.series_included===false
      &&d.series_source==='dashboard.json'&&Array.isArray(d.omitted_paths)&&d.omitted_paths.length===omittedSeries.length
      &&omittedSeries.every((path,index)=>path===d.omitted_paths[index])
      &&!owns(feed,'forecast_series')&&!owns(feed.synthesis,'observation_history')&&!owns(feed.synthesis,'campus_history');
  }
  async function fetchDetailJson(path){
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000);
    try{const r=await fetch(path,{cache:'no-store',signal:controller.signal});if(!r.ok)throw Error('HTTP '+r.status);return await r.json();}
    finally{clearTimeout(timer);}
  }
  function readDetailJson(path){
    const read=()=>fetchDetailJson(path);
    return path==='./data/latest.json'&&typeof PublicationRefresh!=='undefined'&&typeof PublicationRefresh.shareLatest==='function'?PublicationRefresh.shareLatest(read):read();
  }
  async function loadDetailPublication(read=readDetailJson,now=Date.now(),{previous=null,previousVersion=null,force=false}={}){
    const latest=await read('./data/latest.json');
    if(!latest||latest.schema_version!==1||latest.fixture_mode||!Number.isFinite(Date.parse(latest.generated_at))
      ||Date.parse(latest.generated_at)>now+600000
      ||(latest.publication_at!==undefined&&latest.publication_at!==latest.generated_at))throw Error('manifest');
    if(Number.isFinite(Date.parse(previousVersion))&&Date.parse(latest.generated_at)<Date.parse(previousVersion))throw Error('Older publication received');
    // Reuse only a verified compact product of the exact same generation.
    // Legacy/full fallbacks stay retryable; do not retain their heavy series.
    if(!force&&detailPublicationMatches(previous,latest,true))return previous;
    // The detail synthesis never reads the three omitted series. Do not
    // hydrate or join generations here; a full fallback must match the same manifest.
    if(latest.dashboard_summary_published===true&&latest.publication_at===latest.generated_at){
      try{const summary=await read('./data/dashboard_summary.json');if(detailPublicationMatches(summary,latest,true))return summary;}
      catch{/* A legacy full product of the same generation remains usable. */}
    }
    const full=await read('./data/dashboard.json');
    if(!detailPublicationMatches(full,latest))throw Error('publication');
    return full;
  }
  window.WeatherSynthesis={valid,currentStats,presentation,riskLevel,riskDetailModel,coverageSummary,unconfirmedLocal,riskPublicationCurrent,riskPublicationDeadline,hasPublicationPolicy,sourceLimitations,render,loadDetailPublication,detailPublicationMatches};
  const target=document.getElementById('weather-synthesis-detail');
  if(target){let data=null,version=null,compact=null,loading=false,failed=false;
    async function load(force=false){if(loading)return;loading=true;try{
      const feed=await loadDetailPublication(readDetailJson,Date.now(),{previous:compact,previousVersion:version,force:force||failed});
      version=feed.generated_at;compact=feed.kind===summaryKind?feed:null;failed=false;
      data={...feed.synthesis,alert_history:feed.alert_history};
      // Re-render even with the same product: independent observation and risk clocks expire.
      render(target,data,true);
    }catch{failed=true;if(!data)target.replaceChildren(element('p','','Não foi possível consultar a síntese local. Nova tentativa automática.'));else render(target,data,true);}finally{loading=false;}}
    load();setInterval(()=>{if(!document.hidden)load();},60000);
    window.addEventListener('online',()=>load(true));document.addEventListener('visibilitychange',()=>{if(!document.hidden)load();});
    document.getElementById('reload')?.addEventListener('click',()=>load(true));
  }
})();
