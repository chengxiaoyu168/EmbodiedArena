// EA Sprint 1: deterministic fixed-step planar controller, shared by browser and Worker.
const sprint = (()=>{
 const bounds=[[.5,8],[.2,5],[0,.12],[.02,.30],[0,3],[.3,2]]
 const presets=[[4,3,.065,.145,1.3,1.2],[6,2,0,.06,0,2],[2.427,4.448,.108,.084,1.282,1.764],[1.223,2.384,.115,.048,.972,1.593]]
 const tasks=['crossing','tote','dense']
 const valid=t=>Array.isArray(t)&&t.length===6&&bounds.every(([lo,hi],i)=>Number.isFinite(t[i])&&t[i]>=lo&&t[i]<=hi)
 const dt=.05
 function run(task,seed,theta,trace=false){
  let state=seed|0
  function random(){state=state+0x6D2B79F5|0;let t=Math.imul(state^state>>>15,1|state);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296}
  const [kp,kd,rep,rho,tan,max]=theta,rows=task==='dense'?4:2
  let x=.075,y=.29+random()*.42,vx=0,vy=0,gy=.29+random()*.42
  const objects=[],frames=[]
  for(let i=0;i<rows;i++){
   const a=.27+i*.45/(rows-1),b=.27+random()*.46
   if(task==='crossing')objects.push({a,b:.5,phase:random()*6.28,w:1.1+random()*1.6,r:.052})
   else for(let sign of [-1,1])objects.push({a,b:b+sign*(.13+.06*random()),phase:0,w:0,r:.066})
  }
  const end=(result,steps)=>({result,steps,frames,gy})
  for(let k=0;k<=220;k++){
   const dx=.925-x,dy=gy-y,dist=Math.hypot(dx,dy)
   let ax=dx*kp-vx*kd,ay=dy*kp-vy*kd,hit=false
   for(const o of objects){
    o.y=o.b+.31*Math.sin(o.phase+k*dt*o.w)
    let u=x-o.a,v=y-o.y,len=Math.hypot(u,v)+1e-9,c=len-o.r-.02
    if(c<=0)hit=true
    if(c<rho&&rep>0){
     u/=len;v/=len
     const mag=Math.min(6,rep*(1/Math.max(.001,c)-1/rho)),s=tan*Math.sign(-v*dx+u*dy+.3*dist)
     ax+=mag*u-s*v;ay+=mag*v+s*u
    }
   }
   if(trace)frames.push({x,y,objects:objects.map(o=>({...o}))})
   if(hit||x<.02||x>.98||y<.02||y>.98)return end('collision',k)
   if(dist<.04)return end('success',k)
   const scale=Math.min(1,max/(Math.hypot(ax,ay)+1e-9))
   vx+=dt*(ax*scale-.32*vx);vy+=dt*(ay*scale-.32*vy);x+=vx*dt;y+=vy*dt
  }
  return end('timeout',220)
 }
 function score(task,t){
  let success=0,collision=0,steps=0
  for(let i=1;i<=24;i++){
   const r=run(task,i,t)
   success+=+(r.result==='success');collision+=+(r.result==='collision');steps+=r.steps
  }
  return {success,collision,timeout:24-success-collision,steps,score:success*10000-collision*1000-steps}
 }
 function challenge(task,t,first){
  for(let seed=first;seed<first+96;seed++){
   if(run(task,seed,t).result==='success')continue
   for(const witness of presets)if(run(task,seed,witness).result==='success')return {seed,witness}
  }
  return null
 }
 return {run,score,challenge,valid,bounds,presets,tasks}
})()
