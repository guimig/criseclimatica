const assert=require('node:assert/strict');
global.window={};global.document={getElementById:()=>null};require('../web/weather-synthesis.js');
const {riskLevel,currentStats,presentation}=window.WeatherSynthesis;
const now=Date.now(),stamp=new Date(now).toISOString(),until=new Date(now+3600000).toISOString();
const product={schema_version:1,method_version:'araquari-risk-v4',kind:'consultative_risk_level_not_official_decision',official_level:null,generated_at:stamp,candidates:[]};
assert.equal(riskLevel(product,now).active,null);
for(const [level,name] of Object.entries({verde:'Normalidade',azul:'Preparação',amarelo:'Atenção',laranja:'Alerta',vermelho:'Alerta máximo'})){
 const p={...product,candidates:[{level,reason:'Evidência identificada.',valid_until:until,evidence:[{source:'Fonte'}]}]};
 assert.equal(riskLevel(p,now).title,name);assert.equal(riskLevel(p,now).active,level);assert.equal(riskLevel(p,now+7200000).active,null);
}
const yellow={level:'amarelo',reason:'Rajada elevada.',valid_until:until,evidence:[{}]};
assert.equal(riskLevel({...product,candidates:[{...yellow,level:'verde'},yellow]},now).active,'amarelo');
assert.equal(riskLevel({...product,candidates:[{...yellow,level:'roxo'}]},now).active,null);
assert.equal(riskLevel({...product,official_level:'verde',candidates:[yellow]},now).active,null);
assert.equal(riskLevel({...product,candidates:[{...yellow,evidence:[]}]},now).active,null);
assert.equal(riskLevel({...product,generated_at:new Date(now+7200000).toISOString(),candidates:[yellow]},now).active,null);
assert.equal(presentation({},now),null);assert.equal(presentation({risk_classification:{...product,candidates:[yellow]}},now).title,'Atenção');
const data={statistics:{rain_24h_mm:{members:[0,0,0,80].map(value=>({value,unit:'mm',valid_until:until}))}}};
assert.equal(currentStats(data,'rain_24h_mm',now).mean,20);assert.equal(currentStats(data,'rain_24h_mm',now).max,80);
console.log('Six-level classification: real categories, expiry, no false normality, official separation and preserved station extremes passed.');

assert.equal(riskLevel({...product,method_version:'araquari-risk-v2',candidates:[yellow]},now).active,'amarelo');
assert.equal(riskLevel({...product,method_version:'araquari-risk-v5',candidates:[yellow]},now).active,'amarelo');

const {riskDetailModel}=window.WeatherSynthesis;
const expired={...yellow,reason:'Referência anterior',valid_until:new Date(now-1000).toISOString()};
const reqs=[{label:'Chuva prevista',available:true,valid_until:until},{label:'Vento',available:true,valid_until:expired.valid_until},{label:'Chuva observada',available:false}];
const model=riskDetailModel({...product,candidates:[yellow,{...yellow},expired],requirements:reqs},now);
assert.equal(model.risk.title,'Atenção');assert.equal(model.activeCount,2);
assert.equal(model.active.length,1);assert.equal(model.active[0].entries.length,2);
assert.equal(model.expiredCount,1);assert.equal(model.covered,1);assert.equal(model.requirements.length,3);
assert.equal(model.validUntil,until);
assert.equal(riskDetailModel({...product,candidates:[expired],requirements:reqs},now).risk.active,null);
assert.equal(riskDetailModel({...product,candidates:[],requirements:[]},now).activeCount,0);

