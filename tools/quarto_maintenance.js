// Operational topology: docs/DAG_VIGENTE.md and workflow.process_month.
// A missing quality event is not evidence that a step succeeded.
let selectedDagNode=null;
const DAG_START=[['01','Recepción'],['02','Validación raw'],['03','Ingesta'],['03B','Imputación']];
const DAG_BRANCH=[['04','Features SQL'],['05','Validación matriz'],['06','Scoring']];
const DAG_END=[['07','Persistir scores'],['08','Estrategia de envío'],['EVAL','Evaluación t+2'],['09','CSV y reportes'],['PUB','Publicación']];
function nodeHas(record,id){
 return String(record.node||'').split(' / ').some(node=>node===id||node.startsWith(id+'_'));
}
function scopedRecords(records,month,model){
 return records.filter(r=>r.month===month&&(model==='all'||!r.strategy||r.strategy===model));
}
function selectedNodeIssues(month,model){
 const issues=scopedRecords(DATA.issues,month,model);
 if(!selectedDagNode)return issues;
 return issues.filter(r=>nodeHas(r,selectedDagNode.id)&&(!selectedDagNode.strategy||!r.strategy||r.strategy===selectedDagNode.strategy));
}
function nodeEvidence(id,strategy,month,model){
 const scope=strategy||model;
 const issues=scopedRecords(DATA.issues,month,scope).filter(r=>nodeHas(r,id));
 const events=scopedRecords(DATA.quality,month,scope).filter(r=>nodeHas(r,id));
 const counts=warningCounts(issues);
 const failed=counts.errors>0||events.some(r=>['ERROR','INVALID','FAILED','REJECTED'].includes(r.status));
 const warned=counts.warnings>0||events.some(r=>r.status==='VALID_WITH_WARNINGS');
 const known=events.length>0&&events.every(r=>['VALID','VALID_WITH_WARNINGS'].includes(r.status));
 return {issues,events,counts,state:failed?'error':warned?'warning':known?'valid':'unknown',
  label:failed?'Error':warned?'Con warnings':known?'Validado':'Sin registro'};
}
function renderDag(month,model){
 if(selectedDagNode&&selectedDagNode.strategy&&model!=='all'&&selectedDagNode.strategy!==model)selectedDagNode=null;
 const box=$('dag');box.replaceChildren();
 function chain(nodes,strategy){
  const chain=document.createElement('div');chain.className='dag-chain';
  nodes.forEach(([id,label],index)=>{
   if(index){const arrow=document.createElement('span');arrow.className='dag-arrow';arrow.textContent='→';arrow.setAttribute('aria-hidden','true');chain.append(arrow)}
   const evidence=nodeEvidence(id,strategy,month,model),button=document.createElement('button');
   button.type='button';button.className='dag-node dag-'+evidence.state;
   button.setAttribute('data-node',id);button.setAttribute('data-strategy',strategy||'');
   const active=!!selectedDagNode&&selectedDagNode.id===id&&selectedDagNode.strategy===strategy;
   button.setAttribute('aria-pressed',String(active));
   button.setAttribute('aria-label',id+' '+label+(strategy?' '+modelName(strategy):'')+': '+evidence.label+', '+evidence.counts.errors+' errores, '+evidence.counts.warnings+' warnings');
   button.title=evidence.issues.length?evidence.issues.slice(0,5).map(r=>r.severity+': '+r.code).join('\n'):evidence.label;
   for(const [klass,text]of [['dag-code',id],['dag-name',label],['dag-state',evidence.label],['dag-counts',evidence.state==='unknown'&&!evidence.issues.length?'Sin controles disponibles':evidence.counts.errors+' errores · '+evidence.counts.warnings+' warnings']]){
    const item=document.createElement('span');item.className=klass;item.textContent=text;button.append(item);
   }
   button.addEventListener('click',()=>{selectedDagNode=active?null:{id,strategy,label};render()});
   chain.append(button);
  });return chain;
 }
 box.append(chain(DAG_START,null));
 const fork=document.createElement('div');fork.className='dag-connector';fork.textContent='↓ Ramas por modelo';box.append(fork);
 const branches=document.createElement('div');branches.className='dag-branches';
 for(const strategy of DATA.models.filter(s=>model==='all'||s===model)){
  const lane=document.createElement('section');lane.className='dag-lane';
  const title=document.createElement('div');title.className='dag-lane-title';title.textContent=modelName(strategy);lane.append(title,chain(DAG_BRANCH,strategy));branches.append(lane);
 }
 box.append(branches);
 const merge=document.createElement('div');merge.className='dag-connector';merge.textContent='↓ Consolidación y entrega';box.append(merge,chain(DAG_END,null));
 $('dagSelection').textContent=selectedDagNode?'Nodo '+selectedDagNode.id+' · '+selectedDagNode.label+(selectedDagNode.strategy?' · '+modelName(selectedDagNode.strategy):''):'Todos los nodos';
 $('dagReset').hidden=!selectedDagNode;
}
function render(){
 const month=Number($('month').value),model=$('model').value;
 warningSummary(month);renderDag(month,model);renderWarningDetails(month,model);
 const matches=r=>r.month===month&&(model==='all'||!r.strategy||r.strategy===model);
 const rows=DATA.rows.filter(matches),quality=DATA.quality.filter(matches).filter(r=>!selectedDagNode||(nodeHas(r,selectedDagNode.id)&&(!selectedDagNode.strategy||!r.strategy||r.strategy===selectedDagNode.strategy)));
 $('status').textContent=monthName(month)+' · '+(model==='all'?'Todos los modelos':modelName(model));
 $('treatment').textContent='Controles registrados; no incluye stderr no persistido.';
 table('quality',['Modelo','Nodo','Estado','Segundos'],quality.map(r=>[r.strategy?modelName(r.strategy):'Común',r.node,r.status,r.seconds===null?'—':Number(r.seconds).toFixed(2)]));
 table('imputation',['Modelo','Aplicada','Fallback','Transform (s)','Nodo (s)'],DATA.imputation.filter(matches).map(r=>[r.strategy?modelName(r.strategy):'Común',r.applied?'Sí':'No',r.fallback?'Sí':'No',Number(r.transform_seconds).toFixed(3),Number(r.node_seconds).toFixed(3)]));
 table('contract',['Modelo','Release','Semántica','Manifest SHA256'],rows.map(r=>[modelName(r.strategy),r.release_id,r.score_semantics,r.manifest_sha256]));
 table('missing',['Modelo','Feature','Faltantes'],DATA.missing.filter(matches).map(r=>[modelName(r.strategy),r.column,(100*r.fraction).toFixed(2)+'%']));
 table('technical',['Modelo','Score medio','Score medio seleccionados'],rows.map(r=>[modelName(r.strategy),r.mean_score.toFixed(4),r.mean_selected_score===null?'—':r.mean_selected_score.toFixed(4)]));
 updateLocation(month,model);
}
$('dagReset').addEventListener('click',()=>{selectedDagNode=null;render()});
