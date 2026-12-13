import {Presentation,PresentationFile} from '@oai/artifact-tool';
import fs from 'node:fs/promises';
import sharp from 'sharp';
import {pathToFileURL} from 'node:url';
const [tmp,skill,py]=process.argv.slice(2);
const helper=f=>import(pathToFileURL(skill+'/container_tools/'+f+'.mjs'));
const {finalizePresentation,makeSpeakerNotesParagraphs}=await helper('artifact_tool_utils');
const {defineLayoutSlot,fillLayoutSlot}=await helper('native_layout_slots');
const font='PingFang SC',navy='#0D243D',blue='#1261A1',teal='#007A70',black='#15344F',gray='#475E73';
const p=Presentation.create({slideSize:{width:1280,height:720}});
const body=p.masters.add('Body'),layout=p.layouts.add('Review');
layout.setParentLayoutId(body.id);
const pos=(left,top,width,height)=>({left,top,width,height});
const style=(size,color,bold=false)=>({typeface:font,fontSize:size+'pt',color,bold,verticalAlignment:'middle',alignment:'left',autoFit:'none',wrap:'none',insets:{left:0,right:0,top:0,bottom:0}});
const title=defineLayoutSlot(layout,{name:'Title',type:'title',index:0,position:pos(70,46,1140,80),style:style(32,navy,true)});
const subtitles=defineLayoutSlot(layout,{name:'Subtitle',type:'subTitle',index:1,position:pos(72,132,1130,56),style:style(18,gray)});
const cue=(await fs.readFile('docs/路演文案.md','utf8')).split(/^## /m).slice(1,7).map(s=>s.trim().split('\n\n').slice(1));
const get=async name=>JSON.parse(await fs.readFile('evidence/'+name+'.json','utf8'));
const c=await get('crossing-42'),t=await get('tote-42'),d=await get('dense-42');
const pc=v=>(100*v).toFixed(1)+'%';
function text(s,value,position,size=20,color=black,bold=false,name='Body'){
 const a=s.shapes.add({name,geometry:'textbox',position,fill:'none',line:{fill:'none',style:'solid',width:0}});
 a.text=value;a.text.style=style(size,color,bold);return a
}
function notes(s,refs,extra){
 const i=p.slides.items.length-1;
 s.speakerNotes.text=makeSpeakerNotesParagraphs({cues:extra?[extra]:cue[i],sources:[refs]})
}
function slide(label,sub,src,extra){
 const s=p.slides.add({layoutId:layout.id});s.background.fill='#F7FAFC';
 fillLayoutSlot(s,title,label);fillLayoutSlot(s,subtitles,sub);
 text(s,'EmbodiedArena      /      Build a Subnet     '+String(p.slides.items.length).padStart(2,'0'),pos(72,652,700,30),11,gray);
 notes(s,src,extra);return s
}
function picture(s,buf,position){
 s.images.add({blob:buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.length),contentType:'image/png',fit:'contain',position})
}
function table(s,values,widths,top=225,h=275){
 const tab=s.tables.add({rows:values.length,columns:widths.length,left:72,top,width:1136,height:h,columnWidths:widths,values});
 tab.borders.assign({fill:'#DCE6EE',style:'solid',width:1})
 values.forEach((row,i)=>row.forEach((_,j)=>{
   const cell=tab.getCell(i,j);
   cell.fill=i?(i%2?'#FFFFFF':'#EBF2F7'):navy;
   cell.text.style={...style(17,i?black:'#FFFFFF',!i),alignment:j?'right':'left',insets:{left:14,right:14,top:6,bottom:6}};
 }))
}
let s=p.slides.add();s.background.fill='#050607';
const img=await fs.readFile('evidence/arena3d_crossing_mid.png');
const art=await sharp('docs/assets/cover.jpg').resize(1280,720,{fit:'cover'}).extract({left:510,top:0,width:770,height:720}).png().toBuffer()
picture(s,art,pos(510,0,770,720))
text(s,'EmbodiedArena',pos(54,73,440,70),31,'#BDF562',true);
const base='https://embodiedarena-amr.two13-7887.chatgpt.site',links=[]
function button(page,label,url,x,y,w,h=68){
 const a=text(page,label,pos(x,y,w,h),18,'#FFFFFF',true,'Link '+label)
 a.fill=teal;a.text.style={...style(18,'#FFFFFF',true),alignment:'center'}
 a.hyperlink={uri:url,isExternal:true}
 links.push({n:p.slides.items.length,label,url,x,y,w,h})
}
text(s,'发现问题的人，',pos(52,202,455,75),32,'#FFFFFF',true,'Title')
text(s,'解题的人，都有奖',pos(52,280,455,75),32,'#FFFFFF',true,'Title')
text(s,'仓储机器人任务悬赏与验收',pos(55,380,450,55),19,'#D2E3ED')
text(s,'成功一次，就敢让它上岗吗？',pos(55,465,448,55),18,'#BDF562',true)
text(s,'王轲逸    /    Build a Subnet',pos(55,605,450,50),16,'#C2D7E8')
notes(s,'docs/项目提案.md。封面为仓储机器人概念图。')
s=slide('穿过两台叉车，哪套算法值得上真机？','集成商把仓库需求写成一张悬赏工单，让不同团队按同一标准竞争。','evidence/crossing-42.json、evidence/arena3d_crossing_mid.png。')
picture(s,img,pos(72,202,1136,310))
text(s,'模拟悬赏  $12,000      送达率至少 70%      碰撞率不超过 15%',pos(72,528,1140,66),23,teal,true)
text(s,'谁来找出视频里没出现的问题？',pos(72,598,1120,38),16,gray)
s=slide('谁答题，谁挑错，谁来判分？','集成商定验收线，EmbodiedArena 统一测试规则。两类贡献都能获得模拟奖励。','sim/redteam.py、docs/激励机制.md。')
for(const [i,a,b] of [[0,'答题   /   策略矿工','提交一套走法，让机器人避开叉车、送到终点。'],[1,'挑错   /   红队矿工','找到冠军会撞车的场景，还要交出能通过的走法。'],[2,'判分   /   验证者','固定叉车轨迹，重跑两套策略，核对一败一胜。']]){
 text(s,a,pos(72,220+i*92,330,64),21,blue,true)
 text(s,b,pos(401,220+i*92,812,64),19)
}
text(s,'验证通过的难题进入下一轮，策略矿工再来挑战。',pos(72,527,1130,62),23,teal,true)
text(s,'有奖励，就有人想重复领。',pos(72,598,1120,38),16,gray)
s=slide('开十个账号交同一份答案，该拿十份奖吗？','先锁定策略再出题，减少背题。行为相近的策略分一份奖励，减少重复领奖。','evidence/crossing-42.json。攻击者在策略矿工毛收益中的份额。Arena 为独立教学题。')
table(s,[['叉车任务 · 六轮仿真','攻击者占策略矿工毛收益的比例'],['不按行为分组',pc(c.ablation.sybil_split.share)],['相似策略共享奖励',pc(c.on.share)]],[530,606],210,203)
text(s,'攻击者的份额降低约 21 个百分点。那怎样的难题值得奖励？',pos(72,435,1140,64),21,navy,true)
button(s,'演示 1   打开叉车难例  ↗',base+'/arena?task=crossing&lang=zh#arena',72,535,400)
text(s,'生成可解难例  →  播放见证解',pos(510,519,703,53),20,teal,true)
text(s,'同一场景 1002，原策略碰撞，换个走法就送达。',pos(510,575,710,48),16,gray)
s=slide('同样是冠军，为什么一笔支付、一笔退款？','每张工单先跑 60 次二维测试，再用 MuJoCo 做 30 次三维复核。两关都过才模拟付款。','evidence/crossing-42.json、tote-42.json。料箱二维碰撞率也超限。')
for (const [i,x] of [c,t].entries()){
 const left=72+586*i,r=x.reviews[x.on.winner].real3d,color=i?'#AF4228':teal
 text(s,i?'料箱搬运   /   Alice':'叉车通道   /   Bob',pos(left,211,550,47),21,navy,true)
 text(s,(x.on.settlement.released?'模拟支付  $':'模拟退款  $')+x.spec.bounty_usd.toLocaleString('en-US'),pos(left,266,550,77),32,color,true)
 text(s,'三维送达    '+Math.round(r.success*30)+'/30   ·   '+pc(r.success)+' ≥ 70%',pos(left,360,550,53),18)
 text(s,'三维碰撞    '+Math.round(r.collision*30)+'/30   ·   '+pc(r.collision)+(i?' > ':' ≤ ')+pc(x.spec.sla_collision),pos(left,418,550,53),18,color,true)
}
button(s,'演示 2   查看仿真回放  ↗',base+'/?lang=zh#arena',72,535,400)
text(s,'叉车通道  →  料箱搬运  →  模拟验收与结算',pos(510,520,710,52),18,teal,true)
text(s,'企业按验收结果付款。谁来持续提供新题和新解法？',pos(510,574,710,49),16,gray)
s=slide('谁愿意持续出题、解题？','我们希望用 Bittensor 吸引不同团队参与，让企业按验收结果购买合格方案。','docs/激励机制.md、localnet/receipt.json。本地运行时测试与商业假设分开。')
for(const [i,a,b] of [[0,'网络激励','奖励可复核的贡献，让出题和解题的团队持续参与。'],[1,'企业付费','交付锁定版本、失败样本和复测记录。订单仍为模拟。'],[2,'本地验证','两名策略矿工各跑 24 次，两笔权重回读一致。公共测试网只读。']]){
 text(s,a,pos(72,216+i*86,220,62),22,blue,true)
 text(s,b,pos(300,216+i*86,910,62),18)
}
text(s,'一个团队发现的失败，可以成为所有团队复测的考题。',pos(72,535,1140,75),23,teal,true)
s=slide('附录 A   五次叉车训练的对照结果','前三组重评同一批末轮策略，完整规则包含六轮训练，计算投入不同','docs/实验报告.md，E1 与 E2','解释累计贡献与末轮排序的差异。不要将不同组的收益差归因于单一机制。');
table(s,[['规则','两关通过','平均 3D 成功率','平均攻击份额'],['公开速度','0/5','0.00%','69.97%'],['隐藏安全','2/5','88.00%','54.06%'],['加波动惩罚','3/5','88.67%','49.52%'],['完整机制','3/5','90.67%','13.48%']],[310,200,335,291],204,314);
text(s,'另做等局数训练，加入难例后 3D 成功率平均增加 1.33 个百分点，最差下降 6.67 个百分点。',pos(72,553,1150,58),16,teal,true);
s=slide('附录 B   抽检能抓到多少伪造？','每批 64 条记录中伪造 8 条。每档进行 50 次抽查挑战','docs/实验报告.md，E3、E4 及 evidence/reconcile.json','完整分数可信是重建权重的前提。当前主赛程未启用权重重建。');
table(s,[['每批抽取','检出部分伪造','误判诚实记录'],['4 条','23/50','0/50'],['7 条','30/50','0/50'],['13 条','40/50','0/50']],[330,380,426]);
text(s,'20% 质押模型中，偏置权重仍可让联盟每轮平均多得 0.96 α。',pos(72,549,1136,60),19,teal,true);
const rec=JSON.parse(await fs.readFile('localnet/receipt.json','utf8'))
s=slide('附录 C   本地链读回的权重与提交值逐项相同','归档轮次使用本地子网 2，验证者 UID 2 在区块 14 提交权重。重启后题目会变','localnet/receipt.json，proofs、ledger、actual。权重按最高正分等比缩放到 65535 后取整。','此表展示归档快照。现场按屏幕读数。两位都是策略矿工，红队贡献另做仿真实验。开发账户在本地质押取得许可，不代表公网收益。')
table(s,[['策略矿工','送达次数','仿真得分','提交权重','读回权重'],...rec.ids.map((id,i)=>['UID '+id,rec.proofs[i].result.success+'/24',...[rec.scores[i],rec.weights[i],rec.actual[i][1]].map(x=>x.toLocaleString('en-US'))])],[210,200,246,240,240],217,245)
text(s,'Chopsticks 沙盒运行官方 Subtensor v501。演示缩短周期，关闭权重限频与提交揭示。',pos(72,496,1140,58),17,gray)
text(s,'演示验证本地写入和读取，尚未验证公网共识或实际奖励分配。',pos(72,563,1140,62),19,teal,true)
button(s,'查看本地链复核记录  ↗','https://github.com/chengxiaoyu168/EmbodiedArena/tree/main/localnet',761,634,445,58)
s=slide('附录 D   已有机器人子网，我们补哪一环？','从客户的验收条件出发，比较各自的切入点。三个项目没有已确认的合作关系。','https://lium.io/ 和 https://github.com/openroboto-ai/openroboto-subnet 及 docs/项目提案.md','已有项目也能评测。我们把企业验收线、可解难例和双向奖励放进同一张工单。')
table(s,[['项目','主要切入点','用户关心的问题'],['Lium','GPU 租赁','在哪里获得计算资源？'],['OpenRoboto','机器人策略微调与评测','模型在任务上表现如何？'],['EmbodiedArena','难例悬赏与工单验收','哪些失败可避免，能否交付？']],[280,380,476],209,285)
button(s,'Lium 官网  ↗','https://lium.io/',72,550,298,60)
button(s,'OpenRoboto 仓库  ↗','https://github.com/openroboto-ai/openroboto-subnet',401,550,400,60)
s=slide('附录 E   试点如何判断值不值得付费？','同一条通道、同一批任务、相同预算。比较原流程和新流程的漏检数、新增有效问题和调试工时。','docs/激励机制.md、evidence/crossing-42.json。','以下是通过验收的叉车模拟订单。红队从模拟贡献池获奖，企业悬赏不重复支付。协议份额未扣除成本。')
table(s,[['叉车模拟订单','合格策略','验证者','协议','保修准备金'],['分配比例','70%','15%','10%','5%'],['$12,000','$8,400','$1,800','$1,200','$600']],[263,219,217,190,247],219,211)
text(s,'红队从贡献池获奖。以上是模拟分配，尚无实际客户付款。',pos(72,459,1140,57),19,navy,true)
button(s,'申请仓库试点  ↗',base+'/#pilot',72,551,334,63)
text(s,'先复测脱敏场景，再决定是否安排真机对照。',pos(438,551,770,63),18,teal,true)
await fs.writeFile(tmp+'/links.json',JSON.stringify(links))
await fs.mkdir(tmp+'/out');
for(const [i,page] of p.slides.items.entries()){
 const image=await p.export({slide:page,format:'png',scale:1})
 await fs.writeFile(tmp+'/'+i+'.png',new Uint8Array(await image.arrayBuffer()))
}
const draft=tmp+'/draft.pptx';
await (await PresentationFile.exportPptx(p)).save(draft);
await finalizePresentation({workspaceDir:tmp,candidatePath:draft,finalPath:tmp+'/out/deck.pptx',pythonExecutable:py,explicitTotalSlideCount:11,
  integrityValidatorPath:skill+'/container_tools/inspect_presentation_package_integrity.py',
  layoutValidatorPath:skill+'/container_tools/inspect_presentation_layout_geometry.py',
  layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry',...[4,7,8,9,10,11].flatMap(n=>['--require-native-table-slide',String(n)])],
  requiredNativeTableOwnerSlides:[4,7,8,9,10,11],fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,
  receiptPath:tmp+'/validation.json'});