const {coverageSummary}=window.WeatherSynthesis;
const coverageProduct={...product,method_version:'araquari-risk-v5',information_sufficiency:{kind:'coverage_of_normality_requirements_not_risk_or_probability'},requirements:[{id:'a',available:true,valid_until:until},{id:'b',available:false}]};
assert.equal(coverageSummary(coverageProduct,now).status,'limited');
assert.equal(coverageSummary(coverageProduct,now).covered,1);
assert.equal(coverageSummary({...coverageProduct,requirements:[{id:'a',available:true,valid_until:until}]},now).status,'complete');
assert.equal(coverageSummary(coverageProduct,now+7200000).covered,0);
assert.equal(coverageSummary(coverageProduct,now,false).status,'stale');
assert.equal(coverageSummary(product,now),null);
require('../web/operational-data.js');
const {matches,healthRows,verificationRows}=window.OperationalData;
const manifest={schema_version:1,generated_at:stamp,publication_at:stamp};
const diagnostic={...manifest,kind:'araquari_system_health_not_meteorological_risk',sources:['open_meteo','ecmwf','gfs','inmet_notices','inmet_forecast','inmet_rain','inmet_archive','inmet_catalog','cemaden_rain','cemaden_sensors','campus_ifc','metar','cptec','epagri_geo','epagri_notices','epagri_bulletins','defesa_sc','nasa_power'].map(id=>({id,status:'available'}))};
assert.equal(matches(diagnostic,manifest,diagnostic.kind,now),true);
assert.equal(matches({...diagnostic,publication_at:until},manifest,diagnostic.kind,now),false);
assert.equal(matches({...diagnostic,fixture_mode:true},manifest,diagnostic.kind,now),false);
assert.equal(healthRows(diagnostic).length,18);
assert.equal(healthRows({...diagnostic,sources:diagnostic.sources.slice(0,17)}),null);
const evaluation={location_id:'araquari',captures:[{}],metrics:[{model:'best_match',station:'420130701A',variable:'precipitation_mm',horizon_hours:24,sampled:1,matched:0,missing_observation:1,pending:0,mae:null,bias:null,rmse:null}]};
assert.equal(verificationRows(evaluation)[0].mae,'—');
assert.equal(verificationRows({...evaluation,metrics:[{...evaluation.metrics[0],mae:0}]}),null);
console.log('Operational disclosure contracts and time-sensitive coverage passed.');

const temperature={source:'ifc',station:'ifc-araquari',variable:'temperature_c',value:25,unit:'°C',end_at:stamp,valid_until:until};
const thermoData={observations:[temperature],statistics:{temperature_c:{members:[temperature]}}};
const {unconfirmedLocal}=window.WeatherSynthesis;
assert.equal(currentStats(thermoData,'temperature_c',now),null); // missing flag in a legacy product is not confirmation
assert.equal(unconfirmedLocal(thermoData,'temperature_c',now).length,1);
for(const instrument_quality of ['unknown','rejected','confirmed']){
 const point={...temperature,instrument_quality};
 const sample={observations:[point],statistics:{temperature_c:{members:[point]}}};
 assert.equal(currentStats(sample,'temperature_c',now)?.mean??null,instrument_quality==='confirmed'?25:null);
 assert.equal(unconfirmedLocal(sample,'temperature_c',now).length,instrument_quality==='unknown'?1:0);
}
const gauge={...temperature,source:'cemaden',station:'420130701A',value:24};
assert.equal(currentStats({statistics:{temperature_c:{members:[gauge,temperature]}}},'temperature_c',now).mean,24);
assert.equal(currentStats({statistics:{temperature_c:{members:[{...temperature,source:'unexpected'}]}}},'temperature_c',now),null);
assert.equal(unconfirmedLocal(thermoData,'temperature_c',now+7200000).length,0);
assert.equal(unconfirmedLocal({...thermoData,observations:[{...temperature,end_at:until}]},'temperature_c',now).length,0);
assert.equal(currentStats({statistics:{gust_kmh:{members:[{...temperature,variable:'gust_kmh',value:30}]}}},'gust_kmh',now).mean,30);
console.log('IFC thermohygrometric quality remains distinct in legacy and current products; no effect on wind or Cemaden.');


const policy={version:1,maximum_age_minutes:120,future_tolerance_minutes:5,expired_snapshot:'no_automatic_reclassification',retained_notices:'separate_unconfirmed_official_context'};
const orange={...yellow,level:'laranja',basis:'compatible_observation_and_forecast',reason:'Medição e previsão.',valid_until:new Date(now+60000).toISOString()};
const lower={...yellow,basis:'numeric_attention',valid_until:new Date(now+3600000).toISOString()};
const snapshot={...product,method_version:'araquari-risk-v5',publication_policy:policy,level:orange.level,basis:orange.basis,reason:orange.reason,valid_until:orange.valid_until,candidates:[orange,lower]};
assert.equal(riskLevel(snapshot,now).active,'laranja');
assert.equal(riskLevel(snapshot,now+60000).active,null);
assert.equal(riskLevel(snapshot,now+60000).title,'Atualização necessária');
assert.equal(riskLevel({...snapshot,generated_at:new Date(now-7200001).toISOString()},now).active,null);
assert.equal(riskLevel({...snapshot,generated_at:new Date(now+300001).toISOString()},now).active,null);
assert.equal(riskLevel({...snapshot,publication_policy:{...policy,maximum_age_minutes:180}},now).active,null);
assert.equal(window.WeatherSynthesis.sourceLimitations({source_limitations:[{id:'campus_ifc',status:'partial'},{id:'defesa_sc',status:'unavailable'},{id:'unknown',status:'available'}]}).join('; '),'IFC parcial; Defesa Civil SC indisponível');
console.log('Published risk expiry is not a new lower classification; source limitations are independent.');

