const fs=require('fs'),vm=require('vm'),path=require('path'),assert=require('assert');
class Element{
 constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.style={};this.value='';this.listeners={};this._text=''}
 append(...items){this.children.push(...items)}
 replaceChildren(...items){this.children=[...items];this._text=''}
 setAttribute(k,v){this.attrs[k]=String(v)}
 addEventListener(k,fn){this.listeners[k]=fn}
 set textContent(v){this._text=String(v);this.children=[]}
 get textContent(){return this._text+this.children.map(x=>x.textContent).join(' ')}
}
function load(file){
 const html=fs.readFileSync(file,'utf8'),elements={};
 for(const m of html.matchAll(/id="([^"]+)"/g))elements[m[1]]=new Element('div');
 if(elements.severity)elements.severity.value='all';
 const document={getElementById:id=>{assert(elements[id],'Missing DOM element '+id);return elements[id]},createElement:tag=>new Element(tag),createElementNS:(_,tag)=>new Element(tag)};
 const context=vm.createContext({document,URL,URLSearchParams,Intl,Date,location:{search:'',href:'http://localhost/'+path.basename(file)},window:{history:{replaceState(){}}},console});
 const script=[...html.matchAll(/<script(?: [^>]*)?>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const DATA='));assert(script,'Dashboard script missing');vm.runInContext(script,context);
 return {elements,context,run:code=>vm.runInContext(code,context)};
}
for(const page of ['negocio','data_science','warnings']){
 const ui=load(path.join(process.argv[2],page+'.html')),e=ui.elements;
 if(page!=='warnings'){
   const expected={main:[10,null,7],base:[-5,-5,null]};
   for(const s of JSON.parse(ui.run('JSON.stringify(comparisonSeries(202003,true))')))assert.deepStrictEqual(s.points.map(p=>p.value),expected[s.model]);
   assert(e.gainchart.children.length>0);assert(e.cumulativechart.children.length>0);
   assert.strictEqual(ui.run('comparisonSeries(202002,false)[0].points[1].value'),null);
 }
 const models=page==='warnings'?['all','main','base']:['main','base'];
 for(const month of [202001,202002,202003])for(const model of models){e.month.value=String(month);e.model.value=model;ui.run('render()');
   assert.strictEqual(e.warningCount.textContent,month===202003?'66':'0');assert.strictEqual(e.errorCount.textContent,month===202003?'1':'0');
 }
 if(page==='warnings'){
   e.month.value='202003';e.model.value='all';ui.run('render()');
   assert.strictEqual(e.warningDetails.children[0].children[1].children.length,67,'no 60-row truncation');
   e.model.value='main';ui.run('render()');assert.strictEqual(e.warningDetails.children[0].children[1].children.length,66);
   e.issueSearch.value='feature_64';ui.run('render()');assert.strictEqual(e.warningDetails.children[0].children[1].children.length,1);
   e.issueSearch.value='';e.severity.value='ERROR';e.model.value='all';ui.run('render()');assert.strictEqual(e.warningDetails.children[0].children[1].children.length,1);
 }
}
console.log('Charts: negative/zero/pending, cumulative per model; all selectors; warning counts/common scope/search/severity/full details OK');
