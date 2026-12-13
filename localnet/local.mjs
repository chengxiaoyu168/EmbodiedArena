import {runTask,emptyTaskHandler,GenesisProvider,setup,ChopsticksProvider,BuildBlockMode} from '@acala-network/chopsticks-core'
import {ApiPromise,Keyring} from '@polkadot/api'
import {cryptoWaitReady} from '@polkadot/util-crypto'
import {compactAddLength,u8aToHex} from '@polkadot/util'
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {execFileSync} from 'node:child_process'
const digest=createHash('sha256').update(fs.readFileSync('subtensor.wasm')).digest('hex')
assert.equal(digest,'ba1a9fd86c8b373ea53cf09000c4d2fd33f0a062bdb7942900e0cca5a90e8ec1')
await cryptoWaitReady()
const ring=new Keyring({type:'sr25519'})
const [alice,owner,miner,val,second]=['Alice','Bob','Charlie','Dave','Eve'].map(n=>ring.addFromUri('//'+n))
const wasm='0x'+fs.readFileSync('subtensor.wasm').toString('hex')
async function call(name,arg){
 const r=await runTask({wasm,calls:[['GenesisBuilder_'+name,[arg]]],mockSignatureHost:false,allowUnresolvedImports:true,runtimeLogLevel:0},{...emptyTaskHandler,getStorage:async()=>undefined,getNextKey:async()=>undefined})
 if(!r.Call)throw Error(r.Error)
 return r.Call
}
const preset=Buffer.from((await call('get_preset','0x00')).result.slice(2),'hex').toString()
const spec=JSON.parse(preset.slice(preset.indexOf('{')))
spec.sudo.key=alice.address
spec.aura.authorities=[alice.address]
spec.balances.balances=[alice,owner,miner,val,second].map(k=>[k.address,1000000000000000])
spec.subtensorModule.startCallDelay=0
spec.subtensorModule.balancesIssuance=5000000000000000
const state=await call('build_state',u8aToHex(compactAddLength(Buffer.from(JSON.stringify(spec)))))
if(state.result!=='0x00')throw Error(Buffer.from(state.result.slice(2),'hex').toString())
const top={...Object.fromEntries(state.storageDiff.filter(x=>x[1])),'0x3a636f6465':wasm}
console.log('genesis',Object.keys(top).length)
const genesis=new GenesisProvider({id:'ea',name:'EA Local',properties:{ss58Format:42,tokenDecimals:9,tokenSymbol:'TAO'},genesis:{raw:{top}}})
const chain=await setup({genesis,allowUnresolvedImports:true,mockSignatureHost:false,buildBlockMode:BuildBlockMode.Manual})
const api=await ApiPromise.create({provider:new ChopsticksProvider(chain),noInitWarn:true,throwOnConnect:true})
const tx=api.tx.subtensorModule,q=api.query.subtensorModule
const admin=api.tx.adminUtils
const ledger=[]
async function read(item,...args){
 const at=await api.at(chain.head.hash)
 return (await at.query[item.section][item.method](...args)).toJSON()
}
async function send(key,call){
 const nonce=(await read(api.query.system.account,key.address)).nonce
 const signed=await call.signAsync(key,{nonce,era:0})
 await chain.newBlock({transactions:[signed.toHex()]})
 const events=await (await api.at(chain.head.hash)).query.system.events()
 const applied=events.filter(e=>e.phase.isApplyExtrinsic&&e.phase.asApplyExtrinsic.toNumber()>0)
 for(const {event} of applied){
   const err=event.method==='ExtrinsicFailed'?event.data[0]:event.method==='Sudid'&&event.data[0].isErr?event.data[0].asErr:null
   if(err)throw Error(err.isModule?api.registry.findMetaError(err.asModule).name:err.toString())
 }
 assert(applied.some(e=>e.event.method==='ExtrinsicSuccess'),'Missing success for '+call.method.method)
 const entry={height:chain.head.number,block:chain.head.hash,tx:signed.hash.toHex(),signer:key.address,
   call:call.method.method,events:applied.map(e=>e.event.method)}
 ledger.push(entry)
 console.log('EA |',entry.height,entry.call,entry.tx.slice(0,14))
}
const n=await read(q.totalNetworks)
await send(alice,tx.registerNetwork(owner.address))
assert.equal(await read(q.subnetOwner,n),alice.address)
assert.equal(await read(q.uids,n,owner.address),0)
const sudo=f=>send(alice,api.tx.sudo.sudo(f))
await send(alice,tx.startCall(n))
await sudo(admin.sudoSetCommitRevealWeightsEnabled(n,false))
await sudo(admin.sudoSetWeightsSetRateLimit(n,0))
await sudo(admin.sudoSetTempo(n,5))
for(const k of [miner,val,second])await send(k,tx.burnedRegister(n,k.address))
await send(val,tx.addStake(val.address,n,100000000000))
const v=await read(q.uids,n,val.address)
const ids=await Promise.all([miner,second].map(k=>read(q.uids,n,k.address)))
assert.equal(new Set([0,v,...ids]).size,4)
for(let i=0;i<18&&!(await read(q.validatorPermit,n))[v];i++)await chain.newBlock()
assert.equal((await read(q.validatorPermit,n))[v],true)
console.log('EA | Local NetUID',n,'miners',ids,'validator',v,'permit true')
const block={network:'chopsticks-local',genesis:genesis.blockHash,hash:chain.head.hash,height:chain.head.number}
const bindings=[miner,second].map((key,i)=>({netuid:n,miner:key.address,miner_uid:ids[i],
 validator:val.address,validator_uid:v,validator_permit:true}))
