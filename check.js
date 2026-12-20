// Marks the adviser. It makes up 300 groups of 10 restaurants and counts how often "spend" really made money.
const e=require('./engine.js');
for(const weeks of [4,8,12,24])for(const source of ['orders','ratings']){
  const m=e.mark(300,weeks*7,source);
  console.log(`${weeks} weeks, ${source}: right ${Math.round(100*m.good/m.spend)} in 100. Said spend ${m.spend}, test first ${m.test}, keep it ${m.keep}.`)}
