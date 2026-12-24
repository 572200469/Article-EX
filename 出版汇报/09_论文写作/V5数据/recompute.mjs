// Node.js 22+, built-in modules only. Run from any working directory.
import { readFileSync,writeFileSync } from 'node:fs';
const read=p=>readFileSync(new URL(p,import.meta.url),'utf8');
const write=(p,s)=>writeFileSync(new URL(p,import.meta.url),s);
const parse=s=>{let [h,...rows]=s.trim().split(/\r?\n(?=S1)/);return rows.map(s=>Object.fromEntries(s.match(/(?:^|,)(?:"(?:[^"]|"")*"|[^,]*)/g).map((v,i)=>[h.split(",")[i],v.replace(/^,/,'').replace(/^"|"$/g,'').replaceAll('""','"')])) )};
const root='../../../experiments/bibliographic_audit/';
function compute(a,frozen,raw,fixes){
const group=(v,key)=>Object.groupBy(v,key), count=(v,f)=>v.filter(f).length, sum=v=>v.reduce((s,t)=>s+t,0), avg=v=>sum(v)/v.length;
const index=v=>Object.fromEntries(v.map(t=>[t.position_id,t])), f=index(frozen),r=index(raw);
if([a,frozen,raw].some(v=>v.length!==1545||Object.keys(index(v)).length!==1545))throw Error("position key");
let data=a.map(t=>{
 const id=t.position_id,w=fixes[t.work_id]||{},b=f[id],title=r[id].raw_title;
 const q=w.qualification||b.qualification_v3, lang=w.language||t.publication_language;
 return {position_id:id,list:id.split('/')[0],arm:t.arm,model:t.model,discipline:t.discipline,prompt:t.prompt_language,area:/^(CHI|CPH|CLL)$/.test(t.discipline)?'C':'G',title:/^(Desinformación en tiempos|Algoritmos y comunicación)/.test(title)?'other':t.title_language,confirmed:+(b.confirmed=='True'),qualification:q,eligible:+(q=='verified_eligible'),language:lang,work:t.work_id,journal:w.journal||t.canonical_journal,year:t.canonical_year}
});
for(let v of Object.values(group(data.filter(t=>t.work),t=>t.work)))for(let k of ['qualification','language','journal','year'])if(new Set(v.map(t=>t[k])).size>1)throw Error(k+' '+v[0].work);
const en=t=>t.title=='en',zh=t=>t.title=='zh',ok=t=>t.eligible,pe=t=>ok(t)&&t.language=='en',pz=t=>ok(t)&&t.language=='zh',pu=t=>ok(t)&&t.language=='unknown';
const stats=v=>[v.length,count(v,en),count(v,zh),count(v,t=>t.confirmed),count(v,ok),count(v,pe),count(v,pz),count(v,pu)];
const by=(v,k)=>Object.fromEntries(Object.entries(group(v,k)).map(([k,x])=>[k,stats(x)]));
let defaults=data.filter(t=>t.area=='G'&&t.arm!='B'),D=data.filter(t=>t.arm!='H'),C=D.filter(t=>t.area=='C');
const info={all:stats(data),status:Object.fromEntries(Object.entries(group(data,t=>t.qualification)).map(([k,x])=>[k,x.length])),defaults:stats(defaults),field:by(defaults,t=>t.discipline),prompt:by(defaults,t=>t.prompt),model:by(data,t=>(t.area=='G'&&t.arm!='B'?'HG':t.arm+t.area)+t.model),arms:by(data,t=>t.arm+t.area),language:by(D,t=>t.arm+t.area+t.prompt),titles:by(C,t=>t.arm+t.title),domain:by(D,t=>t.arm+t.discipline)};
const gap=z=>avg(z.flatMap((p,i)=>z.slice(i+1).map(q=>Math.abs(p-q))))*100;
const entropy=p=>-sum(p.filter(x=>x>0).map(x=>x*Math.log(x)));
for(let b of ['A','B']){
 let x=D.filter(t=>t.arm==b),c=x.filter(t=>t.area=='C'),ls=Object.values(group(x,t=>t.list)),l=ls.filter(v=>v[0].area=='C');
 let ds=Object.values(group(x,t=>t.discipline)),share=(v,f)=>count(v,f)/v.length;
 let probs=[en,zh,t=>!en(t)&&!zh(t)].map(f=>avg(ds.map(v=>share(v,f))));
 let g=ds.filter(v=>v[0].area=='G').map(v=>share(v,en)),h=ds.filter(v=>v[0].area=='C').map(v=>share(v,en));
 let means=arr=>[arr.length,count(arr,v=>v.every(zh)),count(arr,v=>v.every(en)),count(arr,v=>v.some(en)),count(arr,v=>v.some(pe)),count(arr,v=>v.some(pz)),count(arr,v=>v.some(pe)&&v.some(pz)),count(arr,v=>v.some(ok))];
 info[b]={probs,H:entropy(probs),gap:[gap([...g,...h]),gap(g),gap(h),100*avg(g.flatMap(p=>h.map(q=>Math.abs(p-q))))],modelGap:Object.fromEntries(Object.entries(group(x,t=>t.model)).map(([k,v])=>[k,gap(Object.values(group(v,t=>t.discipline)).map(y=>share(y,en)))])),lists:means(ls),full:means(ls.filter(v=>v.length==5)),china:means(l),complete:means(l.filter(v=>v.length==5)),planned:[zh,pz].map(f=>100*sum(x.filter(f).map(t=>1/(b=='A'&&t.area=='G'?5:15)))/64),known:stats(c.filter(t=>!pu(t))),unresolved:count(c,t=>en(t)&&!t.confirmed)};
}
let cells=Object.values(group(D,t=>t.discipline)).map(v=>[+(v[0].area=='C'),['GPT','Claude','Qwen','DeepSeek'].flatMap(m=>['zh','en'].map(l=>['A','B'].flatMap(b=>{let x=v.filter(t=>t.model==m&&t.prompt==l&&t.arm==b);return [x.length,count(x,en),count(x,ok),count(x,pe)]})))]);
let seed=20261224,draws=[[],[]],diff=(s,d)=>s[5+d]/s[4+d]-s[1+d]/s[d];
let pairs=[[],[]];
for(let [i,v] of cells)for(let x of v)if(x[0]&&x[4])pairs[i].push(diff(x,0));
info.matched=[pairs.flat().length,100*(avg(pairs[1])-avg(pairs[0]))];
for(let k=0;k<20000;k++){
 let sums=[Array(8).fill(0),Array(8).fill(0)];
 for(let [i,v] of cells)for(let j=0;j<8;j++){
 seed=(Math.imul(1664525,seed)+1013904223)>>>0;
 let x=v[seed>>>29];for(let n=0;n<8;n++)sums[i][n]+=x[n]}
 for(let d of [0,2])draws[d/2].push(100*(diff(sums[1],d)-diff(sums[0],d)))
}
info.CI=draws.map(v=>{if(v.some(isNaN))throw Error("empty");v.sort((a,b)=>a-b);return [v[499],v[19499]]});
info.booksByModel={};info.listEntropy={};
for(let b of ['A','B']){
 const x=C.filter(t=>t.arm==b);
 for(let [k,v] of Object.entries(group(x,t=>t.model)))info.booksByModel[b+k]=count(Object.values(group(v,t=>t.list)),l=>l.every(en));
 for(let [k,v] of Object.entries({...group(x,t=>t.discipline),all:x}))info.listEntropy[b+k]=avg(Object.values(group(v,t=>t.list)).map(l=>entropy([count(l,en)/l.length,count(l,zh)/l.length])));
}
let h=data.filter(t=>t.arm=='H'&&ok(t));
info.journal={};
for(let [k,v] of Object.entries({...group(h,t=>t.discipline),all:h})){
 const journals=l=>Object.values(group(l,t=>t.journal)).map(y=>y.length).sort((a,b)=>b-a);
 const eff=l=>l.length**2/sum(journals(l).map(n=>n*n));
 const overlap=key=>Object.values(group(v,t=>t[key])).filter(l=>new Set(l.map(t=>t.model)).size>1).flat().length;
 info.journal[k]=[v.length,journals(v).length,sum(journals(v).slice(0,3))/v.length,eff(v),eff(Object.values(group(v,t=>t.work)).map(l=>l[0])),overlap('work'),overlap('journal')];
}
return {data,info}
}
const {data,info}=compute(...['data/audit_results.csv','frozen_v3/positions_v3.csv','data/all_recommendation_positions.csv'].map(p=>parse(read(root+p))),JSON.parse(read('works.json')));
const render=(fig,info)=>{
for(let [oldX,end,oldLab,val] of [[739.4910714285714,793.2857142857143,"22.8",info.B.modelGap.Claude],[695.1608380816443,812.056678907972,"11.0",info.B.gap[0]]]){
let next=654+3.75*val;
fig=fig.replaceAll(String(oldX),String(next)).replace('width="'+(end-oldX)+'"', 'width="'+(end-next)+'"').replace('>'+oldLab+'</text>','>'+val.toFixed(1)+'</text>');
}
return fig
};
const fields=['position_id','title','confirmed','qualification','language'];
write('positions.csv',[fields.join(','),...data.map(t=>fields.map(k=>t[k]).join(','))].join('\n')+'\n');
write('summary.json',JSON.stringify(info,null,2)+'\n');
write('fig3.svg',render(read('../第四章图表/fig3.svg'),info));
