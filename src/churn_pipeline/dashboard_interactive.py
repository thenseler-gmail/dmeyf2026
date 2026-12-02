"""Standalone dashboards with model/month selectors and delayed outcome metrics."""
from datetime import datetime,timezone
import json
from pathlib import Path
from .releases import digest

CSS='''body{font:15px system-ui;background:#f3f6fb;color:#18334e;margin:0;padding:28px}main{max-width:1250px;margin:auto}h1{margin-bottom:8px}h2{margin-top:30px}.controls,.cards{display:flex;gap:16px;flex-wrap:wrap;margin:20px 0}label{display:flex;flex-direction:column;gap:6px;font-weight:600}select{font:inherit;padding:10px;min-width:200px;border:1px solid #b9cbdc;border-radius:6px;background:white}.card{flex:1;min-width:180px;background:white;border:1px solid #e0e8f2;padding:20px;border-radius:10px}.card strong{display:block;font-size:26px;margin-top:10px}.note{padding:14px 18px;background:#fff3cd;border-left:4px solid #d8a022;border-radius:5px;line-height:1.6}.muted{color:#526d85;font-size:13px}table{border-collapse:collapse;width:100%;background:white;margin:15px 0;table-layout:fixed}td,th{padding:12px;text-align:left;border-bottom:1px solid #e0e8f2;overflow-wrap:anywhere}th{background:#183b5b;color:white}.tablewrap{overflow-x:auto}svg{background:white;width:100%;max-height:240px;border-radius:6px}.badge{display:inline-block;background:#dcecf5;padding:6px 10px;border-radius:6px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:20px}details{margin:18px 0}summary{cursor:pointer;font-weight:600}a{color:#176b99}@media(max-width:600px){body{padding:14px}.cards{gap:8px}.card{min-width:130px;padding:12px}.card strong{font-size:22px}table{min-width:600px}}'''

