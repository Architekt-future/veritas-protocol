'use strict';
const $=id=>document.getElementById(id);
let lang=new URLSearchParams(location.search).get('lang')==='en'?'en':'uk';
const tr=(uk,en)=>lang==='en'?en:uk;
let bundle=null,view=null,report=null,reportWire=null,resolutions=[],dirtyBundle=false,dirtyReport=false,busy=false,transfer=null,diagnostic=null,diagnosticText=null,sensorReport=null,sensorCandidate=null;
let newOpen=false,tab='forecast',pendingSensorLoad=false,jointDraft=null,jointWire=null;
const fmt=n=>typeof n==='number'&&Number.isFinite(n)?n.toFixed(5):'—';
const pct=n=>typeof n==='number'&&Number.isFinite(n)?(n*100).toFixed(1)+'%':'—';
const utcValue=()=>new Date().toISOString().slice(0,19);
function utcInput(s){if(!s)throw Error(tr('Вкажіть час UTC.','Enter UTC date/time.'));const d=new Date(s+'Z');if(!Number.isFinite(d.getTime()))throw Error('Invalid UTC date');return d.toISOString()}
function uid(prefix){return prefix+'-'+crypto.randomUUID()}
function text(id,v){$(id).textContent=v??'—'}
function el(tag,content,cls){const node=document.createElement(tag);if(content!==undefined)node.textContent=String(content);if(cls)node.className=cls;return node}
function replace(id,...nodes){$(id).replaceChildren(...nodes)}
function cleanError(){text('error','');$('error').hidden=true}
function err(e){text('error',e?.message||String(e));$('error').hidden=false;text('status','')}
function status(uk,en){text('status',tr(uk,en))}
const normDate=s=>String(s||'').replace('T',' ').replace('Z',' UTC');
function labels(){document.documentElement.lang=lang;document.querySelectorAll('[data-uk][data-en]').forEach(n=>n.textContent=n.dataset[lang]);$('uk').setAttribute('aria-pressed',String(lang==='uk'));$('en').setAttribute('aria-pressed',String(lang==='en'))}
function renderTab(which){tab=which;document.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===which)));['forecast','sensors','archive'].forEach(id=>$(id).hidden=id!==which);if(which==='sensors')loadSensorReport()}
async function api(action,data){const options=data===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',body:JSON.stringify(data)};const r=await fetch('/foresight/api/'+action,options);let p;try{p=await r.json()}catch{throw Error('HTTP '+r.status)}if(!r.ok||p.error)throw Error(p.error||'HTTP '+r.status);return p}
async function run(fn){if(busy)return;busy=true;cleanError();document.body.setAttribute('aria-busy','true');status('Обчислюю…','Calculating…');try{await fn();status('Готово.','Done.')}catch(e){err(e)}finally{busy=false;document.body.removeAttribute('aria-busy');if(pendingSensorLoad){pendingSensorLoad=false;loadSensorReport()}}}
function canReplace(){return !(dirtyBundle||dirtyReport)||confirm(tr('Замінити поточний пакет? Спочатку збережіть контрольну суму й JSON, якщо вони потрібні.','Replace the current bundle? Save its JSON and pins first if needed.'))}
function current(){return view?.questions.find(q=>q.id===$('question-select').value)||view?.questions[0]}
function sourceForm(){return $('source-template').content.cloneNode(true)}
$('source-slot-initial').append(sourceForm());
function moveSource(target){const fs=document.querySelector('#source-slot-initial fieldset,#source-slot-revise fieldset');if(fs&&fs.parentElement.id!==target)$(target).append(fs)}
function markDiagnostic(){if(diagnostic){text('veritas-attached',tr('Діагностика Veritas: ','Veritas diagnostic: ')+diagnostic.status+' · context '+fmt(diagnostic.context_score)+' · entropy '+fmt(diagnostic.entropy)+' · '+tr('Без автоматичної ваги.','No automatic weight.'))}else{text('veritas-attached','')}}
function initTimes(){for(const id of ['deadline','evidence-pub','evidence-known','resolved-time','first-conclusive'])$(id).step='1';$('deadline').value=new Date(Date.now()+7*86400000).toISOString().slice(0,19);$('evidence-known').value=utcValue();$('resolved-time').value=utcValue()}
initTimes();
function attachBundle(next,isDirty=false){
 bundle={bundle_json:next.bundle_json,expected_base:next.view.base,expected_head:next.view.head};view=next.view;report=next.report||null;reportWire=next.report_json||null;resolutions=[];dirtyBundle=isDirty;dirtyReport=false;newOpen=false;
 $('new-panel').hidden=true;$('forecast-view').hidden=false;
 const selected=$('question-select').value;
 replace('question-select',...view.questions.map(q=>{const op=el('option',q.question);op.value=q.id;return op}));
 if(view.questions.some(q=>q.id===selected))$('question-select').value=selected;else if(view.mode==='synthetic'){const revised=view.questions.find(q=>q.versions.length>1);if(revised)$('question-select').value=revised.id}
 render();
}
function render(){
 labels();markDiagnostic();if(jointDraft)renderJoint();
 if(!view){text('cohort-title',tr('Немає відкритого прогнозу','No open forecast'));return}
 text('cohort-title',view.mode==='synthetic'?tr('Фіктивний контрольний приклад','Fictional control example'):view.cohort_id);
 text('cohort-status',view.mode==='prospective'?tr('Проспективний пакет · час сервера, зовнішній час не підтверджено','Prospective bundle · server timestamp, external time not verified'):tr('Історичний / синтетичний режим · лише читання','Historical / synthetic mode · read only'));
 const q=current();if(!q)return;const f=q.forecast,versions=q.versions||[],p=f.forecast_probability;
 text('prob',pct(p));$('probfill').style.width=Math.max(0,Math.min(100,p*100))+'%';text('prob-detail',tr('НІ: ','NO: ')+pct(1-p)+' · '+tr('не калібровано','uncalibrated'));
 text('initial',pct(versions[0]?.probability));text('prior-detail','Prior '+pct(q.prior));text('revision-count',Math.max(0,versions.length-1));text('deadline-view',normDate(q.deadline));text('question-view',q.question);text('yes-view',q.yes_rule);text('no-view',q.no_rule);text('resolve-view',tr('Джерело встановлення: ','Resolution source: ')+q.resolution_source);
 replace('timeline',...versions.map((v,i)=>{const li=el('li');li.append(el('strong',pct(v.probability)),el('p',(i===0?tr('Початковий прогноз','Initial forecast'):tr('Ревізія ','Revision ')+i)+' · '+normDate(v.issued_at)),el('small',v.sha256.slice(0,12)+'…','muted'));return li}));
 replace('groups-view',...(q.groups.length?q.groups.map(g=>{const a=el('article',undefined,'entry');const sign=g.likelihood_ratio>1?'positive':g.likelihood_ratio<1?'negative':'';a.append(el('h4',g.id),el('p','LR '+g.likelihood_ratio,sign),el('p',g.basis),el('small',g.source_ids.join(', '),'muted'));return a}):[el('p',tr('Лише початкова оцінка; сигналів не зважено.','Prior only; no weighted evidence.'),'muted')]));
 replace('evidence-view',...(q.evidence.length?q.evidence.map(r=>{const d=el('details',undefined,'entry');d.append(el('summary',r.id+' · '+r.kind+' · '+normDate(r.known_at)),el('p',r.text),el('p',tr('Джерело: ','Source: ')+r.reference,'muted'));if(r.origin)d.append(el('p',tr('Походження: ','Origin: ')+r.origin,'muted'));if(r.veritas)d.append(el('span','Veritas '+r.veritas.status+' · '+tr('діагностика','diagnostic'),'tag'));return d}):[el('p',tr('Ще немає джерел.','No sources yet.'),'muted')]));
 const prospective=view.mode==='prospective';
 $('revise-panel').hidden=!prospective||newOpen;
 $('score-form').hidden=!prospective;
 if(prospective&&!newOpen)moveSource('source-slot-revise');
 const group=$('group-select').value;
 const first=el('option',tr('Нова заявлена група','New declared group'));first.value='';
 replace('group-select',first,...q.groups.map(g=>{const op=el('option',g.id);op.value=g.id;return op}));
 if(q.groups.some(g=>g.id===group))$('group-select').value=group;
 $('group-name').disabled=Boolean($('group-select').value)&&!newOpen;
 text('base-pin',view.base);text('head-pin',view.head);$('export').disabled=false;$('export-score').disabled=!report;
 renderScore();
}
function renderScore(){
 const box=$('score-view');box.replaceChildren();
 if(!report){box.append(el('p',tr('Немає зафіксованих оцінок результатів.','No recorded outcome evaluation.'),'muted'));return}
 const a=report.original_report||report;
 const values=[['Brier',fmt(a.brier)], [tr('Початковий prior','Prior'),fmt(a.prior_brier)], [tr('Парні: перший / останній','Paired: first / last'),fmt(report.paired_first_brier)+' / '+fmt(report.paired_last_brier)]];
 const cards=el('div',undefined,'stats');for(const [k,v] of values){const c=el('div',undefined,'card');c.append(el('small',k),el('strong',v));cards.append(c)}box.append(cards,el('p',tr('Покриття: ','Coverage: ')+(a.scored??0)+' / '+(a.due??0)+' · '+tr('збіг знаменників: ','matched cases: ')+(report.paired_events??0),'muted'));
 for(const row of report.rows||[]){const node=el('div',undefined,'entry');node.append(el('b',row.id),el('p',row.status+' · '+(row.comparison_status||'')+' · '+pct(row.first_probability)+' → '+pct(row.latest_recorded_probability)));box.append(node)}
}
function openNew(){
 newOpen=true;$('new-panel').hidden=false;$('revise-panel').hidden=true;moveSource('source-slot-initial');$('group-name').disabled=false;$('evidence-known').value=utcValue();$('question').focus()
}
function sourceInput(initial){
 const s=$('evidence-text').value;
 if(!s.trim()){if(initial&&!['evidence-origin','evidence-ref','evidence-pub','group-name','group-basis'].some(id=>$(id).value.trim()))return null;throw Error(tr('Заповніть текст доказу.','Enter evidence text.'))}
 for(const id of ['evidence-origin','evidence-ref','evidence-pub','evidence-known','group-basis'])if(!$(id).value.trim())throw Error(tr('Заповніть походження, джерело, час і підставу.','Enter origin, reference, timestamps and basis.'));
 const id=uid('source'),source={id,kind:'source',text:s,origin:$('evidence-origin').value.trim(),reference:$('evidence-ref').value.trim(),published_at:utcInput($('evidence-pub').value),known_at:utcInput($('evidence-known').value)};
 if(diagnostic&&s===diagnosticText)source.veritas=diagnostic;
 const route=initial?'':$('group-select').value, q=current(), gr=route?q.groups.find(g=>g.id===route):null;
 if(!route&&!$('group-name').value.trim())throw Error(tr('Назвіть нову групу.','Name the new group.'));
 if(!route&&!initial&&q.groups.some(g=>g.id===$('group-name').value.trim()))throw Error(tr('Оберіть наявну групу зі списку.','Select the existing group instead.'));
 if(!$('lr').value.trim())throw Error('Likelihood ratio required');
 return {source,group:{id:route||$('group-name').value.trim(),source_ids:[...(gr?.source_ids||[]),id],likelihood_ratio:Number($('lr').value),basis:$('group-basis').value.trim()}};
}
function clearSource(){
 for(const id of ['evidence-text','evidence-origin','evidence-ref','evidence-pub','group-name','group-basis'])$(id).value='';
 $('evidence-known').value=utcValue();$('lr').value='1';diagnostic=null;diagnosticText=null;markDiagnostic()
}
$('evidence-text').addEventListener('input',()=>{if(diagnostic&&$('evidence-text').value!==diagnosticText){diagnostic=null;diagnosticText=null;markDiagnostic()}});
$('group-select').addEventListener('change',()=>{$('group-name').disabled=Boolean($('group-select').value);const g=current()?.groups.find(x=>x.id===$('group-select').value);if(g)$('lr').value=String(g.likelihood_ratio)});
$('new').addEventListener('click',openNew);
$('demo').addEventListener('click',()=>{if(canReplace())run(async()=>{clearSource();resetJoint();attachBundle(await api('demo'))})});
$('question-select').addEventListener('change',()=>{render();$('resolution-basis').value='';$('first-conclusive').value=''});
$('new-form').addEventListener('submit',e=>{e.preventDefault();if(!canReplace())return;run(async()=>{
 if(!$('new-form').reportValidity())return;
 if(jointDraft&&(!diagnostic||$('evidence-text').value!==diagnosticText||!$('joint-review').checked))throw Error(tr('Для спільного прогнозу потрібен незмінний повний текст і явна перевірка.','The joint forecast needs unchanged full evidence and explicit review.'));
 const initial=sourceInput(true),q={id:uid('question'),question:$('question').value.trim(),yes_rule:$('yes-rule').value.trim(),no_rule:$('no-rule').value.trim(),deadline:utcInput($('deadline').value),resolution_source:$('resolution-source').value.trim(),prior:Number($('prior').value)/100,prior_basis:$('prior-basis').value.trim()||'Declared initial estimate; no empirical calibration.',evidence:initial?[initial.source]:[],groups:initial?[initial.group]:[]};
 if(q.prior!==.5&&!$('prior-basis').value.trim())throw Error(tr('Обґрунтуйте prior, якщо він не 50%.','Explain a non-50% prior.'));
 const payload={spec:{cohort_id:uid('cohort'),mode:'prospective',questions:[q]}};
 if(jointDraft)payload.joint_review={...jointWire,confirmed:$('joint-review').checked};
 const result=await api('freeze',payload);clearSource();resetJoint();attachBundle(result,true);
})});
$('revise-form').addEventListener('submit',e=>{e.preventDefault();if(dirtyReport&&!confirm(tr('Оцінку для старого HEAD ще не збережено. Продовжити?','The report for the old HEAD has not been saved. Continue?')))return;run(async()=>{
 if(!$('revise-form').reportValidity())return;const q=current(),{source,group}=sourceInput(false);
 const groups=q.groups.filter(g=>g.id!==group.id).concat(group);
 const result=await api('revise',{...bundle,patch:{question_id:q.id,reason:$('revision-reason').value.trim(),outcome_status:'UNRESOLVED',new_evidence:[source],source_revisions:[],groups}});
 const savedResolutions=resolutions;clearSource();attachBundle(result,true);resolutions=savedResolutions;$('revision-reason').value='';$('unresolved').checked=false;
})});
$('score-form').addEventListener('submit',e=>{e.preventDefault();run(async()=>{
 if(!$('score-form').reportValidity())return;
 const prev=resolutions.filter(r=>r.id!==current().id);
 const candidate={id:current().id,outcome:$('outcome').value,known_at:utcInput($('resolved-time').value),reference:$('resolved-ref').value.trim(),basis:$('resolution-basis').value.trim(),first_conclusive_at:$('first-conclusive').value?utcInput($('first-conclusive').value):null};
 const next=[...prev,candidate],response=await api('score',{...bundle,resolutions:next});resolutions=next;report=response.report;reportWire=response.report_json;dirtyReport=true;render();
})});
function download(name,data){const b=new Blob([data+'\n'],{type:'application/json'});const url=URL.createObjectURL(b);const link=el('a');link.href=url;link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1200)}
$('export').addEventListener('click',()=>{if(bundle){download('foresight-'+view.base.slice(0,12)+'-bundle.json',bundle.bundle_json);dirtyBundle=false}});
$('export-score').addEventListener('click',()=>{if(report){download('foresight-'+view.base.slice(0,12)+'-evaluation.json',reportWire);dirtyReport=false}});
async function rawFile(input,max){const file=input.files[0];if(!file||file.size>max)throw Error(tr('Файл відсутній або завеликий.','File missing or over the preview limit.'));return file.text()}
async function readFile(input,max){return JSON.parse(await rawFile(input,max))}
$('import-form').addEventListener('submit',e=>{e.preventDefault();if(!canReplace())return;run(async()=>{
 const raw=await rawFile($('import-file'),550000);
 const b={bundle_json:raw,expected_base:$('import-base').value.trim(),expected_head:$('import-head').value.trim()};
 const result=await api('inspect',b);clearSource();resetJoint();attachBundle({bundle_json:result.bundle_json,view:result.view});renderTab('forecast');
})});
try{const raw=sessionStorage.getItem('veritas-foresight-handoff-v1');sessionStorage.removeItem('veritas-foresight-handoff-v1');if(raw){transfer=JSON.parse(raw);$('transfer-panel').hidden=false;text('transfer-summary',(JSON.parse(transfer.response_json)?.article_text?.length||0)+' chars · '+String(transfer.version||'?'))}}catch{}
$('accept-transfer').addEventListener('click',()=>run(async()=>{
 if(!transfer)return;const exact=JSON.parse(transfer.response_json).article_text;
 const r=await api('diagnostic',{response_json:transfer.response_json,text:exact,version:transfer.version});
 if(!view||view.mode!=='prospective'||newOpen){openNew()}else{moveSource('source-slot-revise')}
 $('evidence-text').value=exact;diagnostic=r.diagnostic;diagnosticText=exact;markDiagnostic();transfer=null;$('transfer-panel').hidden=true;$('evidence-origin').focus()
}));
$('discard-transfer').addEventListener('click',()=>{transfer=null;$('transfer-panel').hidden=true});
function bar(name,v,bad=false){const row=el('div',undefined,'chart-row'),track=el('div',undefined,'chart-track'),fill=el('div',undefined,'chart-bar'+(bad?' bad':''));fill.style.width=Math.max(0,Math.min(100,v/.25*100))+'%';track.append(fill);row.append(el('span',name),track,el('span',fmt(v),'chart-val'));return row}
function drawSensors(){
 if(!sensorReport)return;const r=sensorReport.noaa.payload,m=r.experiments.none.scores,b=m.adaptive_grouped.brier,s=m.seasonal_prior.brier;
 text('sensor-n',r.test_issues);text('sensor-brier',fmt(b));text('sensor-delta','−'+((s-b)/s*100).toFixed(2)+'%');
 replace('sensor-chart',bar(tr('Рівномірний','Uniform'),m.uniform.brier),bar(tr('Сезонний','Seasonal'),s),bar(tr('Один сенсор','Single sensor'),m.single_sensor.brier),bar(tr('Адаптивні','Adaptive'),b),bar(tr('Без сигналів','All missing'),r.experiments.missing_all.scores.adaptive_grouped.brier),bar(tr('Реверс (контроль)','Reversal (control)'),r.experiments.reverse_all.scores.adaptive_grouped.brier,true));
 text('sensor-detail',tr('Результати на однакових 1461 випадках · слабкі сигнали: ','Same 1461 resolved cases · weak signals: ')+r.experiments.none.issues_with_weak_signals+tr(' · аномалії: ',' · anomalies: ')+r.experiments.none.issues_with_anomaly+tr(' · сирі суперечності: ',' · raw conflicts: ')+r.experiments.none.issues_with_raw_conflict+tr('. Оцінка описова, статистичну значущість не встановлено.','. Descriptive; significance not established.'));
 if(sensorCandidate)drawSensorCase()
}
async function loadSensorReport(){if(sensorReport){drawSensors();return}if(busy){pendingSensorLoad=true;return}await run(async()=>{sensorReport=await api('sensor-report');drawSensors()})}
function drawSensorCase(){const c=sensorCandidate.candidate,nodes=[el('h3',c.case_id),el('p',tr('Адаптивна оцінка ТАК: ','Adaptive YES: ')+pct(c.p_yes.adaptive_grouped)+' · '+tr('НІ: ','NO: ')+pct(c.p_no.adaptive_grouped)+' · '+tr('навчальні випадки: ','training cases: ')+c.training_count),el('p','SHA256: '+sensorCandidate.sha256,'hash')];
 for(const f of c.features){const card=el('div',undefined,'entry');card.append(el('b',f.source_id+' · '+f.group),el('p','Threshold '+f.threshold+' / Anomaly '+f.anomaly));for(const g of c.contributions.filter(x=>x.source_id===f.source_id)){card.append(el('p',g.channel+' · '+g.status+' · log LR '+fmt(g.log_lr)+' · n='+g.resolved_observed+' · '+tr('історична частка влучань ','historical directional accuracy ')+pct(g.directional_accuracy_shrunk),'muted'))}nodes.push(card)}replace('sensor-case',...nodes)}
