'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {execFileSync}=require('node:child_process');
const {getChartSeries}=require('../web/dashboard.js');
const root=path.join(__dirname,'..');
const dataDir=process.argv[2];
if(!dataDir)throw Error('Usage: node tests/dashboard_series.cjs dist/data');
const read=name=>JSON.parse(fs.readFileSync(path.join(dataDir,name),'utf8'));
const hydrate=(summary,series)=>({...summary,forecast_series:series.forecast_series,
  synthesis:{...summary.synthesis,...series.synthesis}});
let comparisons=0,points=0;
function compare(full,summary,series,history){
  const compact=hydrate(summary,series),now=Date.parse(full.generated_at);
  for(const hours of [24,72,168,240])for(const variable of ['precipitation_mm','gust_kmh','temperature_c'])
    for(const rain of ['rain_1h_mm','rain_24h_mm'])for(const mode of ['observed','forecast','context'])
      for(const campus of [true,false]){
        const args=[history,mode,variable,hours,now,rain,campus];
        const expected=getChartSeries(full,...args),actual=getChartSeries(compact,...args);
        assert.deepEqual(actual,expected,JSON.stringify({hours,variable,rain,mode,campus}));
        comparisons++;points+=expected.reduce((n,s)=>n+s.points.length,0);
      }
}
const full=read('dashboard.json'),summary=read('dashboard_summary.json'),series=read('dashboard_series.json'),history=read('observation_history.json');
assert.equal(series.generated_at,full.generated_at);
compare(full,summary,series,history);
// Exercise a nonempty cohort with exact time windows, gaps, zero, quality
// flags, old IFC fallback, non-IFC duplication and reconstruction boundaries.
const stamp='2026-12-03T14:00:00Z',anchor=Date.parse(stamp);
const clock=h=>new Date(anchor+h*3600000).toISOString();
const row=(h,value,quality='unknown')=>({time:clock(h),value,interval_minutes:30,count:2,minimum:value,maximum:value,instrument_quality:quality});
const evidence=(variable,h,value,extra={})=>({source:'ifc',station:'ifc-araquari',variable,end_at:clock(h),value,method:'historical',...extra});
const dense={schema_version:1,kind:'araquari_weather_dashboard_not_official_decision',location_id:'araquari',
  generated_at:stamp,publication_at:stamp,decision_automated:false,forecast:{start_at:stamp},
  forecast_series:Array.from({length:241},(_,h)=>({time:clock(h),precipitation_mm:h===3?null:h%4,wind_kmh:0,gust_kmh:20,temperature_c:24})),
  station_catalog:[{source:'cemaden-rain',station:'A',name:'Rainha',municipality:'Araquari'}],
  synthesis:{campus_history:{version:1,series:{temperature:[row(-24,0),row(-1,22,'confirmed')],humidity:[row(-1,80)],
    wind_avg:[row(-24,0),row(-2,12)],wind_gust:[row(-24,25),row(-2,35)],rain_1h:[row(-25,0),row(-12,2)]}},
    observation_history:[evidence('temperature_c',-100,20,{instrument_quality:'confirmed'}),evidence('temperature_c',-3,19),
      evidence('rain_1h_mm',-90,0),evidence('rain_24h_mm',-90,7),evidence('wind_kmh',-48,0),
      evidence('gust_kmh',-48,29),evidence('rain_24h_mm',-1,null),
      {...evidence('rain_1h_mm',-1,0),source:'cemaden',station:'A'}],
    campus_context:{rain_reconstruction:{authoritative_from:clock(-12),graph_series:{
      rain_1h:[{time:clock(-2),value:0,quality:'validated',interval_minutes:5,count:1,validated_minutes:60,covered_minutes:60,expected_minutes:60}],
      rain_24h:[{time:clock(-1),value:5,quality:'estimated',interval_minutes:5,count:1,estimated_minutes:60,validated_minutes:1380,covered_minutes:1440,expected_minutes:1440}]}}}}};
const denseHistory={records:[{source:'cemaden-rain',station:'A',observed_at:clock(-1),rain_1h_mm:0,rain_24h_mm:4},
  {source:'cemaden-rain',station:'A',observed_at:clock(-96),rain_1h_mm:2,rain_24h_mm:8}]};
function project(input){
  return JSON.parse(execFileSync('python',['-c',
    "import json,sys; sys.path.insert(0,'src'); from observatorio.dashboard_distribution import project as summary; from observatorio.dashboard_series import project as series; d=json.load(sys.stdin); print(json.dumps([summary(d),series(d)],ensure_ascii=False))"],
    {cwd:root,input:JSON.stringify(input),encoding:'utf8',maxBuffer:8_000_000}));
}
for(const sample of [dense,{...dense,forecast_series:[],synthesis:{...dense.synthesis,campus_history:{version:1,series:{}},observation_history:[]}}]){
  const [s,p]=project(sample);
  compare(sample,s,p,denseHistory);
}
console.log('Chart distribution equivalence: '+comparisons+' comparisons, '+points+' points; actual fixture, nonempty cohort and missing histories.');