SCRIPT=r'''
const DATA=__PAYLOAD__, MODE="__MODE__";
const $=id=>document.getElementById(id), money=v=>v===null?"Pendiente":new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',maximumFractionDigits:0}).format(v), number=v=>v===null?"Pendiente":new Intl.NumberFormat('es-AR').format(v), auc=v=>v===null?"Pendiente":Number(v).toFixed(4);
const monthName=m=>new Intl.DateTimeFormat('es-AR',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(Date.UTC(Math.floor(m/100),m%100-1,1)));
function table(id,headers,rows){const box=$(id);box.replaceChildren();const t=document.createElement('table'),head=document.createElement('thead'),tr=document.createElement('tr');for(const h of headers){const e=document.createElement('th');e.textContent=h;tr.append(e)}head.append(tr);t.append(head);const body=document.createElement('tbody');for(const row of rows){const r=document.createElement('tr');for(const value of row){const e=document.createElement('td');e.textContent=value===null?'Pendiente':value;r.append(e)}body.append(r)}t.append(body);box.append(t)}
function bars(id,rows){const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 700 230');svg.setAttribute('role','img');svg.setAttribute('aria-label',id==='distribution'?'Distribución del score':'Ganancia histórica');const max=Math.max(1,...rows.map(r=>Math.abs(r[1]||0))),n=Math.max(1,rows.length);rows.forEach((r,i)=>{const value=r[1]||0,h=Math.abs(value)/max*145,x=20+i*660/n,b=document.createElementNS(ns,'rect');b.setAttribute('x',x);b.setAttribute('y',value>=0?170-h:170);b.setAttribute('width',Math.min(48,620/n));b.setAttribute('height',h);b.setAttribute('fill',value>=0?'#137c91':'#b64b52');const title=document.createElementNS(ns,'title');title.textContent=String(r[0])+': '+number(r[1]);b.append(title);svg.append(b);const text=document.createElementNS(ns,'text');text.setAttribute('x',x);text.setAttribute('y',212);text.setAttribute('font-size','12');text.textContent=r[0];svg.append(text)});$(id).replaceChildren(svg)}
for(const m of DATA.months){const o=document.createElement('option');o.value=m;o.textContent=monthName(m);$('month').append(o)}
for(const model of DATA.models){const o=document.createElement('option');o.value=model;o.textContent=model==='tp_main_optuna27'?'MAIN':model==='clara_base_eq'?'BASE_EQ':model;$('model').append(o)}
const params=new URLSearchParams(location.search);$('month').value=DATA.months.includes(Number(params.get('month')))?params.get('month'):String(DATA.default_month);$('model').value=DATA.models.includes(params.get('model'))?params.get('model'):DATA.official;
function render(){const month=Number($('month').value),model=$('model').value,row=DATA.rows.find(r=>r.month===month&&r.strategy===model),history=DATA.rows.filter(r=>r.strategy===model&&r.month<=month).sort((a,b)=>a.month-b.month);if(!row){$('status').textContent='Sin campaña para este modelo y mes';return}const evaluated=history.filter(r=>r.month_gain!==null),total=evaluated.reduce((n,r)=>n+r.month_gain,0);$('clients').textContent=number(row.clients);$('sends').textContent=number(row.sends);$('gain').textContent=money(row.month_gain);$('total').textContent=evaluated.length?money(total):'Pendiente';$('auc').textContent=row.auc===null&&row.label_as_of?'No definido':auc(row.auc);$('status').textContent=(row.is_official?'Campaña oficial':'Comparación alternativa')+' · '+(row.label_as_of?'Resultado observado hasta '+monthName(row.label_as_of):'Pendiente de etiquetas t+2');$('coverage').textContent='Acumulado del modelo seleccionado hasta '+monthName(month)+': '+evaluated.length+' de '+history.length+' meses evaluados. No suma modelos alternativos entre sí.';
const imp=DATA.imputation.find(r=>r.month===month&&(!r.strategy||r.strategy===model));$('treatment').textContent=imp?(imp.fallback?'Imputación omitida por fallo · mismo MAIN · ver warnings':imp.applied?'BayesianRidge aplicado · mismos pesos de MAIN':'Faltantes preservados · sin imputación'):'Sin reporte de imputación';if(MODE==='ds')table('imputation',['Aplicada','Fallback','Transform (s)','Nodo (s)','Valores completados'],imp?[[imp.applied?'Sí':'No',imp.fallback?'Sí':'No',Number(imp.transform_seconds).toFixed(3),Number(imp.node_seconds).toFixed(3),number(imp.changed_values)]]:[]);
table('history',['Mes','Clientes','Envíos','Ganancia del mes','AUC BAJA+2','Etiquetas hasta'],history.map(r=>[monthName(r.month),number(r.clients),number(r.sends),money(r.month_gain),auc(r.auc),r.label_as_of?monthName(r.label_as_of):'Pendiente t+2']));bars('gainchart',history.map(r=>[String(r.month),r.month_gain]));bars('distribution',DATA.histograms.filter(r=>r.month===month&&r.strategy===model).map(r=>[(r.bucket/10).toFixed(1),r.clients]));
if(MODE==='ds'){const quality=DATA.quality.filter(r=>r.month===month&&(!r.strategy||r.strategy===model)),issues=DATA.issues.filter(r=>r.month===month&&(!r.strategy||r.strategy===model));table('quality',['Nodo','Estado','Segundos'],quality.map(r=>[r.node,r.status,r.seconds===null?'—':Number(r.seconds).toFixed(2)]));table('issues',['Nodo','Código','Severidad','Cantidad'],issues.slice(0,60).map(r=>[r.node,r.code,r.severity,r.count]));table('contract',['Modelo','Release','Semántica','Manifest SHA256'],[[model,row.release_id,row.score_semantics,row.manifest_sha256]]);table('missing',['Feature','Faltantes'],DATA.missing.filter(r=>r.month===month&&r.strategy===model).slice(0,12).map(r=>[r.column,(100*r.fraction).toFixed(2)+'%']));table('technical',['Score medio · toda la población','Score medio · seleccionados'],[[row.mean_score.toFixed(4),row.mean_selected_score===null?'—':row.mean_selected_score.toFixed(4)]]);}else{table('comparison',['Modelo','Clientes','Envíos','Ganancia del mes','AUC BAJA+2','Rol'],DATA.rows.filter(r=>r.month===month).map(r=>[r.strategy,number(r.clients),number(r.sends),money(r.month_gain),auc(r.auc),r.is_official?'Oficial':'Alternativa']));}
try{const u=new URL(location.href);u.searchParams.set('month',month);u.searchParams.set('model',model);historyReplace(u)}catch(e){}
}
function historyReplace(u){window.history.replaceState(null,'',u)}
$('month').addEventListener('change',render);$('model').addEventListener('change',render);render();
'''


def load_data(path,month,official):
    import duckdb
    with duckdb.connect(str(path),read_only=True) as db:
        db.execute('SET enable_progress_bar=false')
        def records(sql,params=None):
            q=db.execute(sql,params or []);names=[d[0] for d in q.description]
            return [dict(zip(names,r)) for r in q.fetchall()]
        rows=records('''SELECT month,strategy,release_id,clients,sends,mean_score,mean_selected_score,
            score_semantics,is_official,month_gain,auc,label_as_of,evaluation_status,
            (SELECT manifest_sha256 FROM core.model_releases r WHERE r.release_id=p.release_id) AS manifest_sha256
            FROM marts.campaign_performance p WHERE month=? OR month IN(SELECT month FROM ops.publications)
            ORDER BY month,strategy''',[month])
        histogram=records('''SELECT s.month,s.strategy,least(9,floor(s.score*10)::INTEGER) AS bucket,count(*) AS clients
            FROM marts.scores s JOIN core.delivery_campaigns d ON s.month=d.month AND s.strategy=d.strategy
            JOIN core.campaign_batches c ON c.campaign_id=d.campaign_id AND c.score_batch_id=s.score_batch_id
            GROUP BY 1,2,3 ORDER BY 1,2,3''')
        quality=[];issues=[];missing=[];imputation=[]
        raw=records('SELECT month,node,status,report_json FROM marts.validation_runs_latest ORDER BY month,node')
        for entry in raw:
            report=json.loads(entry['report_json']);sid=report.get('strategy')
            quality.append(dict(month=entry['month'],node=entry['node'],status=entry['status'],strategy=sid,seconds=report.get('seconds')))
            if entry['node']=='03B_IMPUTACION':
                imputation.append(dict(month=entry['month'],strategy=sid,applied=report.get('imputation_applied',False),
                    fallback=report.get('fallback_used',False),transform_seconds=report.get('transform_seconds',0),
                    node_seconds=report.get('node_seconds',0),changed_values=report.get('changed_values',0),
                    artifact_sha256=report.get('artifact_sha256')))
            details=report.get('validation',report)
            for issue in details.get('issues',[]):
                issues.append(dict(month=entry['month'],node=entry['node'],strategy=sid,code=issue['code'],severity=issue['severity'],count=issue.get('count',1)))
            if entry['node']=='06_SCORING':
                for col,profile in sorted(details.get('profiles',{}).items(),key=lambda x:-(x[1].get('missing_fraction') or 0))[:12]:
                    missing.append(dict(month=entry['month'],strategy=sid,column=col,fraction=profile.get('missing_fraction') or 0))
    return dict(rows=rows,months=sorted({r['month'] for r in rows}),models=sorted({r['strategy'] for r in rows}),
                official=official,default_month=month,histograms=histogram,quality=quality,issues=issues,missing=missing,imputation=imputation)


