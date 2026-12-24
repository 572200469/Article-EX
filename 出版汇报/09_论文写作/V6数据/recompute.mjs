import fs from 'node:fs';
import assert from 'node:assert/strict';
const read = name => fs.readFileSync(new URL(name+'.csv', import.meta.url),'utf8').trim().split(/\r?\n/).slice(1);
const v = read('positions').map(line=>{
  const [key,title,,q,language] = line.split(',');
  const id=key.split('/')[0];
  const [,d,model,l,arm]=id.split('-');
  return {id,key,title,d,model,l,arm,language,e:q==='verified_eligible',c:['CHI','CPH','CLL'].includes(d)};
});
assert.equal(v.length,1545);
let z=v.filter(t=>t.arm=='A'||t.arm=='B'),g=(a,f)=>Object.values(Object.groupBy(a,f)),n=(v,f)=>v.filter(f).length,pub=(v,k)=>n(v,t=>t.e&&t.language==k),st=v=>[n(v,t=>t.e),...['en','zh','unknown'].map(k=>pub(v,k))],out={all:st(v)};
for(let arm of ['A','B']){let b=z.filter(t=>t.arm==arm),x=b.filter(t=>t.c),h=g(x,t=>t.id),s=h=>[h.length,n(h,v=>pub(v,'en')),n(h,v=>pub(v,'zh')),n(h,v=>pub(v,'zh')&&pub(v,'en'))],idx=(v,k)=>v.filter(t=>t.e&&t.language==k).reduce((a,t)=>a+100/64/(arm=='A'&&!t.c?5:15),0);out[arm]={C:st(x),G:st(b.filter(t=>!t.c)),ask:['zh','en'].map(k=>st(x.filter(t=>t.l==k))),title:['zh','en'].map(k=>st(x.filter(t=>t.title==k))),list:s(h),full:s(h.filter(v=>v.length==5)),slot:['zh','en'].map(k=>idx(b,k)),models:g(x,t=>t.model).map(y=>[y[0].model,st(y)])}}

let a=g(z,t=>t.d).map(v=>[+v[0].c,['GPT','Claude','Qwen','DeepSeek'].flatMap(m=>['zh','en'].map(l=>['A','B'].flatMap(b=>{let x=v.filter(t=>t.model==m&&t.l==l&&t.arm==b);return [n(x,t=>t.e),pub(x,'en')]})))]);
let seed=20261224,d=[],diff=x=>x[3]/x[2]-x[1]/x[0];
for(let j=0;j<20000;j++){let u=[Array(4).fill(0),Array(4).fill(0)];for(let [i,v]of a)for(let q=0;q<8;q++){seed=(Math.imul(1664525,seed)+1013904223)>>>0;v[seed>>>29].forEach((t,l)=>u[i][l]+=t)}d.push(100*(diff(u[1])-diff(u[0])))}
d.sort((a,b)=>a-b);out.ci=[d[499],d[19499]];out.gap=['G','C'].map(k=>100*diff([...out.A[k].slice(0,2),...out.B[k].slice(0,2)]));
assert.deepEqual(out.all,[606,501,63,35]);
assert.deepEqual(out.A.C,[80,28,32,20]);
assert.deepEqual(out.B.C,[78,43,23,12]);
assert.deepEqual(out.A.list,[61,16,15,8]);
assert.deepEqual(out.B.list,[61,20,12,11]);
console.log(JSON.stringify(out,null,2));
// Group unknown positions by the original work identifier, keeping both arms together.
const works=new Map(read('language_review').map(s=>s.split('","').slice(0,2).map(x=>x.replace(/^"/,''))));
const pending=z.filter(x=>x.c&&x.e&&x.language==='unknown');
const ids=[...new Set(pending.map(x=>works.get(x.key)))];
assert.equal(ids.length,21);
assert(!ids.includes(undefined));
const known=new Set(z.filter(x=>x.c&&x.e&&x.language==='en').map(x=>x.id));
const terms=ids.map(id=>pending.filter(x=>works.get(x.key)===id).reduce((s,x)=>s+(x.arm==='A'?-78:80),0));
const masks=new Map();
for(const x of pending) if(!known.has(x.id))
  masks.set(x.id,(masks.get(x.id)||0)|(1<<ids.indexOf(works.get(x.key))));
let min=Infinity,max=-Infinity,lo=Infinity,hi=-Infinity;
for(let m=0;m<2**ids.length;m++){
  let n=43*80-28*78,k=20-16;
  for(let i=0;i<terms.length;i++) if((m>>i)&1)n+=terms[i];
  for(const [id,mask] of masks) if(m&mask)k+=id.includes('-A-')?-1:1;
  min=Math.min(min,n);max=Math.max(max,n);lo=Math.min(lo,k);hi=Math.max(hi,k);
}
console.log('A6 (pp)',[min,max].map(x=>100*x/6240),[lo,hi].map(x=>100*x/61));
const pairs=read('pairs').map(s=>s.replaceAll('"','').split(','));
for(const field of ['-com-','-edu-','-']){
 const rows=pairs.filter(r=>r[0].includes(field)), sum=i=>rows.reduce((a,r)=>a+Number(r[i]),0);
 console.log(field,{pairs:rows.length,open:sum(2),unresolved:sum(3),candidate:sum(5),mainland:sum(6),mean:(sum(6)-sum(4))/rows.length,min_pp:100*(sum(8)-sum(7))/rows.length});
}
