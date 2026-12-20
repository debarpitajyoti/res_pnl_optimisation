/* THE ₹100 ENGINE
   Part 1 makes up a small world of restaurants and rivals.
   Part 2 gives advice. It never looks at the hidden "truth" in Part 1.
   Part 3 checks the advice against that truth. */

/* ---------- small maths helpers ---------- */
function makeRandom(seed){let a=seed>>>0;return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
function bell(r){return Math.sqrt(-2*Math.log(1-r()))*Math.cos(2*Math.PI*r())}
function count(mean,r){ // a random whole number of orders around a mean
  if(mean<=0)return 0;if(mean>60)return Math.max(0,Math.round(mean+bell(r)*Math.sqrt(mean)));
  const L=Math.exp(-mean);let k=0,p=1;do{k++;p*=r()}while(p>L);return k-1}
function someOf(n,p,r){let k=0;for(let i=0;i<n;i++)if(r()<p)k++;return k}
function chanceBelow(z){const t=1/(1+.2316419*Math.abs(z)),d=.3989423*Math.exp(-z*z/2);const p=d*t*(.3193815+t*(-.3565638+t*(1.781478+t*(-1.821256+t*1.330274))));return z>0?1-p:p}
const mean=a=>a.reduce((s,x)=>s+x,0)/(a.length||1);

/* ---------- Part 1: the made-up world ---------- */
const APPS=['Swiggy','Zomato'];
const WEEK=[.86,.88,.92,.96,1.1,1.18,1.1]; // Monday to Sunday
// extra = true extra orders per ₹100 of ads. lift = true rise in orders while the offer runs.
const SHOPS=[
 {name:'Roti Sabzi Wala',food:'North Indian',area:'HSR',bill:240,left:40,base:[15,11],ads:150,offer:35,extra:[.7,1.75],lift:[.22,.35],rivals:['Thaliwala','Kulche Ghar Ke','Sardarji Lunch','Dal Chawal Dabba']},
 {name:'Steam Street Momos',food:'Momos',area:'HSR',bill:180,left:42,base:[18,20],ads:120,offer:25,extra:[1.1,.9],lift:[.72,.4],rivals:['Momo Mohalla','Dumpling Dost','Wonder Wok','Himalaya Bites']},
 {name:'Dosa Dabba',food:'South Indian',area:'BTM',bill:150,left:44,base:[22,16],ads:100,offer:20,extra:[.8,.6],lift:[.2,.15],rivals:['Idli Express','Benne Bros','Tiffin Katte','Podi Point']},
 {name:'Biryani Bhandara',food:'Biryani',area:'Koramangala',bill:320,left:37,base:[17,21],ads:250,offer:50,extra:[1.5,1.2],lift:[.4,.3],rivals:['Dum Darbar','Handi House','Biryani Baithak','Kebab Kothi']},
 {name:'Litti Lane',food:'Bihari',area:'BTM',bill:210,left:41,base:[0,9],ads:100,offer:30,extra:[0,1.5],lift:[0,.3],rivals:['Sattu Station','Purvanchal Plate','Thaliwala','Champaran Pot']},
 {name:'Kettle and Bun',food:'Cafe',area:'HSR',bill:260,left:45,base:[8,10],ads:120,offer:40,extra:[.5,.65],lift:[.25,.2],rivals:['Filter Adda','Toast Theory','Brew Gali','Maska Corner']},
 {name:'Tadka Ghar',food:'North Indian',area:'Bellandur',bill:340,left:36,base:[13,16],ads:200,offer:55,extra:[1.35,.6],lift:[.3,.25],rivals:['Punjab Plate','Dhaba Diaries','Butter Naan Co','Paratha Post']},
 {name:'Shawarma Stop',food:'Shawarma',area:'Koramangala',bill:190,left:40,base:[20,14],ads:120,offer:25,extra:[1.0,1.1],lift:[.3,.78],rivals:['Roll Republic','Grill Gali','Wrap Wala','Pita Point']},
 {name:'Thali Theory',food:'Gujarati thali',area:'HSR',bill:230,left:38,base:[10,12],ads:100,offer:30,extra:[.9,.8],lift:[.18,.22],rivals:['Thaliwala','Kathiyawad Kitchen','Farsan Factory','Rotli Room']},
 {name:'Wok Wali Gali',food:'Chinese',area:'Bellandur',bill:280,left:39,base:[16,13],ads:180,offer:45,extra:[1.6,1.0],lift:[.45,.3],rivals:['Noodle Nukkad','Chilli Chimney','Hakka House','Manchow Mart']}];
const USE=.6; // share of regular customers who also use the offer

function randomShops(seed){ // same shops, new hidden truth, to test the engine fairly
  const r=makeRandom(seed*7919+13);
  const lump=(mid,spread)=>mid*Math.exp(bell(r)*spread);
  return SHOPS.map(s=>({...s,base:s.base.map(b=>b?Math.max(5,lump(b,.25)):0),
    extra:s.base.map(b=>b?Math.min(3,lump(1,.45)):0),lift:s.base.map(b=>b?Math.min(1.1,lump(.34,.55)):0)}))}

function makeWorld(seed,days,shops){
  const r=makeRandom(seed);
  const mood=Array.from({length:days},()=>Math.exp(bell(r)*.1)); // rain, cricket, salary day
  return shops.map(s=>{
    const apps=APPS.map((app,p)=>{
      if(!s.base[p])return null;
      const rivals=s.rivals.map(name=>{
        const base=8+r()*22,rate=.06+r()*.07,cut=[20,30,40,50,60,80,100][Math.floor(r()*7)],lift=Math.max(.03,s.lift[p]*(.6+r()*.8)*cut/Math.max(30,s.offer)*.8);
        const log=[];let on=r()<.5,leftDays=3+Math.floor(r()*9);
        for(let d=0;d<days;d++){
          if(!leftDays--){on=!on;leftDays=3+Math.floor(r()*9)}
          const hiddenAds=on&&r()<.5?1.2:1; // rivals often buy ads too, and nobody outside can see it
          const o=count(base*WEEK[d%7]*mood[d]*(on?1+Math.min(.9,lift):1)*hiddenAds,r);
          log.push({offer:on?cut:0,ratings:someOf(o,rate,r)})}
        return{name,cut,stars:Math.round((3.7+r()*.9)*10)/10,log}});
      const rate=.06+r()*.07,log=[];
      for(let d=0;d<days;d++){
        const dice=r(),did=dice<.5?'none':dice<.75?'ads':'offer';
        const busy=rivals.filter(v=>v.log[d].offer).length/rivals.length;
        let m=s.base[p]*WEEK[d%7]*mood[d]*(1-.18*busy);
        if(did==='offer')m*=1+s.lift[p]*(1-.3*busy);
        if(did==='ads')m+=s.extra[p]*s.ads/100;
        const o=count(m*Math.exp(bell(r)*.1),r);
        log.push({did,busy,orders:o,ratings:someOf(o,did==='offer'?rate*1.25:rate,r)})}
      return{app,log,rivals}});
    return{shop:s,apps}})}

/* ---------- Part 2: the advice ---------- */
const PER_RATING=10; // "ratings × X": we guess 10 orders for every new rating
const CAREFUL=1.3; // our checks showed it was a little too sure of itself, so we widen every guess

function solve(A,b){ // solves a small set of equations, returns answer and inverse
  const n=b.length,M=A.map((row,i)=>[...row,...row.map((_,j)=>i===j?1:0)]);
  for(let i=0;i<n;i++){let p=i;for(let k=i;k<n;k++)if(Math.abs(M[k][i])>Math.abs(M[p][i]))p=k;[M[i],M[p]]=[M[p],M[i]];
    const q=M[i][i];M[i]=M[i].map(x=>x/q);for(let k=0;k<n;k++)if(k!==i){const f=M[k][i];M[k]=M[k].map((x,j)=>x-f*M[i][j])}}
  const inv=M.map(row=>row.slice(n));return{inv,ans:inv.map(row=>row.reduce((s,x,j)=>s+x*b[j],0))}}
function fit(X,y,noise,prior){ // blends what we expected (prior) with what the days show
  const n=prior.length,A=prior.map((p,i)=>prior.map((_,j)=>i===j?1/p[1]**2:0)),b=prior.map(p=>p[0]/p[1]**2);
  X.forEach((x,t)=>{for(let i=0;i<n;i++){b[i]+=x[i]*y[t]/noise;for(let j=0;j<n;j++)A[i][j]+=x[i]*x[j]/noise}});
  const{ans,inv}=solve(A,b);return{mid:ans,sd:inv.map((row,i)=>Math.sqrt(row[i]))}}

function advise(world,opt={}){
  const source=opt.source||'orders',sure=opt.sure||.75,days=world[0].apps.find(Boolean).log.length;
  const seen=x=>source==='orders'?x.orders:x.ratings*PER_RATING;
  const all=[];world.forEach(w=>w.apps.forEach(a=>{if(!a)return;all.push(a.log.map(seen));if(source!=='orders')a.rivals.forEach(v=>all.push(v.log.map(x=>x.ratings*PER_RATING)))}));
  // Step 1. What does a normal day look like? Busy weekdays, then busy or slow days for everyone.
  const total=Array.from({length:days},(_,d)=>all.reduce((s,y)=>s+y[d],0)),avg=mean(total);
  const week=[0,1,2,3,4,5,6].map(k=>mean(total.filter((_,d)=>d%7===k))/avg);
  const usual=total.map((x,d)=>week[d%7]*(1+.8*(x/(avg*week[d%7])-1)));
  const clue=a=>{ // what rivals' offers seem to do, from their ratings
    const parts=a.rivals.map(v=>{const g=on=>v.log.map((x,d)=>[x.ratings/usual[d],!!x.offer]).filter(x=>x[1]===on).map(x=>x[0]);
      const on=g(true),off=g(false),o=mean(off);if(!on.length||!off.length||!o)return{name:v.name,cut:v.cut,stars:v.stars,on:mean(on),off:o,rise:null};
      const rise=mean(on)/o-1,err=(1+rise)*Math.sqrt(1/Math.max(1,mean(on)*on.length)+1/(o*off.length));
      return{name:v.name,cut:v.cut,stars:v.stars,on:mean(on),off:o,rise,err}});
    let w=1/.2**2,s=.3*w;parts.forEach(q=>{if(q.rise===null)return;const k=1/(q.err**2+.25**2);w+=k;s+=k*q.rise});
    return{parts,lift:s/w}};
  const run=(w,a,p,adsGuess)=>{
    const s=w.shop,y=a.log.map(seen),m=mean(y)||1,c=clue(a);
    const X=a.log.map((x,d)=>[usual[d],usual[d]*x.busy,x.did==='ads'?1:0,x.did==='offer'?usual[d]:0]);
    const prior=[[m*.92,m*.5],[-.1*m,.12*m],[adsGuess*s.ads/100,.55*s.ads/100],[c.lift*m*.9,.28*m]];
    let noise=source==='orders'?m*1.2:m*PER_RATING*1.1;
    let f=fit(X,y,noise,prior);
    noise=Math.max(noise*.8,mean(X.map((x,t)=>(y[t]-x.reduce((q,v,i)=>q+v*f.mid[i],0))**2)));
    f=fit(X,y,noise,prior);return{f,c,m}};
  // Step 4 needs the average of similar shops, so look at everyone once first.
  const typical=APPS.map((_,p)=>{let w=1/.4**2,s=1*w;world.forEach(o=>{const a=o.apps[p];if(!a)return;const{f}=run({...o},a,p,1),x=f.mid[2]*100/o.shop.ads,e=f.sd[2]*100/o.shop.ads;const raw=1/(e*e+.45**2);w+=raw*.6;s+=raw*.6*x});return s/w});
  return world.map((w,i)=>{
    const s=w.shop,left=(opt.left&&opt.left[i]!=null?opt.left[i]:s.left),keep=s.bill*left/100,options=[],detail=[];
    w.apps.forEach((a,p)=>{if(!a)return;
      const{f,c}=run(w,a,p,typical[p]),busy=mean(a.log.map(x=>x.busy)),normal=Math.max(1,f.mid[0]+f.mid[1]*busy);
      detail.push({app:a.app,normal,clue:c});
      // Steps 2, 3 and 4: extra orders, what they leave, and how sure we are
      const k=100/s.ads,ex=f.mid[2]*k,es=f.sd[2]*k*CAREFUL;
      options.push({app:a.app,kind:'ads',name:a.app+' ads',extra:ex,gain:ex*keep-100,low:(ex-1.28*es)*keep-100,high:(ex+1.28*es)*keep-100,sure:chanceBelow((ex-100/keep)/es),perDay:f.mid[2],cost:s.ads,normal,need:100/keep});
      const e=f.mid[3],sd=f.sd[3]*CAREFUL,cost=q=>Math.max(1,s.offer*(USE*normal+Math.max(0,q))),g=q=>100*(Math.max(0,q)*keep/cost(q)-1),even=keep>s.offer?s.offer*USE*normal/(keep-s.offer):Infinity;
      options.push({app:a.app,kind:'offer',name:a.app+' offer',extra:100*Math.max(0,e)/cost(e),gain:g(e),low:g(e-1.28*sd),high:g(e+1.28*sd),sure:even===Infinity?0:chanceBelow((e-even)/sd),perDay:e,cost:cost(e),normal,need:even})});
    options.sort((x,y)=>y.gain-x.gain);
    // Step 5. Decide.
    const safe=options.filter(o=>o.gain>0&&o.sure>=sure),best=safe[0]||options[0];
    const call=safe.length?'spend':best.gain>0?'test':'keep';
    return{shop:s,keep,left,options,detail,best,call}})}

/* ---------- Part 3: mark the advice ---------- */
function truth(s,p,kind,left){const keep=s.bill*(left??s.left)/100;if(kind==='ads')return s.extra[p]*keep-100;
  const busy=.5,n=s.base[p]*(1-.18*busy),e=n*s.lift[p]*(1-.3*busy);return 100*(e*keep/(s.offer*(USE*n+e))-1)}
function mark(worlds,days,source,sure){
  let spend=0,good=0,keep=0,keepOk=0,test=0,n=0,sum=0,even=0,offer=0,perfect=0;
  for(let k=1;k<=worlds;k++){const shops=randomShops(k),w=makeWorld(k*31+5,days,shops);
    advise(w,{source,sure}).forEach((a,i)=>{const s=shops[i],t=[];s.base.forEach((b,p)=>{if(b)for(const kind of['ads','offer'])t.push({name:APPS[p]+' '+kind,kind,g:truth(s,p,kind)})});
      n++;const top=Math.max(0,...t.map(x=>x.g));perfect+=top;even+=mean(t.map(x=>x.g));offer+=mean(t.filter(x=>x.kind==='offer').map(x=>x.g));
      if(a.call==='spend'){spend++;const g=t.find(x=>x.name===a.best.name).g;sum+=g;if(g>0)good++}
      else if(a.call==='keep'){keep++;if(top<=10)keepOk++}else test++})}
  return{n,spend,good,keep,keepOk,test,perShop:sum/n,even:even/n,offer:offer/n,perfect:perfect/n}}
if(typeof module!=='undefined')module.exports={SHOPS,APPS,makeWorld,randomShops,advise,mark,truth};