const raw=execFileSync('../.venv-testnet/bin/python',['evaluate.py'],{
 input:JSON.stringify({block,bindings}),encoding:'utf8',timeout:90000})
const proofs=raw.trim().split('\n').map(line=>JSON.parse(line))
assert.equal(proofs.length,2)
const scores=proofs.map((p,i)=>{
 assert.equal(p.context.miner,bindings[i].miner)
 assert.equal(p.context.block.hash,block.hash)
 assert.equal(p.result.trials.length,24)
 return p.result.score
})
assert.deepEqual(...proofs.map(p=>p.result.trials.map(t=>t.seed)))
const positive=scores.map(x=>Math.max(0,x))
assert(Math.max(...positive)>0)
const weights=positive.map(x=>Math.round(x*65535/Math.max(...positive)))
console.log('EA | scores',scores,'weights',weights)
await send(val,tx.setWeights(n,ids,weights,await read(q.weightsVersionKey,n)))
const actual=await read(q.weights,n,v)
console.log('EA | readback',actual)
assert(ledger.at(-1).events.includes('WeightsSet'))
assert.deepEqual(actual,ids.map((id,i)=>[id,weights[i]]))
const result={mode:'Chopsticks local only',spec:api.runtimeVersion.specVersion.toNumber(),digest,
 created:new Date().toISOString(),netuid:n,validator:v,permit:true,ids,scores,weights,actual,ledger,proofs}
fs.mkdirSync('../runs',{recursive:true})
fs.writeFileSync('../runs/localnet.json.tmp',JSON.stringify(result,null,2))
fs.renameSync('../runs/localnet.json.tmp','../runs/localnet.json')
console.log('EA | VERIFIED ../runs/localnet.json')
const engine=fs.readFileSync(fs.existsSync('../launch/arena/engine.js')?'../launch/arena/engine.js':'../arena/engine.js','utf8')
const page=fs.readFileSync('view.html','utf8').replace('__ENGINE__',()=>engine)
 .replace('__REPLAY__',()=>fs.readFileSync('../testnet/replay.js','utf8'))
 .replace('__DATA__',()=>JSON.stringify(result).replaceAll('<','\\u003c'))
fs.writeFileSync('../runs/localnet.html',page)
if(!process.argv.includes('--serve'))process.exit(0)
const {createServer}=await import('node:http')
createServer(async(req,res)=>{
 res.setHeader('Cache-Control','no-store')
 res.setHeader('X-Content-Type-Options','nosniff')
 if(req.method!=='GET'||req.headers.host!=='127.0.0.1:8765'){res.writeHead(403);return res.end()}
 if(req.url==='/'){res.setHeader('Content-Type','text/html; charset=utf-8');return res.end(page)}
 res.setHeader('Content-Type','application/json')
 if(req.url==='/receipt.json')return res.end(JSON.stringify(result))
 if(req.url==='/weights'){
  try{
   const weights=await read(q.weights,n,v)
   return res.end(JSON.stringify({head:chain.head.hash,number:chain.head.number,netuid:n,uid:v,weights}))
  }catch{res.writeHead(503);return res.end('{}')}
 }
 res.writeHead(404);res.end('{}')
}).listen(8765,'127.0.0.1',()=>console.log('EA | http://127.0.0.1:8765/  Ctrl+C to stop'))
