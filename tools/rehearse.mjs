// Timed cue rehearsal using the offline viewer's actual handlers, without browser/network.
import fs from 'node:fs';
import vm from 'node:vm';
import {execFileSync} from 'node:child_process';
import {setTimeout as wait} from 'node:timers/promises';
const html=fs.readFileSync('evidence/report.html','utf8');
const elements={},ctx={document:{getElementById:id=>elements[id]??={}}};
vm.runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1],ctx);
const cue=fs.readFileSync('docs/路演文案.md','utf8').split(/^## /m).slice(1,7).map(s=>s.split('\n\n')[1].trim())
const budget=[10,25,35,40,40,30], speed=Number(process.argv[2]||245);
let start=Date.now();
for(let i=0;i<6;i++){
 const before=Date.now();
 const seconds=cue[i].length*60/speed+[0,5,2,5,3,1][i]
 if(i===1){
  ctx.openTask(0)
  execFileSync('.venv/bin/python',['-c',`import imageio.v2 as io
r=io.get_reader('evidence/arena3d_crossing.mp4')
assert sum(1 for _ in r)>60
r.close()`])
 }
 if(i===3)for(const k of ['sybil_split','private_seeds','audit']){
   elements.attack.value=k;elements.attack.onchange()
   if(!elements.compare.innerHTML.includes('%'))throw Error(k)
 }
 if(i===4)for(let k=0;k<3;k++){
   ctx.openTask(k)
   if(!elements.view.innerHTML.includes(k===0?'释放':'退回'))throw Error('invalid decision')
 }
 console.log(i+1,seconds.toFixed(1),budget[i])
 await wait(Math.max(0,seconds*1000-(Date.now()-before)))
}
console.log('elapsed', (Date.now()-start)/1000)
