"""Render the finalized slide previews into a linked PDF and a standalone offline show."""
import base64,json,sys
from rewards import render
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader

def build(folder):
    links=json.loads((folder/'links.json').read_text())
    def encode(p):
        return base64.b64encode(p.read_bytes()).decode()
    pdf=folder/'EmbodiedArena.pdf'
    c=Canvas(str(pdf),pagesize=(1280,720))
    c.setTitle('EmbodiedArena')
    images=[]
    for i in range(11):
        path=folder/f'{i}.png'
        images.append('data:image/png;base64,'+encode(path))
        c.drawImage(str(path),0,0,1280,720)
        for a in links:
            if a['n']==i+1:
                x,y=a['x'],720-a['y']
                c.linkURL(a['url'],(x,y-a['h'],x+a['w'],y),thickness=0)
        c.showPage()
    c.save()
    assert [k.get_object()['/A']['/URI'] for page in PdfReader(str(pdf)).pages for k in page.get('/Annots',[])]==[a['url'] for a in links]
    Path('docs/EmbodiedArena.pdf').write_bytes(pdf.read_bytes())
    source=Path('arena')
    files={4:encode(source/'arena.html'),5:encode(Path('EmbodiedArena-preview.html')),9:encode(Path('localnet/demo.html'))}
    board=render()
    Path('EmbodiedArena-奖励看板.html').write_text(board)
    files['reward']=base64.b64encode(board.encode()).decode()
    html="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1"><title>EmbodiedArena · 离线放映</title>
