const fs=require('fs'),vm=require('vm'),assert=require('assert');
class Element{
 constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.style={};this.value='';this.listeners={};this._text=''}
 append(...items){this.children.push(...items)}
 replaceChildren(...items){this.children=[...items];this._text=''}
 setAttribute(k,v){this.attrs[k]=String(v)}
 addEventListener(k,fn){this.listeners[k]=fn}
 set textContent(v){this._text=String(v);this.children=[]}
 get textContent(){return this._text+this.children.map(x=>x.textContent).join(' ')}
}
const html=fs.readFileSync(process.argv[2],'utf8'),elements={};
for(const m of html.matchAll(/id="([^"]+)"/g))elements[m[1]]=new Element('div');
elements.severity.value='all';let ready,loaded=false;
const document={addEventListener:(event,fn)=>{assert.strictEqual(event,'DOMContentLoaded');ready=fn},getElementById:id=>{assert(loaded,'early DOM access');assert(elements[id],'missing '+id);return elements[id]},createElement:tag=>new Element(tag),createElementNS:(_,tag)=>new Element(tag)};
const script=[...html.matchAll(/<script(?: [^>]*)?>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const DATA='));
vm.runInNewContext(script,{document,URL,URLSearchParams,Intl,Date,location:{search:'',href:'http://localhost/data_science.html'},window:{history:{replaceState(){}}},console});
assert(ready);loaded=true;ready();
function descendants(e){return [e,...e.children.flatMap(descendants)]}
function node(id,strategy=''){const found=descendants(elements.dag).find(e=>e.attrs['data-node']===id&&e.attrs['data-strategy']===strategy);assert(found,`node ${id} ${strategy}`);return found}
const rows=()=>elements.warningDetails.children[0].children[1].children;
assert.strictEqual(elements.model.value,'all');
assert(node('01').className.includes('unknown'),'unobserved step must stay gray');
assert(node('07').className.includes('valid'));
assert(node('06','base').className.includes('error'),'error outranks successful event');
assert(node('05','main').className.includes('warning'));
assert(node('06','main').className.includes('warning'),'shared issue appears on both nodes');
const total=rows().length;
node('05','main').listeners.click();assert.strictEqual(rows().length,66);assert(elements.dagSelection.textContent.includes('05'));
node('06','main').listeners.click();assert.strictEqual(rows().length,66);
elements.dagReset.listeners.click();assert.strictEqual(rows().length,total,'shared alert not duplicated');
node('06','base').listeners.click();elements.severity.value='ERROR';elements.severity.listeners.change();assert.strictEqual(rows().length,1);
elements.model.value='main';elements.model.listeners.change();assert.strictEqual(rows().length,0,'model filter excludes other branch errors');
assert.strictEqual(elements.dagReset.hidden,true,'changing model resets incompatible selection');
elements.severity.value='all';elements.month.value='202001';elements.month.listeners.change();
assert(node('07').className.includes('unknown'),'no carry-over of prior month status');
assert.strictEqual(rows().length,0);
console.log('DAG: missing evidence, error precedence, shared alerts, node selection, reset, month/model/severity filters OK');
