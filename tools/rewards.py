"""Standalone comparison for the talk. Read two saved runs, never extrapolate payouts."""
import json
from pathlib import Path

def render():
    d=json.loads(Path('evidence/crossing-42.json').read_text())
    assert d['task']=='crossing' and d['seed']==42
    a,b=d['ablation']['sybil_split'],d['on']
    assert a['winner']==b['winner']=='Bob'
    data=[round(x['share']*100,6) for x in (a,b)]
    assert [round(x,1) for x in data]==[34.6,13.4]
    return """<!DOCTYPE html><html lang="zh-CN"><meta charset=utf-8>
<meta name="viewport" content="width=device-width,initial-scale=1"><title>EmbodiedArena · 奖励看板</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0a1825;color:#f4f9fc;font:clamp(16px,1.6vw,23px)/1.45 system-ui,sans-serif}main{width:min(92vw,1100px);margin:0 auto;padding:4vh 0}header,nav,.labels,.track,.labels>div{display:flex;align-items:center;justify-content:space-between;gap:12px}header{color:#a7c3d6;font-size:.78em}header b{color:#78e2c7}h1{font-size:clamp(27px,3.6vw,48px);line-height:1.18;margin:3vh 0 1vh}p{margin:0 0 3vh;color:#c1d2de}nav{justify-content:start;margin:2vh 0 4vh}button{border:1px solid #587284;background:transparent;color:#deebf4;border-radius:9px;font:600 .95em system-ui;padding:11px 24px;cursor:pointer}button[aria-pressed=true]{background:#ecf6fa;color:#0b2437;border-color:#ecf6fa}button:focus-visible{outline:3px solid #ffd596;outline-offset:4px}
.labels>div{align-items:flex-start;flex-direction:column;gap:0}.labels>div+div{align-items:flex-end}.labels strong{font-size:clamp(42px,5vw,74px);line-height:1.15;color:#ffad79;font-variant-numeric:tabular-nums}.labels>div+div strong{color:#73e4c8}.track{gap:4px;height:clamp(34px,7vh,66px);margin:1.7vh 0 3vh}.track i{background:#ff9e63;width:34.57%;height:100%;border-radius:5px 0 0 5px;transition:width .32s ease}.track i+i{background:#5ad2b8;flex:1;border-radius:0 5px 5px 0}
section{border-left:4px solid #5ad2b8;padding:1.2vh 1.5vw;background:#112b3b;font-size:1.1em}section small{display:block;color:#bcd1dd;font-size:.78em;margin-top:4px}footer{margin-top:3vh;color:#a5bccd;font-size:.75em}summary{cursor:pointer}details{margin-top:.5em}details p{margin:.5em 0} @media(max-width:650px){header{flex-wrap:wrap}nav{gap:6px}button{padding:10px;font-size:14px}.labels{font-size:14px}}@media(prefers-reduced-motion:reduce){.track i{transition:none}}
</style><main>
<header><b>EmbodiedArena　/　激励实验</b><span>叉车通道　·　种子 42　·　两组各跑 6 轮</span></header>
<h1>相似策略共享奖励，能减少刷分吗？</h1>
<p>对比两次仿真，看攻击者合计分走多少策略奖励。</p>
<nav aria-label="实验规则"><button id=off aria-pressed=true>关闭分组</button><button id=on aria-pressed=false>开启分组均分</button></nav>
<div class=labels aria-live=polite><div>攻击策略合计<strong id=bad></strong></div><div>其他策略合计<strong id=other></strong></div></div>
<div class=track aria-hidden=true><i></i><i></i></div>
<section><b id=summary></b><small id=hint></small></section>
<footer>预计算实验 · 切换查看已完成的两组结果。分母为策略矿工毛收益，不含红队、验证者或客户悬赏。
<details><summary>查看计算口径与局限</summary><p id=detail></p>攻击组包括背题、抄袭、多账号、垃圾提交和评分投机。两组都由 Bob 夺冠。训练中策略会调整，结果仅代表该组仿真，不能证明所有作弊都已排除。</details></footer>
</main><script>
const values=REWARDDATA,q=s=>document.querySelector(s)
function select(i){
 const x=values[i],diff=values[0]-values[1]
 q('#off').setAttribute('aria-pressed',String(!i));q('#on').setAttribute('aria-pressed',String(!!i))
 q('#bad').textContent=x.toFixed(1)+'%';q('#other').textContent=(100-x).toFixed(1)+'%'
 q('.track i').style.width=x+'%'
 q('#summary').textContent=i?'攻击者的奖励份额下降约 '+Math.round(diff)+' 个百分点':'未分组时，攻击者拿走了超过三分之一的策略奖励'
 q('#hint').textContent=i?'行为相近的策略共享一份奖励。橙色份额从 '+values[0].toFixed(1)+'% 降至 '+x.toFixed(1)+'%。':'相似策略分别计奖，同样的走法可以用多个账号重复提交。'
 q('#detail').textContent='关闭分组 '+values[0].toFixed(2)+'%，开启分组 '+values[1].toFixed(2)+'%，按未舍入值相减，下降 '+diff.toFixed(2)+' 个百分点。'
}
q('#off').onclick=()=>select(0);q('#on').onclick=()=>select(1);select(0)
</script></html>""".replace('REWARDDATA',json.dumps(data))

if __name__=='__main__':
    Path('EmbodiedArena-奖励看板.html').write_text(render())
