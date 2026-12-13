const $=id=>document.getElementById(id),q=new URLSearchParams(location.search),online=location.protocol.startsWith('http')&&!location.pathname.endsWith('.html')
const en=q.get('lang')==='en',tr=(a,b)=>en?b:a
const path=online?location.pathname.slice(1).replace(/\/$/,''):q.get('view')
const screenName=path==='leaderboard'?'board':path==='developers'?'docs':'arena'
const task=sprint.tasks.includes(q.get('task'))?q.get('task'):'crossing'
const names=tr(['叉车通道','料箱搬运','密集拣选'],['Crossing','Totes','Picking'])
const controls=tr(['目标增益','速度阻尼','排斥强度','感知范围','绕行强度','加速度限幅'],['Goal','Damping','Repulsion','Range','Bypass','Accel. cap'])
const keys=['kp','kd','k_rep','rho','k_tan','umax']
let theta=sprint.presets[0].slice(),seed=1
try{const v=JSON.parse(q.get('theta'));if(sprint.valid(v))theta=v.map(n=>+n.toFixed(3))}catch{}
if(/^[1-9]\d{0,5}$/.test(q.get('seed')))seed=+q.get('seed')
function url(view,which=task,params=theta,english=en){
 const search=new URLSearchParams({task:which,lang:english?'en':'zh',theta:JSON.stringify(params),seed})
 if(!online)search.set('view',view)
 return (online?'/'+view:'arena.html')+'?'+search
}
function links(){
 $('arenaLink').href=url('arena');$('leaderLink').href=$('openBoard').href=url('leaderboard');$('docsLink').href=url('developers')
 for(const [i,a] of [...$('tabs').children].entries())a.href=url(path||'arena',sprint.tasks[i])
}
if(en){document.documentElement.lang='en';document.querySelectorAll('[data-en]').forEach(e=>e.textContent=e.dataset.en)}
$('lang').textContent=tr('EN','中文');$('lang').onclick=()=>location.href=url(path||'arena',task,theta,!en)
$('networkLink').href=(online?'':'https://embodiedarena-amr.two13-7887.chatgpt.site')+'/network'+(en?'?lang=en':'')
$('home').href=(online?'/':'index.html')+(en?'?lang=en':'');$('legacy').href=$('home').href+'#board'
if(!online)$('sdk').href='embodiedarena.py'
for(const id of ['arena','board','docs'])$(id).hidden=screenName!==id
$({arena:'arenaLink',board:'leaderLink',docs:'docsLink'}[screenName]).className='on'
$('heading').textContent={arena:tr('策略竞技场','Policy Arena'),board:tr('公开排行榜','Leaderboard'),docs:tr('开发者指南','Developer guide')}[screenName]
$('intro').textContent={arena:tr('调整控制参数，观察平面动力学的 3D 演示。','Tune a controller and inspect planar dynamics in 3D.'),board:tr('服务端复算 · 按工况独立排名','Server-scored · One ranking per task'),docs:tr('Sprint 01 · 公开基准接口','Sprint 01 · Public benchmark API')}[screenName]
if(screenName!=='docs')sprint.tasks.forEach((name,i)=>{const a=document.createElement('a');a.textContent=names[i];a.className=name===task?'on':'';$('tabs').append(a)})
$('limits').textContent=keys.map((k,i)=>k.padEnd(8)+' ['+sprint.bounds[i].join(', ')+']  '+controls[i]).join('\n')
links()
function download(file,text){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:file.endsWith('csv')?'text/csv':'application/json'}));a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function board(){
 let page=0,version=0
 function table(id,rows,ref){
  const labels=['#',tr('策略','Policy'),tr('得分','Score'),tr('送达','Delivered'),tr('碰撞','Collisions'),tr('超时','Timeouts'),tr('步数','Steps'),'']
  $(id).innerHTML='<thead><tr>'+labels.map(l=>'<th>'+l+'</th>').join('')+'</tr></thead><tbody></tbody>'
  const tbody=$(id).querySelector('tbody')
  for(const [i,r] of rows.entries()){
   const row=tbody.insertRow()
   for(const value of [ref?'—':1+page*20+i,r.id,r.score,r.success+'/24',r.collision,r.timeout,r.steps])row.insertCell().textContent=value
   const a=document.createElement('a');a.href=url('arena',task,r.theta);a.className='lime';a.textContent=tr('载入复测','Replay');row.insertCell().append(a)
  }
 }
 table('refs',sprint.presets.map((p,i)=>({id:'REF-0'+(i+1),theta:p,...sprint.score(task,p)})),true)
 async function refresh(){
  const now=++version
  $('csv').disabled=$('prev').disabled=$('next').disabled=true
  if(!online){$('feed').textContent=tr('离线模式仅显示参考策略','Offline · reference policies only');return}
  try{
   const r=await fetch('/api/board?task='+task+'&page='+page)
   if(!r.ok)throw Error()
   const data=await r.json()
   if(now!==version)return
   table('entries',data.rows,false)
   $('feed').textContent=(data.total?data.total+tr(' 套已复算策略',' scored policies'):tr('尚无公开提交，欢迎提交第一套策略。','No submissions yet. Try the first run.'))+' · '+new Date().toLocaleTimeString()
   $('page').textContent=(1+page)+' / '+Math.max(1,Math.ceil(data.total/20))
   $('prev').disabled=!page;$('next').disabled=(page+1)*20>=data.total
   $('csv').disabled=!data.rows.length
   $('csv').onclick=()=>download(task+'-'+page+'.csv',['id,score,success,collision,timeout,steps,'+keys.join(','),...data.rows.map(x=>['policy_'+x.id,x.score,x.success,x.collision,x.timeout,x.steps,...x.theta].join(','))].join('\r\n'))
  }catch{if(now===version)$('feed').textContent=tr('无法刷新，显示内容可能已过期。','Refresh unavailable. Results may be stale.')}
 }
 $('prev').onclick=()=>{page--;refresh()};$('next').onclick=()=>{page++;refresh()};$('refresh').onclick=refresh
 refresh();if(online)setInterval(()=>{if(!document.hidden)refresh()},30000)
}
if(screenName==='board')board()
if(screenName==='arena')arena()
function arena(){
 let trial,frame=0,playing=true,rate=1,angle=-.52,overhead=false,drag,example=null,usingWitness=false,start=1001,revision=0
 const canvas=$('world'),ctx=canvas.getContext('2d')
 $('sceneName').textContent=names[sprint.tasks.indexOf(task)]+' / 3D'
 $('seed').value=seed
 function redraw(){
  const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(2,devicePixelRatio||1)
  if(!w||!h)return
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr)}
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h)
  const tilt=overhead?1:.57,rot=overhead?0:angle,c=Math.cos(rot),s=Math.sin(rot)
  const scale=Math.min(w*.93,h*.91/tilt)/(Math.abs(c)+Math.abs(s))
  function project(x,y,z=0){return [w/2+((x-.5)*c-(y-.5)*s)*scale,h*.53+(((x-.5)*s+(y-.5)*c)*tilt-z*Math.sqrt(1-tilt*tilt))*scale]}
  function path(pts,fill,stroke,width=1){
   ctx.beginPath();pts.forEach(([x,y,z],i)=>ctx[i?'lineTo':'moveTo'](...project(x,y,z)))
   if(fill){ctx.closePath();ctx.fillStyle=fill;ctx.fill()}
   if(stroke){ctx.lineWidth=width;ctx.strokeStyle=stroke;ctx.stroke()}
  }
  function ring(x,y,r,color,line){const [a,b]=project(x,y);ctx.beginPath();ctx.ellipse(a,b,r*scale,r*scale*tilt,0,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();if(line){ctx.strokeStyle=line;ctx.lineWidth=1.5;ctx.stroke()}}
  function box(x,y,r,l,z,height,palette){
   const base=[[-r,-l],[r,-l],[r,l],[-r,l]].map(([u,v])=>[x+u,y+v,z])
   const top=base.map(([a,b])=>[a,b,z+height])
   const sides=base.map((p,i)=>[p,base[(i+1)%4],top[(i+1)%4],top[i]])
   sides.sort((a,b)=>project(...a[0])[1]+project(...a[1])[1]-project(...b[0])[1]-project(...b[1])[1])
   for(const face of sides)path(face,face[0][0]===face[1][0]?palette[1]:palette[2],'#111a1b',.65)
   path(top,palette[0],'#121919',.7)
  }
  const floor=[[0,0],[1,0],[1,1],[0,1]]
  path(floor,'#223033','#678281')
  for(let i=1;i<20;i++){let a=i/20;path([[a,0],[a,1]],null,'#344447',.7);path([[0,a],[1,a]],null,'#344447',.7)}
  if(task==='crossing')for(const x of [.27,.72]){path([[x-.067,0],[x+.067,0],[x+.067,1],[x-.067,1]],'#ffae4d12');ctx.setLineDash([6,6]);path([[x,0],[x,1]],null,'#ce975e88');ctx.setLineDash([])}
  ring(.925,trial.gy,.049,'#aaff3322','#b8f94c');ring(.925,trial.gy,.015,'#c3fb46')
  const n=Math.floor(frame),p=trial.frames[n]
  if(n)path(trial.frames.slice(0,n+1).map(v=>[v.x,v.y]),null,'#bafa47',2.6)
  const metal=['#9fb6c6','#526877','#364651'],gold=['#ffbd61','#bb5d11','#e28127'],rubber=['#37454a','#121b20','#213032'],lime=['#c4fc49','#79a51f','#95c725']
  const solids=p.objects.map(o=>({x:o.a,y:o.y,r:o.r}));solids.push({x:p.x,y:p.y,r:.02,robot:true})
  solids.sort((a,b)=>project(a.x,a.y)[1]-project(b.x,b.y)[1])
  for(const {x,y,r,robot} of solids){
   ring(x,y,r,'#0006',robot?'#c3fb46':'#ffac57')
   if(robot){
    box(x,y,.022,.019,.004,.014,rubber);box(x,y,.021,.018,.018,.012,lime);box(x,y,.014,.013,.03,.007,metal)
    if(n===trial.steps&&trial.result==='collision')ring(x,y,.046,'#ff533540','#ff6537')
   }else if(task==='crossing'){
    box(x,y,.034,.04,0,.028,rubber);box(x,y,.033,.038,.028,.032,gold);box(x,y,.028,.018,.06,.034,rubber);box(x,y,.03,.021,.094,.008,gold)
    for(const a of [-1,1])box(x+a*.021,y-.04,.004,.005,.01,.09,metal)
   }else{
    for(const a of [-1,1])for(const b of [-1,1])box(x+a*.039,y+b*.039,.004,.004,0,.117,metal)
    for(const z of [0,.055,.11]){box(x,y,.045,.045,z,.006,metal);box(x,y,.034,.031,z+.006,.037,gold)}
   }
  }
 }
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=e.clientX}
 canvas.onpointermove=e=>{if(drag!=null){angle+=(e.clientX-drag)/125;drag=e.clientX;overhead=false;update()}}
 canvas.onlostpointercapture=canvas.onpointerup=()=>drag=null
 const resultLabel=r=>({success:tr('送达','Delivered'),collision:tr('碰撞','Collision'),timeout:tr('超时','Timeout')})[r]
 function update(){
  $('play').textContent=playing?tr('暂停','Pause'):frame>=trial.steps?tr('重播','Replay'):tr('播放','Play')
  $('time').textContent=(frame*.05).toFixed(2)+' s';$('seek').value=Math.floor(frame)
  $('status').textContent=frame===trial.steps?resultLabel(trial.result):'SEED '+seed
  $('status').className='mono '+(frame===trial.steps&&trial.result!=='success'?'bad':'lime')
  $('view').textContent=overhead?tr('立体','Orbit'):tr('俯视','Top view');redraw()
 }
 function play(){trial=sprint.run(task,seed,usingWitness?example.witness:theta,true);frame=0;playing=true;$('seek').max=trial.steps;update();links()}
 function clearCase(){example=null;usingWitness=false;$('saveCase').hidden=$('witness').hidden=true;$('redinfo').textContent=''}
 function change(){
  revision++;clearCase();$('consent').checked=false;$('post').disabled=true;$('message').textContent=''
  const score=sprint.score(task,theta)
  $('stats').innerHTML=[['success',tr('送达','Delivered')],['collision',tr('碰撞','Hits')],['timeout',tr('超时','Timeout')],['score',tr('得分','Score')]].map(([k,v])=>'<span>'+v+'<b>'+score[k]+'</b></span>').join('')
  theta.forEach((v,i)=>{$('v'+i).value=v;$('o'+i).textContent=v});play()
 }
 controls.forEach((label,i)=>{
  const row=document.createElement('label')
  row.innerHTML='<span>'+label+'</span><input type="range" id="v'+i+'" step=".001" min="'+sprint.bounds[i][0]+'" max="'+sprint.bounds[i][1]+'"><output id="o'+i+'"></output>'
  $('params').append(row);$('v'+i).oninput=e=>{theta[i]=+e.target.value;change()}
 })
 $('play').onclick=()=>{if(frame===trial.steps)frame=0;playing=!playing;update()}
 $('view').onclick=()=>{overhead=!overhead;update()}
 $('speed').onclick=()=>{rate=rate===2 ? .5 : rate*2;$('speed').textContent=rate+'×'}
 $('seek').oninput=e=>{playing=false;frame=+e.target.value;update()}
 $('seed').onchange=e=>{if(!e.target.checkValidity()||!e.target.value){e.target.value=seed;return}seed=+e.target.value;clearCase();play()}
 $('reset').onclick=()=>{theta=sprint.presets[0].slice();seed=1;$('seed').value=seed;start=1001;change()}
 $('export').onclick=()=>download('policy.json',JSON.stringify({theta}))
 $('load').onchange=async e=>{
  const file=e.target.files[0];if(!file)return
  try{if(file.size>1024)throw Error();const data=JSON.parse(await file.text());if(!sprint.valid(data.theta)||Object.keys(data).length!==1)throw Error();theta=data.theta.map(x=>+x.toFixed(3));change();$('error').textContent=''}
  catch{$('error').textContent=tr('请按开发者指南检查 JSON、参数范围与 1 KB 限制。','Check JSON, parameter limits and 1 KB size.')}finally{e.target.value=''}
 }
 $('generate').onclick=()=>{
  clearCase();example=sprint.challenge(task,theta,start);start=start>999700?1001:start+96
  if(!example){$('redinfo').textContent=tr('本批未找到可解难例，可换下一批。','No verified case. Try another batch.');return}
  seed=example.seed;$('seed').value=seed;play();$('witness').hidden=$('saveCase').hidden=false;$('witness').textContent=tr('播放见证解','Play witness')
  $('redinfo').textContent='Seed '+seed+' · '+tr('原策略','Original')+' '+resultLabel(trial.result)+' / '+tr('见证策略送达。切换回放不会改变提交参数。','Witness delivered. Replay does not change submission parameters.')
 }
 $('witness').onclick=()=>{usingWitness=!usingWitness;$('witness').textContent=usingWitness?tr('回看原策略','Play original'):tr('播放见证解','Play witness');play()}
 $('saveCase').onclick=()=>download('case-'+seed+'.json',JSON.stringify({version:'sprint1',task,theta,...example},null,2))
 $('consent').onchange=()=>{$('post').disabled=!$('consent').checked||!online}
 if(!online){$('consent').disabled=true;$('post').textContent=tr('离线模式仅支持试算','Offline mode · preview only')}
 $('verify').hidden=!online
 $('verify').onclick=async()=>{
  const token=revision
  $('verify').disabled=true;$('message').textContent=tr('复算中…','Scoring…')
  try{
   const r=await fetch('/api/evaluate?task='+task,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({theta})})
   if(!r.ok)throw Error()
   const data=await r.json()
   if(token!==revision)return
   const match=data.score===sprint.score(task,theta).score
   $('message').textContent=tr('服务端得分 ','Server score ')+data.score+(match?tr(' · 与本地一致，未上榜',' · local match, unpublished'):tr(' · 与本地不一致，未上榜',' · local mismatch, unpublished'))
  }catch{if(token===revision)$('message').textContent=tr('复算失败，请重试。','Server unavailable. Retry.')}
  finally{$('verify').disabled=false}
 }
 $('post').onclick=async()=>{
  if(!online||!$('consent').checked)return
  const token=++revision;$('verify').disabled=true;$('post').disabled=true;$('consent').disabled=true;$('message').textContent=tr('复算中…','Scoring…')
  try{
   const r=await fetch('/api/submit?task='+task,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({theta,publish:true})})
   if(!r.ok)throw Error()
   const data=await r.json()
   $('message').textContent=(token===revision?'':tr('上一次策略 · ','Previous policy · '))+(data.inserted?tr('已收录','Published'):tr('已在榜','Already listed'))+' · #'+data.position+' · '+data.score+' · '+data.id
  }catch{$('message').textContent=tr('未确认提交。请刷新榜单或重试，相同参数自动去重。','Unconfirmed. Check the board or retry. Same policies are deduplicated.')}
  finally{$('verify').disabled=false;$('consent').disabled=false;$('consent').checked=false;$('post').disabled=true}
 }
 change()
 let last=performance.now()
 function tick(now){if(playing){frame=Math.min(trial.steps,frame+Math.max(0,Math.min(100,now-last))*rate/50);if(frame===trial.steps)playing=false;update()}last=now;requestAnimationFrame(tick)}
 window.addEventListener('resize',redraw);requestAnimationFrame(tick)
}
