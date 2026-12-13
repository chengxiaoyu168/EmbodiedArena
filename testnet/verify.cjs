const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm')
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8')
const base=fs.existsSync(path.join(__dirname,'../launch/arena/engine.js'))?'../launch/arena/':'../arena/'
const {sprint,replay}=vm.runInNewContext(read(base+'engine.js')+'\n'+read('replay.js')+'\n;({sprint,replay})',{TextEncoder})
const {hash,task,theta}=JSON.parse(fs.readFileSync(0,'utf8'))
replay(hash,task,theta,sprint,require('node:crypto').webcrypto.subtle).then(r=>console.log(JSON.stringify(r)))