assert.equal(riskLevel({...snapshot,publication_policy:null},now).active,null);
assert.equal(riskLevel({...snapshot,level:null,valid_until:until},now).title,'Atualização necessária');
assert.equal(coverageSummary({...coverageProduct,publication_policy:policy},now,false).status,'limited');
assert.equal(coverageSummary({...coverageProduct,publication_policy:policy},now+7200001,true).status,'stale');
const sameReason={...orange,valid_until:until};
assert.equal(riskDetailModel({...snapshot,candidates:[sameReason,orange]},now).validUntil,orange.valid_until);
// Home and details use the same snapshot even if the contextual forecast has expired.
global.WeatherSynthesis=window.WeatherSynthesis;
// Load the CommonJS functions without booting the browser dashboard in a stub DOM.
delete global.document;
const {riskPresentation}=require('../web/dashboard.js');
const context={generated_at:stamp,valid_until:new Date(now-1).toISOString(),risk_classification:snapshot};
assert.equal(riskPresentation(context,now).active,'laranja');
assert.equal(riskPresentation(context,now+60000).active,null);
assert.equal(riskPresentation({...context,generated_at:new Date(now-1000).toISOString()},now).active,null);
delete global.WeatherSynthesis;
assert.equal(riskPresentation(context,now).active,null);
console.log('Home and details share classification validity; failed/mixed modules cannot fall back to a different level.');

const {cadenceSummary}=window.OperationalData;
const slot=1800000,base=Math.floor(now/slot);
const cadence={kind:'nominal_generation_slots_not_continuous_availability',version:1,slot_minutes:30,retention_slots:1440,
 continuity_status:'continued',first_slot_at:new Date((base-4)*slot).toISOString(),open_slot_at:new Date(base*slot).toISOString(),
 observed_slot_ids:[base-4,base-2,base],closed_slots_expected:4,closed_slots_observed:2,closed_slots_without_generation:2};
const sampleCadence={generated_at:stamp,publication_cadence:cadence};
assert.equal(cadenceSummary(sampleCadence).status,'measured');
assert.match(cadenceSummary(sampleCadence).label,/2\/4 janelas fechadas/);
assert.match(cadenceSummary(sampleCadence).note,/não de disponibilidade contínua/);
assert.equal(cadenceSummary({generated_at:stamp}),null);
for(const bad of [
 {...cadence,closed_slots_observed:4},
 {...cadence,observed_slot_ids:[base-4,base-4,base]},
 {...cadence,observed_slot_ids:[base-4,base+1]},
 {...cadence,first_slot_at:new Date((base-1440)*slot).toISOString()},
 {...cadence,open_slot_at:new Date((base+1)*slot).toISOString()}
])assert.equal(cadenceSummary({...sampleCadence,publication_cadence:bad}),null);
const initial={...cadence,first_slot_at:cadence.open_slot_at,observed_slot_ids:[base],
 closed_slots_expected:0,closed_slots_observed:0,closed_slots_without_generation:0,continuity_status:'restarted_after_unavailable'};
assert.equal(cadenceSummary({...sampleCadence,publication_cadence:initial}).status,'initializing');
assert.match(cadenceSummary({...sampleCadence,publication_cadence:initial}).label,/não há janelas fechadas/);
console.log('Nominal cadence shows closed slots only, rejects corrupt counts, and does not equate gaps with continuous downtime.');