<style>*{box-sizing:border-box}body{margin:0;background:#071729;color:white;font:16px system-ui}main{height:calc(100dvh - 48px);display:grid;place-items:center}article{position:relative;width:min(100vw, (100dvh - 48px) * 16 / 9);aspect-ratio:16/9}img,iframe{display:block;width:100%;height:100%;border:0}a{position:absolute;cursor:pointer}a:hover,a:focus-visible{outline:3px solid #bdf562}footer{height:48px;display:flex;justify-content:center;align-items:center;gap:12px}button,select{background:#16314a;color:white;border:0;border-radius:5px;font:15px system-ui;padding:6px 14px;cursor:pointer}button:hover,#back{background:#06766b}button:disabled{opacity:.5}dialog{border:0;padding:0;width:100vw;max-width:none;height:100dvh;max-height:none;background:#071729;color:white}iframe{height:calc(100% - 48px);background:white}#tip{font-size:15px}@media(max-width:660px){#tip,#full{display:none}button,select{font-size:12px;padding:4px}}#reward,#direct{background:#bdf562;color:#112939;font-weight:600}#tip{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#scene{position:absolute;left:5.625%;top:28.05556%;width:88.75%;height:43.05556%;object-fit:contain;background:#f7fafc;cursor:pointer}#sceneControls{display:flex;align-items:center;gap:9px}#sceneControls[hidden],#scene[hidden]{display:none}#sceneControls button{background:#00776c}#seek{width:min(15vw,180px);accent-color:#63dfbb}#clock{font:13px monospace}@media(max-width:800px){footer{gap:5px}#clock,#seek{display:none}button,select{font-size:12px;padding:5px}}</style>
<main><article><img alt="当前幻灯片"><video id=scene muted playsinline preload="auto" hidden aria-label="叉车通道三种策略对照，点画面暂停或继续" src="data:video/mp4;base64,CLIPDATA"></video><div id=zones></div></article></main>
<footer><button id=prev>上一页</button><select aria-label="跳页" id=page></select><button id=next>下一页</button><span id=sceneControls hidden><button id=toggle>播放</button><button id=again>重播</button><input id=seek type=range min=0 max=12.8 step=0.01 value=0 aria-label="回放进度"><span id=clock></span></span><button id=direct hidden>奖励看板</button><button id=full>全屏</button></footer>
<dialog><footer><span id=tip></span><button id=reward hidden>奖励看板</button><button id=back>返回幻灯片</button></footer><iframe title="离线演示"></iframe></dialog>
<script>
const images=IMAGES,links=LINKS,files=FILES
const q=s=>document.querySelector(s),sel=q('#page'),box=q('dialog'),frame=q('iframe')
const scene=q('#scene'),bar=q('#sceneControls'),toggle=q('#toggle'),seek=q('#seek')
scene.muted=true
function syncMovie(){
 const duration=scene.duration||12.8
 seek.max=duration;seek.value=scene.currentTime
 q('#clock').textContent=scene.currentTime.toFixed(1)+' / '+duration.toFixed(1)+' s'
 toggle.textContent=scene.paused||scene.ended?'播放':'暂停'
}
function playMovie(restart=false){
 if(restart||scene.ended)scene.currentTime=0
 scene.play().catch(syncMovie)
}
for(const ev of ['timeupdate','loadedmetadata','ended','pause','play'])scene.addEventListener(ev,syncMovie)
toggle.onclick=scene.onclick=()=>scene.paused?playMovie():scene.pause()
q('#again').onclick=()=>playMovie(true)
seek.oninput=()=>{scene.currentTime=Number(seek.value)}
seek.onchange=()=>seek.blur()
scene.onerror=()=>{scene.hidden=true;bar.hidden=true;q('#page').options[1].textContent='2 / 视频不可用 · 静帧'}
let n=1
;['上岗','悬赏','挑错','演示 1 · 难例','演示 2 · 验收','子网价值','难例效果','抽查','归档复算','生态定位','订单分配'].forEach((x,i)=>sel.add(new Option((i+1)+' / '+x,i+1)))
function displayBoard(){
 q('#tip').textContent='叉车通道 · 模拟奖励分配'
 q('#reward').hidden=true
 frame.srcdoc=new TextDecoder().decode(Uint8Array.from(atob(files.reward),x=>x.charCodeAt(0)))
 if(!box.open)box.showModal()
}
q('#reward').onclick=q('#direct').onclick=displayBoard
function demo(){
 q('#reward').hidden=n!==5
 q('#tip').textContent=({4:'离线 ①　生成可解难例 → 播放见证解',5:'离线 ②　叉车通道 → 料箱搬运 · 留意模拟结算',9:'离线凭证　仅复算归档成绩'})[n]
 let s=new TextDecoder().decode(Uint8Array.from(atob(files[n]),x=>x.charCodeAt(0)))
 const css=n===4?'header,.top,footer,#openBoard{display:none!important}main{padding-top:8px!important}canvas{max-height:42vh}#arena .stack:first-child section:nth-child(2) p.tiny,.stack:first-child p.between,#params,#params+details,#stats+#verify,#consent,#post,#arena .stack:nth-child(2) section:nth-child(2),#arena .stack:nth-child(2) section:nth-child(3){display:none!important}.scene .controls,.scene .row,section{padding:9px 12px!important}#arena .stack{gap:8px}#arena.grid{grid-template-columns:1fr!important;gap:8px}#arena .stack:nth-child(2){grid-row:1}#arena .stack:nth-child(2) section:first-child{padding:0 12px!important}#arena .stack:nth-child(2) details{display:none}#redinfo{margin:5px 0}':n===5?'body>div:first-of-type,header,.hero,.metrics,#board,#method,#pilot,footer,#arena a{display:none!important}main{padding-top:0!important}#arena,#results{margin:0!important;padding:10px!important}#film{max-height:36vh;object-fit:contain}#arena h2,#arena small,#arena .row:last-child,#results .note,#results small{display:none!important}#arena .row{margin:0!important;min-height:0}#arena .row:first-child{justify-content:center}#results h2{font-size:22px!important;margin:0}#results td,#results th{padding:5px}#results p{margin:4px 0}#results{gap:18px}#arena #caption{font-size:14px}':''
 if(n===9)s=s.replace("location.protocol==='file:'","true")
 frame.srcdoc=s.replace('</style>',css+'</style>')
 box.showModal()
}
box.onclose=()=>{if(!box.open){frame.srcdoc='';q('#next').focus()}}
q('#back').onclick=()=>box.close()
function show(i){
 n=Math.min(11,Math.max(1,i));sel.value=n;q('img').src=images[n-1];q('#prev').disabled=n===1;q('#next').disabled=n===11
 q('#next').textContent=n===6?'进入答辩':'下一页'
 scene.hidden=bar.hidden=n!==2||!!scene.error
 if(n===2&&!scene.error){syncMovie();playMovie(true)}else scene.pause()
 q('#direct').hidden=![5,8].includes(n)
 const z=q('#zones');z.replaceChildren()
 for(const a of links.filter(v=>v.n===n)){
 const b=document.createElement('a');b.title=b.ariaLabel=files[n]?'打开离线演示':a.label+' · 需联网'
 b.style.cssText='left:'+a.x/12.8+'%;top:'+a.y/7.2+'%;width:'+a.w/12.8+'%;height:'+a.h/7.2+'%'
 if(files[n]){b.href='#';b.onclick=e=>{e.preventDefault();demo()}}else{b.href=a.url;b.target='_blank';b.rel='noopener'}
 z.append(b)
 }
}
q('#prev').onclick=()=>show(n-1);q('#next').onclick=()=>show(n+1)
sel.onchange=()=>{show(+sel.value);sel.blur()}
q('#full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()
document.onkeydown=e=>{if(box.open||e.target===sel)return;if(['ArrowRight','ArrowLeft','PageDown','PageUp'].includes(e.key)){e.preventDefault();show(n+(['ArrowRight','PageDown'].includes(e.key)?1:-1))}}
show(1)
</script></html>"""
    Path('EmbodiedArena-离线放映.html').write_text(html.replace('CLIPDATA',encode(Path('evidence/arena3d_crossing.mp4'))).replace('IMAGES',json.dumps(images)).replace('LINKS',json.dumps(links)).replace('FILES',json.dumps(files)))
if __name__=='__main__':
    build(Path(sys.argv[1]))