$('sensor-demo').addEventListener('click',()=>run(async()=>{sensorCandidate=await api('assess',{use_demo:true});drawSensorCase()}));
$('sensor-form').addEventListener('submit',e=>{e.preventDefault();run(async()=>{const dataset=await readFile($('sensor-file'),500000);sensorCandidate=await api('assess',{dataset,case_id:$('sensor-id').value.trim()});drawSensorCase()})});
for(const button of document.querySelectorAll('[data-tab]'))button.addEventListener('click',()=>renderTab(button.dataset.tab));
for(const l of ['uk','en'])$(l).addEventListener('click',()=>{lang=l;render();if(sensorReport)drawSensors()});
window.addEventListener('beforeunload',event=>{if(dirtyBundle||dirtyReport){event.preventDefault();event.returnValue=''}});
function resetJoint(){
 jointDraft=null;jointWire=null;$('joint-panel').hidden=true;$('joint-review-label').hidden=true;$('joint-review').required=false;$('joint-review').checked=false;
}
function renderJoint(){
 if(!jointDraft)return;
 const d=jointDraft.diagnostic;
 text('joint-diagnostic','Veritas '+d.status+' · context '+fmt(d.context_score)+' · entropy '+fmt(d.entropy)+' · SHA256 '+d.input_sha256);
 const nodes=jointDraft.candidates.map(c=>{
   const box=el('div',undefined,'entry');
   box.append(el('p',c.quote),el('small',tr('Згадки дат (не дедлайн): ','Date mentions (not a deadline): ')+(c.date_mentions.join(', ')||'—'),'muted'));
   const select=el('button',tr('Взяти за основу питання','Use as question basis'));select.type='button';
   select.addEventListener('click',()=>{
     // Quoted material remains verbatim: no transformation of negation or attribution.
     $('question').value=tr('Чи відбудеться подія, описана тут: ','Will the event described here occur: ')+'“'+c.quote+'”';
     for(const id of ['yes-rule','no-rule','deadline','resolution-source'])$(id).value='';
     $('joint-review').checked=false;$('question').focus()
   });box.append(select);return box
 });
 if(!nodes.length)nodes.push(el('p',tr('Явної прогнозної фрази не знайдено. Повний сигнал збережено в редакторі; сформулюйте перевірне питання самостійно.','No explicit prospective phrase found. Full evidence is in the editor; define a falsifiable question yourself.'),'muted'));
 replace('joint-candidates',...nodes);
}
$('joint-manual').addEventListener('click',()=>{$('question').value='';$('joint-review').checked=false;$('question').focus()});
$('joint-discard').addEventListener('click',()=>{resetJoint();clearSource();$('prior').value='50';initTimes();$('question').focus()});
for(const id of ['question','yes-rule','no-rule','deadline','resolution-source','prior','prior-basis','evidence-text','evidence-origin','evidence-ref','evidence-pub','evidence-known','group-name','group-basis','lr']){
 $(id).addEventListener('input',()=>{if(jointDraft)$('joint-review').checked=false});
}
async function prepareJoint(){
 const packet=transfer,exact=JSON.parse(packet.response_json).article_text;
 const r=await api('propose',{response_json:packet.response_json,text:exact,version:packet.version});
 jointDraft=r;jointWire={response_json:packet.response_json,version:packet.version};openNew();$('joint-panel').hidden=false;$('joint-review-label').hidden=false;$('joint-review').required=true;$('joint-review').checked=false;
 $('evidence-text').value=exact;diagnostic=r.diagnostic;diagnosticText=exact;
 // Original URL is a user-submitted reference, not proof of origin.
 if(typeof packet.source_url==='string'&&/^https?:\/\//i.test(packet.source_url))$('evidence-ref').value=packet.source_url;
 for(const id of ['deadline','prior','prior-basis','group-basis','evidence-pub','evidence-origin','group-name'])$(id).value='';
 $('lr').value='1';$('evidence-known').value=utcValue();
 transfer=null;$('transfer-panel').hidden=true;markDiagnostic();renderJoint();
 $('joint-panel').scrollIntoView({block:'start'});
}
labels();run(async()=>{
 if(transfer?.joint===true){await prepareJoint();return}
 attachBundle(await api('demo'));if(transfer)$('transfer-panel').hidden=false
});