(async()=>{
  const load=window.WeatherSynthesis.loadDetailPublication;
  const manifest={schema_version:1,generated_at:stamp,publication_at:stamp,dashboard_summary_published:true};
  const synthesis={schema_version:1,kind:'araquari_multisource_weather_not_institutional_level',location_id:'araquari',
    generated_at:stamp,observations:[],signals:[],notices:[],station_registry:[],formal_level:null,risk_classification:{generated_at:stamp}};
  const full={schema_version:1,kind:'araquari_weather_dashboard_not_official_decision',location_id:'araquari',
    generated_at:stamp,publication_at:stamp,decision_automated:false,forecast_series:[],synthesis:{...synthesis,observation_history:[],campus_history:{}}};
  const summary={schema_version:1,kind:'araquari_dashboard_summary_not_official_decision',source_kind:full.kind,
    location_id:'araquari',generated_at:stamp,publication_at:stamp,fixture_mode:false,decision_automated:false,synthesis,
    distribution:{version:1,series_included:false,series_source:'dashboard.json',omitted_paths:['forecast_series','synthesis.campus_history','synthesis.observation_history']}};
  const paths=['latest.json','dashboard_summary.json','dashboard.json'];
  async function scenario(latest,compact,legacy,expected,requests){
    const seen=[],payloads=[latest,compact,legacy];
    const read=async path=>{const key=path.split('/').at(-1);seen.push(key);const value=payloads[paths.indexOf(key)];if(value instanceof Error)throw value;return value;};
    if(expected===null)await assert.rejects(()=>load(read,now));else assert.equal(await load(read,now),expected);
    assert.deepEqual(seen,requests);
  }
  await scenario(manifest,summary,full,summary,paths.slice(0,2));
  await scenario({...manifest,dashboard_summary_published:false},summary,full,full,[paths[0],paths[2]]);
  const legacyManifest={schema_version:1,generated_at:stamp};
  await scenario(legacyManifest,summary,full,full,[paths[0],paths[2]]);
  const older=new Date(now-60000).toISOString();
  for(const invalid of [null,new Error('offline'),{...summary,generated_at:older},{...summary,publication_at:older},
    {...summary,fixture_mode:true},{...summary,fixture_mode:undefined},{...summary,kind:full.kind},{...summary,source_kind:'wrong'},
    {...summary,forecast_series:[]},{...summary,synthesis:{...synthesis,campus_history:{}}},
    {...summary,distribution:{...summary.distribution,omitted_paths:[]}},{...summary,synthesis:{...synthesis,risk_classification:{generated_at:older}}}]){
    await scenario(manifest,invalid,full,full,paths);
  }
  await scenario(manifest,{...summary,publication_at:older},{...full,publication_at:older},null,paths);
  await scenario({...manifest,fixture_mode:true},summary,full,null,[paths[0]]);
  await scenario({...manifest,publication_at:older},summary,full,null,[paths[0]]);
  await scenario({...manifest,generated_at:new Date(now+660000).toISOString(),publication_at:undefined},summary,full,null,[paths[0]]);
  async function cachedScenario(latest,compact,legacy,options,expected,requests){
    const seen=[];
    const read=async path=>{const key=path.split('/').at(-1);seen.push(key);const value=[latest,compact,legacy][paths.indexOf(key)];if(value instanceof Error)throw value;return value;};
    if(expected===null)await assert.rejects(()=>load(read,now,options));else assert.equal(await load(read,now,options),expected);
    assert.deepEqual(seen,requests);
  }
  const cached={previous:summary,previousVersion:stamp};
  await cachedScenario(manifest,summary,full,cached,summary,[paths[0]]);
  await cachedScenario(manifest,summary,full,{...cached,force:true},summary,paths.slice(0,2));
  await cachedScenario(manifest,{...summary,publication_at:older},full,{...cached,force:true},full,paths);
  await cachedScenario(manifest,summary,full,{previous:full,previousVersion:stamp},summary,paths.slice(0,2));
  await cachedScenario({...manifest,dashboard_summary_published:false},summary,full,cached,full,[paths[0],paths[2]]);
  await cachedScenario({...manifest,generated_at:older,publication_at:older},summary,full,cached,null,[paths[0]]);
  await cachedScenario({...manifest,publication_at:older},summary,full,cached,null,[paths[0]]);
  await cachedScenario(manifest,summary,full,{previous:{...summary,distribution:{...summary.distribution,version:99}},previousVersion:stamp},summary,paths.slice(0,2));
  const newer=new Date(now+60000).toISOString();
  const newManifest={...manifest,generated_at:newer,publication_at:newer};
  const newSummary={...summary,generated_at:newer,publication_at:newer,synthesis:{...synthesis,generated_at:newer,risk_classification:{generated_at:newer}}};
  await cachedScenario(newManifest,newSummary,full,cached,newSummary,paths.slice(0,2));
  await cachedScenario(newManifest,summary,full,cached,null,paths);
  await cachedScenario(manifest,new Error('offline'),new Error('offline'),{...cached,force:true},null,paths);
  await cachedScenario(newManifest,newSummary,full,{...cached,force:true},newSummary,paths.slice(0,2));
  console.log('Compact detail reader: manifest, exact omitted series, fixture rejection, same-generation fallback, generation cache, forced refresh and rollback passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});


// Operational products: generation-scoped reuse and fail-closed transport.
(async()=>{
  const {createOperationalReader}=window.OperationalData;
  const flag='system_health_published',kind=diagnostic.kind;
  let clock=now,latest={...manifest,[flag]:true},payload=diagnostic,reads=0;
  const reader=createOperationalReader({flag,kind,type:'health',now:()=>clock,
    readLatest:async()=>{if(latest instanceof Error)throw latest;return latest;},
    readProduct:async()=>{reads++;if(payload instanceof Error)throw payload;return payload;}});
  let r=await reader.load();assert.equal(r.status,'ready');assert.equal(r.data,diagnostic);assert.equal(reads,1);
  r=await reader.load();assert.equal(r.data,diagnostic);assert.equal(reads,1);
  r=await reader.load(true);assert.equal(r.status,'ready');assert.equal(reads,2);
  latest=new Error('offline');r=await reader.load();assert.equal(r.status,'preserved');assert.equal(r.data,diagnostic);assert.equal(reads,2);
  latest={...manifest,[flag]:true};r=await reader.load();assert.equal(r.status,'ready');assert.equal(reads,3);
  const stamp2=new Date(now+60000).toISOString();
  latest={...manifest,[flag]:true,generated_at:stamp2,publication_at:stamp2};
  r=await reader.load();assert.equal(r.status,'preserved');assert.equal(r.version,stamp2);assert.equal(r.data,diagnostic);assert.equal(reads,4);
  latest={...manifest,[flag]:true};r=await reader.load();assert.equal(r.status,'preserved');assert.equal(r.version,stamp2);assert.equal(reads,4);
  latest={...manifest,[flag]:true,generated_at:stamp2,publication_at:stamp2};
  payload={...diagnostic,generated_at:stamp2,publication_at:stamp2,sources:[]};
  r=await reader.load();assert.equal(r.status,'preserved');assert.equal(r.data,diagnostic);assert.equal(reads,5);
  payload={...diagnostic,generated_at:stamp2,publication_at:stamp2};
  r=await reader.load();assert.equal(r.status,'ready');assert.equal(r.data,payload);assert.equal(reads,6);
  clock+=4*3600000;r=await reader.load();assert.equal(r.data,payload);assert.equal(reads,6);
  latest={...latest,[flag]:false};r=await reader.load();assert.equal(r.status,'absent');assert.equal(r.data,null);assert.equal(reads,6);
  latest={...manifest,[flag]:true};r=await reader.load();assert.equal(r.status,'unavailable');assert.equal(r.data,null);assert.equal(r.version,stamp2);assert.equal(reads,6);
  latest={...manifest,[flag]:true,generated_at:stamp2,publication_at:stamp2};
  r=await reader.load();assert.equal(r.status,'ready');assert.equal(r.data,payload);assert.equal(reads,7);
  const vf='forecast_verification_published',vk='araquari_sampled_forecast_observation_verification';
  let vp={...manifest,...evaluation,kind:vk},vr=0;
  const vreader=createOperationalReader({flag:vf,kind:vk,type:'verification',now:()=>now,
    readLatest:async()=>({...manifest,[vf]:true}),readProduct:async()=>{vr++;return vp;}});
  assert.equal((await vreader.load()).status,'ready');assert.equal(vr,1);
  vp={...vp,metrics:[{...vp.metrics[0],mae:0}]};
  assert.equal((await vreader.load(true)).status,'preserved');assert.equal(vr,2);
  assert.equal((await vreader.load()).status,'preserved');assert.equal(vr,3);
  console.log('Operational generation cache: validated reuse, force, failures, recovery, malformed products, stale edge, explicit absence, verification metrics passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
