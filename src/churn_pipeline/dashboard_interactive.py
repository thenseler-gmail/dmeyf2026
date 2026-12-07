"""Standalone dashboards with model/month selectors and delayed outcome metrics."""
from datetime import datetime,timezone
from html import escape
import json
from pathlib import Path
from .releases import digest
from .dashboard_issues import describe_issue

CSS='''body{font:15px system-ui;background:#f3f6fb;color:#18334e;margin:0;padding:28px}main{max-width:1250px;margin:auto}h1{margin-bottom:8px}h2{margin-top:30px}.controls,.cards{display:flex;gap:16px;flex-wrap:wrap;margin:20px 0}label{display:flex;flex-direction:column;gap:6px;font-weight:600}select{font:inherit;padding:10px;min-width:200px;border:1px solid #b9cbdc;border-radius:6px;background:white}.card{flex:1;min-width:180px;background:white;border:1px solid #e0e8f2;padding:20px;border-radius:10px}.card strong{display:block;font-size:26px;margin-top:10px}.note{padding:14px 18px;background:#fff3cd;border-left:4px solid #d8a022;border-radius:5px;line-height:1.6}.muted{color:#526d85;font-size:13px}table{border-collapse:collapse;width:100%;background:white;margin:15px 0;table-layout:fixed}td,th{padding:12px;text-align:left;border-bottom:1px solid #e0e8f2;overflow-wrap:anywhere}th{background:#183b5b;color:white}.tablewrap{overflow-x:auto}svg{background:white;width:100%;max-height:240px;border-radius:6px}.badge{display:inline-block;background:#dcecf5;padding:6px 10px;border-radius:6px}.legend{display:flex;gap:20px;flex-wrap:wrap;padding:12px}.chart svg{max-height:none}.chart{background:white;border-radius:10px;padding:12px}nav{display:flex;gap:20px;margin:16px 0}input{font:inherit;padding:10px;border:1px solid #b9cbdc;border-radius:6px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:20px}details{margin:18px 0}summary{cursor:pointer;font-weight:600}a{color:#176b99}@media(max-width:600px){body{padding:14px}.cards{gap:8px}.card{min-width:130px;padding:12px}.card strong{font-size:22px}table{min-width:600px}}'''

