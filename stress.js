// Changes our assumptions one at a time, to see if the adviser still works.
const fs=require('fs');const src=fs.readFileSync('engine.js','utf8');
function load(f){const m={exports:{}};new Function('module',f(src))(m);return m.exports}
const cases={
 'as built':s=>s,
 'deal customers rate the same':s=>s.replace("rate*1.25","rate*1.0"),
 'same + X exactly right for each shop':s=>s.replace("rate*1.25","rate*1.0").replace("const rate=.06+r()*.07,log=[]","const rate=.1,log=[]"),
 'same + 2 in 10 customers rate (X=5)':s=>s.replace("rate*1.25","rate*1.0").replace("const rate=.06+r()*.07,log=[]","const rate=.2,log=[]").replace("PER_RATING=10","PER_RATING=5"),
 'ads half as strong':s=>s.replace("lump(1,.45)","lump(.5,.45)"),
 'sales much jumpier day to day':s=>s.replace("bell(r)*.1),r);\n        log.push({did","bell(r)*.3),r);\n        log.push({did")};
for(const[k,f]of Object.entries(cases)){const changed=f(src)!==src;const e=load(f);
 for(const s of['orders','ratings']){const m=e.mark(300,84,s,.75);console.log((k+(changed||k==='as built'?'':' !!NOT APPLIED')).padEnd(42),s.padEnd(8),`says spend ${(100*m.spend/m.n).toFixed(0)}%  right ${(100*m.good/m.spend).toFixed(0)}%  per100 ${m.perShop.toFixed(0)}  even ${m.even.toFixed(0)} perfect ${m.perfect.toFixed(0)}`)}}
const e=load(s=>s);for(const t of[.65,.75,.85,.9]){const m=e.mark(300,84,'orders',t);console.log('sure',t,`spend ${m.spend} right ${(100*m.good/m.spend).toFixed(0)}% per100 ${m.perShop.toFixed(1)} test ${m.test} keep ${m.keep}`)}
