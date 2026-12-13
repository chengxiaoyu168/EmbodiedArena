async function competition(req,env,u){
 const json=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'no-store'}})
 const db=env.DB,task=u.searchParams.get('task')||'crossing'
 if(!sprint.tasks.includes(task))return json({error:'task'},400)
 const board=async()=>{
  const page=Math.min(100,Math.max(0,Number(u.searchParams.get('page'))|0))
  const rows=(await db.prepare('SELECT * FROM sprint1 WHERE task=? ORDER BY score DESC,id LIMIT 20 OFFSET ?').bind(task,page*20).all()).results
  const summary=await db.prepare('SELECT count(*) AS total,max(created) AS latest FROM sprint1 WHERE task=?').bind(task).first()
  return {version:'sprint1',task,page,...summary,rows:rows.map(r=>({...r,theta:JSON.parse(r.theta)}))}
 }
 if(req.method==='GET'&&u.pathname==='/api/board')return json(await board())
 if(req.method!=='POST'||!['/api/submit','/api/evaluate'].includes(u.pathname))return json({error:'route'},404)
 if((req.headers.has('Origin')&&req.headers.get('Origin')!==u.origin)||!req.headers.get('Content-Type')?.startsWith('application/json'))return json({error:'json'},403)
 if(+req.headers.get('Content-Length')>1024)return json({error:'size'},413)
 let data
 try{const raw=await req.text();if(raw.length>1024)throw Error();data=JSON.parse(raw)}catch{return json({error:'body'},400)}
 if(!sprint.valid(data?.theta)||Object.keys(data).some(k=>!['theta','publish'].includes(k)))return json({error:'theta'},400)
 const theta=data.theta.map(x=>Number(x.toFixed(3))),params=JSON.stringify(theta)
 const id=(await hash('sprint1/'+task+'/'+params)).slice(0,16)
 const result={task,id,theta,...sprint.score(task,theta)}
 if(u.pathname==='/api/evaluate')return json(result)
 if(data.publish!==true)return json({error:'publish'},400)
 const r=await db.prepare('INSERT OR IGNORE INTO sprint1(id,task,theta,success,collision,timeout,steps,score) SELECT ?,?,?,?,?,?,?,? WHERE (SELECT count(*) FROM sprint1 WHERE task=?)<2000').bind(id,task,params,result.success,result.collision,result.timeout,result.steps,result.score,task).run()
 if(!r.meta.changes&&!await db.prepare('SELECT id FROM sprint1 WHERE id=?').bind(id).first())return json({error:'full'},429)
 const rank=await db.prepare('SELECT count(*)+1 AS position FROM sprint1 WHERE task=? AND (score>? OR (score=? AND id<?))').bind(task,result.score,result.score,id).first()
 return json({...result,...rank,inserted:!!r.meta.changes})
}
