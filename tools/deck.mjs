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
const cue=(await fs.readFile('docs/路演文案.md','utf8')).split(/^## /m).slice(1,7).map(s=>s.split('\n\n')[1].trim());
const get=async name=>JSON.parse(await fs.readFile('evidence/'+name+'.json','utf8'));
const c=await get('crossing-42'),t=await get('tote-42'),d=await get('dense-42');
const pc=v=>(100*v).toFixed(1)+'%';
function text(s,value,position,size=20,color=black,bold=false,name='Body'){
 const a=s.shapes.add({name,geometry:'textbox',position,fill:'none',line:{fill:'none',style:'solid',width:0}});
 a.text=value;a.text.style=style(size,color,bold);return a
}
function notes(s,refs,extra){
 const i=p.slides.items.length-1;
 s.speakerNotes.text=makeSpeakerNotesParagraphs({cues:[extra??cue[i]],sources:[refs]})
}
function slide(label,sub,src,extra){
 const s=p.slides.add({layoutId:layout.id});s.background.fill='#F7FAFC';
 fillLayoutSlot(s,title,label);fillLayoutSlot(s,subtitles,sub);
 text(s,'EmbodiedArena      /      本地仿真     '+String(p.slides.items.length).padStart(2,'0'),pos(72,652,700,30),11,gray);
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
let s=p.slides.add();s.background.fill=navy;
const img=await fs.readFile('evidence/arena3d_crossing_mid.png');
picture(s,await sharp(img).extract({left:0,top:64,width:640,height:400}).resize(620,720,{fit:'cover'}).png().toBuffer(),pos(660,0,620,720));
text(s,'Build a Subnet',pos(60,92,550,48),18,'#82DCD0',true);
text(s,'EmbodiedArena',pos(58,228,595,102),46,'#FFFFFF',true,'Title');
text(s,'机器人搬运策略与难例评测子网',pos(60,350,580,66),24,'#FFFFFF',true);
text(s,'王轲逸',pos(60,573,310,60),20,'#C2D7E8');
notes(s,'docs/项目提案.md，第 1 节。图片为叉车通道模拟回放。');
s=slide('两台叉车往返穿行，哪套策略值得上机？','集成商发布一张模拟工单，要求机器人将料箱送到出库口','evidence/crossing-42.json，spec。图为预选场景回放。');
picture(s,img,pos(72,209,1136,308));
text(s,'成功率至少 70%       碰撞率至多 15%       模拟悬赏 $12,000',pos(72,548,1140,62),23,blue,true);
s=slide('红队找到难题，还要交出解法','验证者在同一场景复跑上轮榜首和见证策略，确认前者失败、后者成功','sim/redteam.py 与三份种子 42 记录的 on.scouts');
for(const [i,a,b] of [[0,'集成商发单','约定工况、成功率与碰撞率门槛'],[1,'两类矿工交卷','一方提交控制策略，另一方提交困难场景和可行解法'],[2,'验证者独立复算','策略按表现获奖，红队按有效难例数获奖'],[3,'下一轮再测试','用确认过的难例检查其他策略，开发者据此改进']]){
 text(s,a,pos(72,211+75*i,310,60),20,blue,true);
 text(s,b,pos(383,211+75*i,840,60),19);
}
text(s,'搜索组从 2,240 个候选中提交 112 题，全部通过。随机组提交 112 题，通过 1 题。',pos(72,552,1150,54),17,teal,true);
s=slide('换题防背诵，按行为分组限制重复领奖','叉车工单中，五类攻击矿工的毛收益占比随规则改变','evidence/crossing-42.json，ablation 与 on.share。分母为策略矿工毛收益。');
table(s,[['六轮对照','冠军','攻击矿工毛收益占比'],['改用公开固定题','背题策略',pc(c.ablation.private_seeds.share)],['关闭同组均分',c.ablation.sybil_split.winner,pc(c.ablation.sybil_split.share)],['完整规则',c.on.winner,pc(c.on.share)]],[420,250,466]);
text(s,'逐场景复算能发现伪造结果，仍需核对验证者提交的最终权重。',pos(72,546,1136,60),19,teal,true);
s=slide('料箱任务送达率达标，碰撞超限仍退款','每项工单分别跑 60 局二维测试和 30 局三维复核，两关都要满足各自工单要求','evidence/crossing-42.json、tote-42.json、dense-42.json 的 reviews 和 on.settlement');
table(s,[['工单','3D 送达','3D 碰撞','碰撞上限','模拟结算'],...[c,t,d].map((x,i)=>{
 const score=x.reviews[x.on.winner].real3d
 return [['叉车通道','料箱搬运','密集拣选'][i],Math.round(score.success*30)+'/30',Math.round(score.collision*30)+'/30',pc(x.spec.sla_collision),(x.on.settlement.released?'释放':'退款')+' $'+x.spec.bounty_usd.toLocaleString('en-US')]
})],[218,185,185,206,342]);
text(s,'五次叉车训练中，完整规则与加波动惩罚的隐藏集基线均有三次通过两关。',pos(72,547,1140,60),18,teal,true);
s=slide('客户为达标的策略付款','叉车工单模拟分配 $12,000。实际部署还需在客户设备上验收','evidence/crossing-42.json，on.settlement。docs/项目提案.md，第 6 节。');
text(s,'$8,400',pos(72,216,470,100),49,teal,true);
text(s,'开发者获得悬赏的 70%',pos(72,328,490,50),21,navy,true);
for(const [i,v] of ['验证者合计 $1,800','协议收入 $1,200','保修准备金 $600'].entries())text(s,v,pos(72,402+54*i,465,46),19);
for(const [i,a,b] of [[0,'两周黑客松','验证模型隔离与测试网权重提交'],[1,'一家集成商试点','按同一工单比较调试人时和漏检成本']]){
 text(s,a,pos(610,234+172*i,610,60),24,navy,true);
 text(s,b,pos(610,306+172*i,610,56),18);
}
s=slide('附录 A   五次叉车训练的对照结果','前三组重评同一批末轮策略，完整规则包含六轮训练，计算投入不同','docs/实验报告.md，E1 与 E2','解释累计贡献与末轮排序的差异。不要将不同组的收益差归因于单一机制。');
table(s,[['规则','两关通过','平均 3D 成功率','平均攻击份额'],['公开速度','0/5','0.00%','69.97%'],['隐藏安全','2/5','88.00%','54.06%'],['加波动惩罚','3/5','88.67%','49.52%'],['完整机制','3/5','90.67%','13.48%']],[310,200,335,291],204,314);
text(s,'另做等局数训练，加入难例后 3D 成功率平均增加 1.33 个百分点，最差下降 6.67 个百分点。',pos(72,553,1150,58),16,teal,true);
s=slide('附录 B   抽检能抓到多少伪造？','每批 64 条记录中伪造 8 条。每档进行 50 次抽查挑战','docs/实验报告.md，E3、E4 及 evidence/reconcile.json','完整分数可信是重建权重的前提。当前主赛程未启用权重重建。');
table(s,[['每批抽取','检出部分伪造','误判诚实记录'],['4 条','23/50','0/50'],['7 条','30/50','0/50'],['13 条','40/50','0/50']],[330,380,426]);
text(s,'20% 质押模型中，偏置权重仍可让联盟每轮平均多得 0.96 α。',pos(72,549,1136,60),19,teal,true);
await fs.mkdir(tmp+'/out');
for(const [i,page] of p.slides.items.entries()){
 const image=await p.export({slide:page,format:'png',scale:1})
 await fs.writeFile(tmp+'/'+i+'.png',new Uint8Array(await image.arrayBuffer()))
}
const draft=tmp+'/draft.pptx';
await (await PresentationFile.exportPptx(p)).save(draft);
await finalizePresentation({workspaceDir:tmp,candidatePath:draft,finalPath:tmp+'/out/deck.pptx',pythonExecutable:py,explicitTotalSlideCount:8,
  integrityValidatorPath:skill+'/container_tools/inspect_presentation_package_integrity.py',
  layoutValidatorPath:skill+'/container_tools/inspect_presentation_layout_geometry.py',
  layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry',...[4,5,7,8].flatMap(n=>['--require-native-table-slide',String(n)])],
  requiredNativeTableOwnerSlides:[4,5,7,8],fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,
  receiptPath:tmp+'/validation.json'});