SCRIPT=r'''
const DATA=__PAYLOAD__, MODE="__MODE__";
const $=id=>document.getElementById(id), money=v=>v===null?"Pendiente":new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',maximumFractionDigits:0}).format(v), number=v=>v===null?"Pendiente":new Intl.NumberFormat('es-AR').format(v), auc=v=>v===null?"Pendiente":Number(v).toFixed(4);
const monthName=m=>new Intl.DateTimeFormat('es-AR',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(Date.UTC(Math.floor(m/100),m%100-1,1)));
function table(id,headers,rows){const box=$(id);box.replaceChildren();const t=document.createElement('table'),head=document.createElement('thead'),tr=document.createElement('tr');for(const h of headers){const e=document.createElement('th');e.textContent=h;tr.append(e)}head.append(tr);t.append(head);const body=document.createElement('tbody');for(const row of rows){const r=document.createElement('tr');for(const value of row){const e=document.createElement('td');e.textContent=value===null?'Pendiente':value;r.append(e)}body.append(r)}t.append(body);box.append(t)}
function bars(id,rows){const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 700 230');svg.setAttribute('role','img');svg.setAttribute('aria-label',id==='distribution'?'Distribución del score':'Ganancia histórica');const max=Math.max(1,...rows.map(r=>Math.abs(r[1]||0))),n=Math.max(1,rows.length);rows.forEach((r,i)=>{const value=r[1]||0,h=Math.abs(value)/max*145,x=20+i*660/n,b=document.createElementNS(ns,'rect');b.setAttribute('x',x);b.setAttribute('y',value>=0?170-h:170);b.setAttribute('width',Math.min(48,620/n));b.setAttribute('height',h);b.setAttribute('fill',value>=0?'#137c91':'#b64b52');const title=document.createElementNS(ns,'title');title.textContent=String(r[0])+': '+number(r[1]);b.append(title);svg.append(b);const text=document.createElementNS(ns,'text');text.setAttribute('x',x);text.setAttribute('y',212);text.setAttribute('font-size','12');text.textContent=r[0];svg.append(text)});$(id).replaceChildren(svg)}
function modelName(id){return id==='tp_main_optuna27'?'MAIN':id==='clara_base_eq'?'BASE_EQ':id}
const COLORS=['#176b99','#bf5b19','#6b54a3','#31734e'];
function comparisonSeries(month,cumulative=false){
  const months=DATA.months.filter(m=>m<=month);
  return DATA.models.map((model,i)=>{let total=0;return {model,color:COLORS[i%COLORS.length],points:months.map(m=>{
    const row=DATA.rows.find(r=>r.month===m&&r.strategy===model);
    const value=row&&row.month_gain!==null?row.month_gain:null;
    if(value!==null)total+=value;
    return {month:m,value:value===null?null:cumulative?total:value};
  })}});
}
function gainLines(id,month,cumulative,selected){
  const series=comparisonSeries(month,cumulative),months=DATA.months.filter(m=>m<=month),values=series.flatMap(s=>s.points.map(p=>p.value)).filter(v=>v!==null);
  const box=$(id);box.replaceChildren();
  if(!values.length){box.textContent='Pendiente de etiquetas: todavía no hay ganancias evaluadas.';return}
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 760 310');svg.setAttribute('role','img');svg.setAttribute('aria-label',cumulative?'Ganancia acumulada por modelo':'Ganancia mensual por modelo');
  const lo=Math.min(0,...values),hi=Math.max(0,...values),span=hi-lo||1;
  const X=m=>months.length===1?415:90+months.indexOf(m)/(months.length-1)*630,Y=v=>245-(v-lo)/span*210;
  function el(tag,attrs,text){const e=document.createElementNS(ns,tag);for(const [k,v]of Object.entries(attrs))e.setAttribute(k,v);if(text!==undefined)e.textContent=text;svg.append(e);return e}
  for(let i=0;i<=4;i++){const v=lo+span*i/4;el('line',{x1:90,x2:720,y1:Y(v),y2:Y(v),stroke:'#dfe7ee'});el('text',{x:80,y:Y(v)+4,'text-anchor':'end','font-size':12},(v/1e6).toLocaleString('es-AR',{maximumFractionDigits:1})+' M')}
  el('line',{x1:90,x2:720,y1:Y(0),y2:Y(0),stroke:'#879baa'});
  for(const m of months){el('text',{x:X(m),y:268,'text-anchor':'middle','font-size':12},String(m).slice(4)+'/'+String(m).slice(2,4));}
  for(const s of series){let segment=[];const flush=()=>{if(segment.length>1)el('polyline',{points:segment.join(' '),fill:'none',stroke:s.color,'stroke-width':s.model===selected?3.5:2,'stroke-dasharray':DATA.models.indexOf(s.model)%2?'7 3':'none'});segment=[]};
    for(const p of s.points){if(p.value===null){flush();continue}segment.push(X(p.month)+','+Y(p.value));const point=el('circle',{cx:X(p.month),cy:Y(p.value),r:s.model===selected?5:4,fill:s.color,stroke:'white','stroke-width':1,tabindex:0});const title=document.createElementNS(ns,'title');title.textContent=modelName(s.model)+' · '+monthName(p.month)+': '+money(p.value);point.append(title)}flush();
  }
  box.append(svg);const legend=document.createElement('div');legend.className='legend';
  for(const s of series){const item=document.createElement('span');item.style.color=s.color;item.textContent=(DATA.models.indexOf(s.model)%2?'┄ ':'━ ')+modelName(s.model)+(s.model===selected?' · seleccionado':'');legend.append(item)}box.append(legend);
}
function monthIssues(month,model='all'){return DATA.issues.filter(r=>r.month===month&&(model==='all'||!r.strategy||r.strategy===model))}
function warningCounts(issues){return {warnings:issues.filter(r=>r.severity==='WARNING').length,errors:issues.filter(r=>r.severity==='ERROR').length}}
function warningSummary(month){
 const issues=monthIssues(month),counts=warningCounts(issues);$('warningCount').textContent=number(counts.warnings);$('errorCount').textContent=number(counts.errors);
 $('warningCoverage').textContent='Corrida de '+monthName(month)+' · ambos modelos y controles comunes. Cada alerta cuenta una vez; se unifican copias del mismo reporte y no se suman reintentos sustituidos.';
 $('warningLink').href='warnings.html?month='+month+'&model=all';
}
function renderWarningDetails(month,model){
 const query=$('issueSearch').value.trim().toLowerCase(),severity=$('severity').value;
 const issues=monthIssues(month,model).filter(r=>(severity==='all'||r.severity===severity)&&[r.code,r.column||'',r.node,r.description].join(' ').toLowerCase().includes(query));
 $('issueCoverage').textContent=issues.length+' registros visibles. Sin recorte de filas. La cantidad afectada puede medir features, filas o eventos según el control; no se suma entre controles.';
 table('warningDetails',['Nodo / modelo','Código / severidad','Feature','Qué significa','Qué revisar','Cantidad afectada','Registro'],issues.map(r=>[
 r.node+' · '+(r.strategy?modelName(r.strategy):'Control común'),r.code+' · '+r.severity,r.column||'—',r.description+(r.context?' · '+r.context:''),r.action,number(r.count)+' '+r.unit,r.recorded_at+' · '+r.run_id
 ]));
 if(!issues.length)$('issueCoverage').textContent='No hay alertas registradas para estos filtros.';
}

for(const m of DATA.months){const o=document.createElement('option');o.value=m;o.textContent=monthName(m);$('month').append(o)}
if(MODE==='warnings'){const o=document.createElement('option');o.value='all';o.textContent='Todos los modelos';$('model').append(o)}
for(const model of DATA.models){const o=document.createElement('option');o.value=model;o.textContent=model==='tp_main_optuna27'?'MAIN':model==='clara_base_eq'?'BASE_EQ':model;$('model').append(o)}
const params=new URLSearchParams(location.search);$('month').value=DATA.months.includes(Number(params.get('month')))?params.get('month'):String(DATA.default_month);$('model').value=MODE==='warnings'&&(params.get('model')===null||params.get('model')==='all')?'all':DATA.models.includes(params.get('model'))?params.get('model'):DATA.official;
function render(){const month=Number($('month').value),model=$('model').value;warningSummary(month);
if(MODE==='warnings'){$('status').textContent='Detalle del mes ? '+(model==='all'?'todos los modelos':modelName(model));$('treatment').hidden=true;renderWarningDetails(month,model);updateLocation(month,model);return}const row=DATA.rows.find(r=>r.month===month&&r.strategy===model),history=DATA.rows.filter(r=>r.strategy===model&&r.month<=month).sort((a,b)=>a.month-b.month);if(!row){$('status').textContent='Sin campaña para este modelo y mes';return}const evaluated=history.filter(r=>r.month_gain!==null),total=evaluated.reduce((n,r)=>n+r.month_gain,0);$('clients').textContent=number(row.clients);$('sends').textContent=number(row.sends);$('gain').textContent=money(row.month_gain);$('total').textContent=evaluated.length?money(total):'Pendiente';$('auc').textContent=row.auc===null&&row.label_as_of?'No definido':auc(row.auc);$('status').textContent=(row.is_official?'Campaña oficial':'Comparación alternativa')+' · '+(row.label_as_of?'Resultado observado hasta '+monthName(row.label_as_of):'Pendiente de etiquetas t+2');$('coverage').textContent='Acumulado del modelo seleccionado hasta '+monthName(month)+': '+evaluated.length+' de '+history.length+' meses evaluados. No suma modelos alternativos entre sí.';
const imp=DATA.imputation.find(r=>r.month===month&&(!r.strategy||r.strategy===model));$('treatment').textContent=imp?(imp.fallback?'Imputación omitida por fallo · mismo MAIN · ver warnings':imp.applied?'BayesianRidge aplicado · mismos pesos de MAIN':'Faltantes preservados · sin imputación'):'Sin reporte de imputación';if(MODE==='ds')table('imputation',['Aplicada','Fallback','Transform (s)','Nodo (s)','Valores completados'],imp?[[imp.applied?'Sí':'No',imp.fallback?'Sí':'No',Number(imp.transform_seconds).toFixed(3),Number(imp.node_seconds).toFixed(3),number(imp.changed_values)]]:[]);
table('history',['Mes','Clientes','Envíos','Ganancia del mes','AUC BAJA+2','Etiquetas hasta'],history.map(r=>[monthName(r.month),number(r.clients),number(r.sends),money(r.month_gain),auc(r.auc),r.label_as_of?monthName(r.label_as_of):'Pendiente t+2']));gainLines('gainchart',month,false,model);gainLines('cumulativechart',month,true,model);
if(MODE==='ds'){const quality=DATA.quality.filter(r=>r.month===month&&(!r.strategy||r.strategy===model)),issues=DATA.issues.filter(r=>r.month===month&&(!r.strategy||r.strategy===model));table('quality',['Nodo','Estado','Segundos'],quality.map(r=>[r.node,r.status,r.seconds===null?'—':Number(r.seconds).toFixed(2)]));table('issues',['Nodo','Código','Registros WARNING','Registros ERROR'],[...new Set(issues.map(r=>r.node))].map(node=>{const counts=warningCounts(issues.filter(r=>r.node===node));return [node,'Detalle en la página de warnings',counts.warnings,counts.errors]}));table('contract',['Modelo','Release','Semántica','Manifest SHA256'],[[model,row.release_id,row.score_semantics,row.manifest_sha256]]);table('missing',['Feature','Faltantes'],DATA.missing.filter(r=>r.month===month&&r.strategy===model).slice(0,12).map(r=>[r.column,(100*r.fraction).toFixed(2)+'%']));table('technical',['Score medio · toda la población','Score medio · seleccionados'],[[row.mean_score.toFixed(4),row.mean_selected_score===null?'—':row.mean_selected_score.toFixed(4)]]);}else{table('comparison',['Modelo','Clientes','Envíos','Ganancia del mes','AUC BAJA+2','Rol'],DATA.rows.filter(r=>r.month===month).map(r=>[modelName(r.strategy),number(r.clients),number(r.sends),money(r.month_gain),auc(r.auc),r.is_official?'Oficial':'Alternativa']));}
updateLocation(month,model);
}
function updateLocation(month,model){try{const u=new URL(location.href);u.searchParams.set('month',month);u.searchParams.set('model',model);historyReplace(u)}catch(e){}
}
function historyReplace(u){window.history.replaceState(null,'',u)}
if(MODE==='warnings'){$('issueSearch').addEventListener('input',render);$('severity').addEventListener('change',render)}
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
        quality=[];issues=[];missing=[];imputation=[];seen_issues={}
        raw=records('SELECT month,node,status,run_id,recorded_at,report_sha256,report_json FROM marts.validation_runs_latest ORDER BY month,node,run_order')
        for entry in raw:
            report=json.loads(entry['report_json']);sid=report.get('strategy')
            quality.append(dict(month=entry['month'],node=entry['node'],status=entry['status'],strategy=sid,seconds=report.get('seconds')))
            if entry['node']=='03B_IMPUTACION':
                imputation.append(dict(month=entry['month'],strategy=sid,applied=report.get('imputation_applied',False),
                    fallback=report.get('fallback_used',False),transform_seconds=report.get('transform_seconds',0),
                    node_seconds=report.get('node_seconds',0),changed_values=report.get('changed_values',0),
                    artifact_sha256=report.get('artifact_sha256')))
            details=report.get('validation',report)
            for issue_no,issue in enumerate(details.get('issues',[])):
                issue_key=(entry['month'],entry['report_sha256'],issue_no)
                if issue_key in seen_issues:
                    previous=seen_issues[issue_key]
                    previous['node']+=' / '+entry['node']
                    previous['run_id']+=' / '+entry['run_id']
                    continue
                description,action,unit=describe_issue(issue['code'])
                context=[]
                if report.get('error_type'): context.append('Tipo de fallo: '+report['error_type'])
                for key,label in [('fit_warning_types','Ajuste'),('load_warning_types','Carga')]:
                    if report.get(key): context.append(label+': '+', '.join(report[key]))
                if issue['code']=='INCOMPLETE_HISTORY_DIAGNOSTIC':
                    months=report.get('missing_history_months',details.get('missing_history_months',[]))
                    if months: context.append('Meses ausentes: '+', '.join(map(str,months)))
                issues.append(dict(month=entry['month'],node=entry['node'],strategy=sid,code=issue['code'],
                    severity=issue['severity'],count=issue.get('count',1),column=issue.get('column'),
                    description=description,action=action,unit=unit,context='; '.join(context),
                    run_id=entry['run_id'],recorded_at=entry['recorded_at']))
                seen_issues[issue_key]=issues[-1]
            if entry['node']=='06_SCORING':
                for col,profile in sorted(details.get('profiles',{}).items(),key=lambda x:-(x[1].get('missing_fraction') or 0))[:12]:
                    missing.append(dict(month=entry['month'],strategy=sid,column=col,fraction=profile.get('missing_fraction') or 0))
    return dict(rows=rows,months=sorted({r['month'] for r in rows}),models=sorted({r['strategy'] for r in rows}),
                official=official,default_month=month,histograms=histogram,quality=quality,issues=issues,missing=missing,imputation=imputation)


EXPLORATION_START,EXPLORATION_END='<!--exploracion-->','<!--/exploracion-->'
EXPLORATION_CSS=('.exp-strategies{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin:12px 0 24px}'
    '.exp-strategy{background:white;border:1px solid #e0e8f2;border-left:4px solid #176b99;border-radius:8px;padding:14px 18px}'
    '.exp-strategy h4{margin:0 0 8px}.exp-tablewrap{overflow-x:auto}.exp-table td,.exp-table th{vertical-align:top}'
    '.exp-more td{padding-top:0}.exp-more blockquote{margin:6px 0 6px 12px;padding-left:10px;border-left:3px solid #c9d6e2}'
    '.exp-glossary dt{font-weight:600;margin-top:8px}.exp-glossary dd{margin:2px 0 0 0}')
DECISIONS={'mergeada':'Incorporada','alternativa':'Alternativa (se compara)','cerrada':'Cerrada',
           'herramienta':'Herramienta','medicion':'Medición'}


def _text(value):
    # Texto del archivo tal cual, escapado; las comillas invertidas no cierran la cerca HTML de Quarto.
    if not isinstance(value,str): raise ValueError('texto esperado')
    return escape(value).replace('`','&#96;')


def _number(value,decimals=2,sign=True):
    if value is None: return '—'
    if isinstance(value,bool) or not isinstance(value,(int,float)): raise ValueError('número esperado')
    text=f'{abs(value):,.{decimals}f}'.replace(',','X').replace('.',',').replace('X','.')
    if round(value,decimals)==0: return text
    return ('+' if sign else '')+text if value>0 else '−'+text


def _exploration_body(content,name):
    problems=sorted(content['problemas'],key=lambda p:p['orden'])
    known={p['id'] for p in problems}
    ideas=content['ideas']
    if not problems or not ideas or any(i['problema'] not in known for i in ideas): raise ValueError('problemas')
    html='<p class="muted">'+_text(content['para_que_sirve'])+'</p><h3>Las dos estrategias del pipeline</h3><div class="exp-strategies">'
    for s in content['estrategias']:
        stages=', '.join(str(int(n)) for n in s['etapas'])
        html+=('<div class="exp-strategy"><h4>'+_text(s['nombre'])+'</h4><p>'+_text(s['resumen'])+'</p><details><summary>Cómo funciona</summary><p>'
               +_text(s['detalle'])+'</p><p class="muted">Etapas que la componen: '+stages+'</p></details></div>')
    html+='</div>'
    headers=['Etapa','Idea','Diferencia de ganancia (millones por mes)','Contra qué se compara','Decisión','Resumen']
    widths=['7%','19%','12%','19%','12%','31%']
    for p in problems:
        html+='<h3>'+_text(p['titulo'])+'</h3><p>'+_text(p['texto'])+'</p><div class="exp-tablewrap"><table class="exp-table"><colgroup>'
        html+=''.join('<col style="width:'+w+'">' for w in widths)+'</colgroup><thead><tr>'+''.join('<th>'+h+'</th>' for h in headers)+'</tr></thead><tbody>'
        for i in (i for i in ideas if i['problema']==p['id']):
            html+=('<tr><td>'+str(int(i['etapa']))+'</td><td>'+_text(i['titulo'])+'</td><td>'+_number(i['diferencia_M'])+'</td><td>'
                   +_text(i['contra'])+'</td><td>'+DECISIONS[i['decision']]+'</td><td>'+_text(i['resumen'])+'</td></tr>')
            more='<p><b>Cómo se midió:</b> '+_text(i['como_se_midio'])+'</p><p><b>Detalle:</b> '+_text(i['detalle'])+'</p>'
            numbers=[]
            if i['roto_M'] is not None or i['limpio_M'] is not None:
                numbers.append('escenario roto: '+_number(i['roto_M'])+' · escenario limpio: '+_number(i['limpio_M']))
            if i['ic95_M'] is not None:
                low,high=i['ic95_M']
                numbers.append('Intervalo del 95 %: de '+_number(low)+' a '+_number(high))
            if numbers: more+='<p><b>Millones por mes:</b> '+' · '.join(numbers)+'</p>'
            if i['otras_medidas']:
                more+='<p><b>Otras medidas:</b></p><ul>'+''.join('<li>'+_text(m['nombre'])+': '+_number(m['valor'],int(m['decimales']),False)+' '+_text(m['unidad'])+'</li>' for m in i['otras_medidas'])+'</ul>'
            verdicts=i['veredicto']
            if not isinstance(verdicts,list) or not verdicts: raise ValueError('veredicto')
            more+='<p><b>Veredicto:</b></p>'+''.join('<blockquote>'+_text(v)+'</blockquote>' for v in verdicts)
            html+='<tr class="exp-more"><td colspan="6"><details><summary>Cómo se midió, detalle y veredicto</summary>'+more+'</details></td></tr>'
        html+='</tbody></table></div>'
    html+='<details><summary>Términos usados</summary><dl class="exp-glossary">'+''.join(
        '<dt>'+_text(k)+'</dt><dd>'+_text(v)+'</dd>' for k,v in content['glosario'].items())+'</dl></details>'
    html+='<p class="muted">Fuente: '+_text(name)+' · actualizado '+_text(content['actualizado'])+'</p>'
    return html


def exploration_section(path):
    """La exploración (config/exploracion.json, etapa 28) en HTML fijo, o un aviso. Nunca falla."""
    try:
        name=Path(path).name
    except Exception:
        name='de la exploración'
    try:
        content=json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        reason='no se encontró el archivo '+name
    except (UnicodeDecodeError,ValueError):
        reason='el archivo '+name+' no es JSON válido'
    except Exception:
        reason='no se pudo leer el archivo '+name
    else:
        try:
            body=_exploration_body(content,name)
        except Exception:
            reason='al archivo '+name+' le falta un dato o tiene un formato inesperado'
        else:
            return EXPLORATION_START+'<section id="exploracion"><style>'+EXPLORATION_CSS+'</style>'+body+'</section>'+EXPLORATION_END
    return EXPLORATION_START+'<section id="exploracion"><p class="note">Exploración no disponible: '+escape(reason)+'.</p></section>'+EXPLORATION_END


def render(path,directory,*,month,official_strategy,elapsed_seconds=0,exploration=None):
    data=load_data(path,month,official_strategy)
    # Etapa 29: la exploración solo va en Mantenimiento; sin ruta, las páginas quedan como antes.
    exploration_html=None if exploration is None else exploration_section(exploration)
    if not data['rows']: raise ValueError('No hay entregas para el dashboard')
    encoded=json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    root=Path(directory);root.mkdir(parents=True,exist_ok=True);outputs={}
    for name,mode,title in [('negocio','business','Resultados de campañas'),('data_science','ds','Mantenimiento de Data Science'),('warnings','warnings','Detalle de warnings y errores')]:
        body='<div class="badge">Ensayo · política provisional MAIN 4.500 · resultado BAJA+2 con rezago t+2</div>'
        body+='<nav><a href="negocio.html">Negocio</a><a href="data_science.html">Data Science</a><a href="warnings.html">Warnings y errores</a></nav>'
        body+='<div class="controls"><label>Mes<select id="month" aria-label="Mes procesado"></select></label><label>Modelo<select id="model" aria-label="Modelo"></select></label></div><p id="status"></p><p id="treatment" class="note"></p><p class="muted">Los selectores filtran la vista; no cambian la estrategia oficial.</p>'
        body+='<div class="cards"><div class="card">Warnings de la corrida<strong id="warningCount"></strong></div><div class="card">Errores registrados<strong id="errorCount"></strong></div></div><p class="muted" id="warningCoverage"></p><p><a id="warningLink" href="warnings.html">Ver detalle de warnings y errores →</a></p>'
        if mode=='warnings':
            body+='<div class="controls"><label>Severidad<select id="severity"><option value="all">Warnings y errores</option><option value="WARNING">WARNING</option><option value="ERROR">ERROR</option></select></label><label>Buscar código, nodo o feature<input id="issueSearch" type="search" placeholder="Ej.: CONSTANT_COLUMN"></label></div><p id="issueCoverage" class="muted"></p><div class="tablewrap" id="warningDetails"></div><p>Se muestran los últimos controles registrados por mes, nodo y contrato. Los controles comunes se incluyen una sola vez. Los mensajes de stderr que nunca se registraron como controles no están incluidos; cero registros no garantiza ausencia de avisos de runtime.</p>'
        else:
            body+='<div class="cards">'+''.join(f'<div class="card">{label}<strong id="{key}"></strong></div>' for key,label in [('gain','Ganancia del mes'),('total','Ganancia acumulada'),('auc','AUC · BAJA+2'),('clients','Clientes'),('sends','Envíos')])+'</div><p id="coverage" class="muted"></p>'
            body+='<h2>Mes seleccionado · '+('comparación de modelos' if mode=='business' else 'calidad y contrato')+'</h2>'
            if mode=='business': body+='<div class="tablewrap" id="comparison"></div>'
            else:
                body+='<h2>Imputación</h2><div class="tablewrap" id="imputation"></div><div class="tablewrap" id="quality"></div><h2>Modelo en ejecución</h2><div class="tablewrap" id="contract"></div><h2>Alertas del mes y modelo</h2><div class="tablewrap" id="issues"></div><h2>Features con mayor proporción de faltantes</h2><div class="tablewrap" id="missing"></div><details><summary>Interpretación técnica de scores</summary><p>El score medio es el promedio de toda la población; el seleccionado promedia solo enviar=1. No representan ganancia ni probabilidades calibradas.</p><div class="tablewrap" id="technical"></div></details>'
            body+='<h2>Comparación histórica de modelos</h2><p>Los gráficos comparan los modelos hasta el mes seleccionado. Los meses sin etiquetas no se dibujan como cero. Cada acumulado suma solo los meses evaluados de ese modelo; los huecos siguen pendientes. Importes en pesos argentinos (M = millones).</p><h3>Detalle del modelo seleccionado</h3><div class="tablewrap" id="history"></div><div class="grid"><section><h2>Ganancia por mes</h2><div id="gainchart" class="chart"></div></section><section><h2>Ganancia acumulada</h2><div id="cumulativechart" class="chart"></div></section></div>'
            body+='<details><summary>Definiciones y decisiones pendientes</summary><p>Ganancia según MAIN: +$1.072.500 por BAJA+2 contactada; -$27.500 por otro contacto; no contactados aportan cero. AUC sobre todos los clientes, con BAJA+2 positiva y promedio de empates. El acumulado corresponde a un modelo y meses evaluados; no suma alternativas ni reintentos. Los meses sin t+2 completo quedan pendientes.</p><p>El nodo informa si aplicó imputación o conservó faltantes. Si falla Ridge, continúa el mismo MAIN sin imputar y registra un warning. Los scores no son probabilidades calibradas. BASE_EQ tiene procedencia de target/pesos pendiente de completar. Drift frente a entrenamiento requiere referencia versionada. No se envían mensajes desde el sistema.</p></details>'
        if mode=='ds' and exploration_html is not None: body+='<h2>Exploración</h2>'+exploration_html
        body+=f'<p class="muted">Actualizado UTC: {datetime.now(timezone.utc).isoformat()} · Tiempo del ensayo: {elapsed_seconds:.1f} s</p>'
        script=SCRIPT.replace('__PAYLOAD__',encoded).replace('__MODE__',mode)
        html='<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><style>'+CSS+'</style></head><body><main><h1>'+title+'</h1>'+body+'</main><script>'+script+'</script></body></html>'
        target=root/(name+'.html');target.write_text(html,encoding='utf-8');outputs[name]=dict(path=str(target),sha256=digest(target))
    return outputs