def render(path,directory,*,month,official_strategy,elapsed_seconds=0):
    data=load_data(path,month,official_strategy)
    if not data['rows']: raise ValueError('No hay entregas para el dashboard')
    encoded=json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    root=Path(directory);root.mkdir(parents=True,exist_ok=True);outputs={}
    for name,mode,title in [('negocio','business','Resultados de campañas'),('data_science','ds','Mantenimiento de Data Science')]:
        body='<div class="badge">Ensayo · política provisional MAIN 4.500 · resultado BAJA+2 con rezago t+2</div>'
        body+='<div class="controls"><label>Mes<select id="month" aria-label="Mes procesado"></select></label><label>Modelo<select id="model" aria-label="Modelo"></select></label></div><p id="status"></p><p id="treatment" class="note"></p><p class="muted">Los selectores filtran la vista; no cambian la estrategia oficial.</p>'
        body+='<div class="cards">'+''.join(f'<div class="card">{label}<strong id="{key}"></strong></div>' for key,label in [('gain','Ganancia del mes'),('total','Ganancia acumulada'),('auc','AUC · BAJA+2'),('clients','Clientes'),('sends','Envíos')])+'</div><p id="coverage" class="muted"></p>'
        body+='<h2>Mes seleccionado · '+('comparación de modelos' if mode=='business' else 'calidad y contrato')+'</h2>'
        if mode=='business': body+='<div class="tablewrap" id="comparison"></div>'
        else:
            body+='<h2>Imputación</h2><div class="tablewrap" id="imputation"></div><div class="tablewrap" id="quality"></div><h2>Modelo en ejecución</h2><div class="tablewrap" id="contract"></div><h2>Alertas del mes y modelo</h2><div class="tablewrap" id="issues"></div><h2>Features con mayor proporción de faltantes</h2><div class="tablewrap" id="missing"></div><details><summary>Interpretación técnica de scores</summary><p>El score medio es el promedio de toda la población; el seleccionado promedia solo enviar=1. No representan ganancia ni probabilidades calibradas.</p><div class="tablewrap" id="technical"></div></details>'
        body+='<h2>Evolución histórica del modelo seleccionado</h2><div class="tablewrap" id="history"></div><div class="grid"><section><h2>Ganancia por mes</h2><div id="gainchart"></div></section><section><h2>Distribución de scores del mes</h2><div id="distribution"></div></section></div>'
        body+='<details><summary>Definiciones y decisiones pendientes</summary><p>Ganancia según MAIN: +$1.072.500 por BAJA+2 contactada; -$27.500 por otro contacto; no contactados aportan cero. AUC sobre todos los clientes, con BAJA+2 positiva y promedio de empates. El acumulado corresponde a un modelo y meses evaluados; no suma alternativas ni reintentos. Los meses sin t+2 completo quedan pendientes.</p><p>El nodo informa si aplicó imputación o conservó faltantes. Si falla Ridge, continúa el mismo MAIN sin imputar y registra un warning. Los scores no son probabilidades calibradas. BASE_EQ tiene procedencia de target/pesos pendiente de completar. Drift frente a entrenamiento requiere referencia versionada. No se envían mensajes desde el sistema.</p></details>'
        body+=f'<p class="muted">Actualizado UTC: {datetime.now(timezone.utc).isoformat()} · Tiempo del ensayo: {elapsed_seconds:.1f} s</p>'
        script=SCRIPT.replace('__PAYLOAD__',encoded).replace('__MODE__',mode)
        html='<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><style>'+CSS+'</style></head><body><main><h1>'+title+'</h1>'+body+'</main><script>'+script+'</script></body></html>'
        target=root/(name+'.html');target.write_text(html,encoding='utf-8');outputs[name]=dict(path=str(target),sha256=digest(target))
    return outputs
