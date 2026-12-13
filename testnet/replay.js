// Shared by the public proof viewer and local verifier. Uses the Sprint 01 engine.
async function replay(block, task, theta, engine, subtle) {
 if(!engine.tasks.includes(task)||!engine.valid(theta)||!/^0x[a-f0-9]{64}$/.test(block))throw Error('Invalid challenge')
 const trials=[]
 for(let i=0;i<24;i++){
  const bytes=new TextEncoder().encode('EA1/'+block+'/'+task+'/'+i)
  const seed=new DataView(await subtle.digest('SHA-256',bytes)).getUint32(0)
  const {result,steps}=engine.run(task,seed,theta)
  trials.push({seed,result,steps})
 }
 const count=r=>trials.filter(t=>t.result===r).length
 const success=count('success'),collision=count('collision'),timeout=count('timeout')
 const steps=trials.reduce((sum,t)=>sum+t.steps,0)
 return {success,collision,timeout,steps,score:success*10000-collision*1000-steps,trials}
}
