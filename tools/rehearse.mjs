// Deterministic rehearsal estimate. No claim about human speaking time.
import fs from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'
const read = f=>fs.readFileSync(f,'utf8')
const html=read(fs.existsSync('Sprint01/arena.html')?'Sprint01/arena.html':'arena/arena.html')
const src=html.slice(html.indexOf('const sprint ='),html.indexOf('})()',html.indexOf('const sprint ='))+4)
const s=vm.runInNewContext(src+';sprint')
const t=s.presets[0], {seed,witness}=s.challenge('crossing',t,1001)
const results=[t,witness].map(p=>s.run('crossing',seed,p).result)
assert.equal(seed,1002)
assert.deepEqual(results,['collision','success'])
const d=JSON.parse(read('localnet/receipt.json'))
assert.deepEqual(d.actual,d.ids.map((id,i)=>[id,d.weights[i]]))
assert.deepEqual(d.proofs.map(x=>x.result.trials.length),[24,24])
console.log(seed,results,d.actual)
const cues=read('docs/路演文案.md').split(/^## /m).slice(1,7).map(s=>s.trim().split(/\n\n/).slice(1).filter(p=>!p.startsWith('[')).join(''))
for(const speed of process.argv[2]?[Number(process.argv[2])]:[230,245]){
 const times=cues.map((p,i)=>p.length*60/speed+[2,1,2,17,15,1][i])
 const seconds=times.reduce((a,b)=>a+b)
 console.log({speed,seconds:seconds.toFixed(1),pageSeconds:times.map(v=>+v.toFixed(1))})
 assert(seconds<=175 && times.every((n,i)=>n<=[15,20,25,55,45,15][i]))
}
