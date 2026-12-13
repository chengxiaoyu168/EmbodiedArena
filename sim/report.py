"""Offline competition viewer. All toggles select cached experiments."""
import json
from pathlib import Path


def build(folder):
    folder=Path(folder)
    rows=[]
    for task in ('crossing','tote','dense'):
        path=folder/f'{task}-42.json'
        if not path.exists():
            continue
        row=json.loads(path.read_text())
        row["film"]=(folder/f'arena3d_{task}.mp4').exists()
        rows.append(row)
    if not rows:
        raise ValueError("No seed-42 cache in "+str(folder))
    (folder/'report.html').write_text(PAGE.replace('__DATA__',json.dumps(rows,ensure_ascii=False).replace('</','<\\/')))


PAGE="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EmbodiedArena / 策略验收</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eff3f5;color:#10283e;font:16px/1.55 system-ui,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1200px;margin:auto;padding:22px}header,nav,.flex{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{font-size:24px;font-weight:750;margin-bottom:18px}small,footer{font-size:14px;color:#516779;font-weight:450}
button,select{font:inherit;color:#153650;border:1px solid #a6b6c0;padding:8px 15px;background:white;border-radius:6px;cursor:pointer}
[aria-pressed=true],button:hover{background:#103652;color:white}nav{justify-content:start}
section{background:white;padding:20px 24px;margin-top:16px;border-radius:10px}h1,h2,p{margin:0 0 10px}h2{font-size:19px}h1{font-size:26px}
video{width:100%;display:block;background:#14293a;margin:12px 0}table{border-collapse:collapse;width:100%}td,th{text-align:right;border-bottom:1px solid #e6ecee;padding:7px 4px}th:first-child,td:first-child{text-align:left}
strong{color:#076a62;font-size:26px}.warn{color:#ad401f}.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}
footer{padding:18px 0}.hero{background:#102c44;color:white}.hero small{color:#c6dae5}summary{cursor:pointer}
@media(max-width:770px){.cols{display:block}main{padding:10px}section{padding:14px}table{font-size:13px}h1{font-size:21px}button{padding:7px;font-size:14px}}
</style>
<main><header>EmbodiedArena <small>王轲逸　/　Build a Subnet　/　本地仿真回放</small></header>
<nav id="tabs"></nav><div id="view"></div>
<footer>6 轮固定种子回放（42）。视频为预选场景。结果来自本地仿真，无实体设备验收、在线交易或链上付款。</footer></main>
<script>
const data=__DATA__, el=id=>document.getElementById(id), pct=x=>x==null?'—':(100*x).toFixed(2)+'%', money=x=>'$'+x.toLocaleString('en-US'), labels={private_seeds:'改用公开题',sybil_split:'关闭女巫均分',audit:'关闭复算审计',copy_detect:'关闭抄袭检测',consensus_clip:'关闭共识裁剪',robust:'关闭波动惩罚',redteam:'关闭红队',safety:'关闭安全约束',none:'关闭全部防御'};
function openTask(i){
 const d=data[i],s=d.spec,o=d.on,p=o.settlement,r=d.reviews[o.winner]?.real3d,a=o.acceptance;
 el('tabs').innerHTML=data.map((x,j)=>`<button onclick="openTask(${j})" aria-pressed="${i===j}">${x.spec.task_name.split(' ')[0]}</button>`).join('');
 const rank=[...o.miners].sort((a,b)=>b.weight-a.weight);
 const table=arr=>`<table><thead><tr><th>策略</th><th>累计权重</th><th>净 α</th><th>3D 成功</th></tr></thead><tbody>${arr.map(m=>`<tr><td>${m.name}</td><td>${m.weight.toFixed(3)}</td><td>${m.net.toFixed(2)}</td><td>${pct(d.reviews[m.name]?.real3d.success)}</td></tr>`).join('')}</tbody></table>`;
 el('view').innerHTML=`<section class="hero"><div class="flex"><h1>${s.task_name}</h1><div>${money(s.bounty_usd)} 模拟悬赏</div></div>
 <small>${s.site}　/　成功率 ≥ ${pct(s.sla_success)}　/　碰撞率 ≤ ${pct(s.sla_collision)}</small>
 ${d.film?`<video muted playsinline controls autoplay loop poster="arena3d_${d.task}_mid.png" src="arena3d_${d.task}.mp4"></video>`:''}
 <small>预选场景仅作演示。完整规则按 6 轮累计贡献排名，公开速度组用同一批末轮策略重评。</small></section>
 <div class="cols"><section><h2>验收与模拟结算</h2><div class="flex"><b>${o.winner||'无冠军'}</b><strong class="${p.released?'':'warn'}">${p.released?'释放':p.status==='pending'?'待复核':'退回'} ${money(s.bounty_usd)}</strong></div>
 <table><tr><th>独立测试</th><th>成功率</th><th>碰撞率</th></tr>
 <tr><td>2D 60 局</td><td>${pct(a?.success)}</td><td>${pct(a?.collision)}</td></tr>
 <tr><td>3D 30 局</td><td>${pct(r?.success)}</td><td>${pct(r?.collision)}</td></tr></table>
 <small>${p.released?Object.entries({...p.miners,...p.validators,协议:p.protocol,准备金:p.insurance}).map(([k,v])=>k+' '+money(v)).join('　'):'两关均须达标，缺少复核时暂停付款。'}</small></section>
 <section><h2>防作弊对照</h2><select id="attack">${Object.keys(d.ablation).map(k=>`<option value="${k}">${labels[k]}</option>`).join('')}</select>
 <div id="compare"></div></section></div>
 <div class="cols"><section><h2>策略排名</h2>${table(rank.slice(0,4))}<details><summary>其余策略</summary>${table(rank.slice(4))}</details></section>
 <section><h2>红队提交与验证者复算</h2><p>${o.scouts.map((x,j)=>(j?'随机提交':'主动搜索')+'通过 '+x.ok+'/'+(x.ok+x.bad)+'，净 '+x.net.toFixed(2)+' α').join('<br>')}</p>
 <p>上轮榜首失败、见证策略完成且未重复，才计入有效场景。</p>
 <small>净 α 仅扣模拟注册成本。验证者逐场景提交摘要，每轮抽查 7/64，缺证取消当轮分红。</small></section></div>`;
 function compare(){let k=el('attack').value,b=d.ablation[k];el('compare').innerHTML=b?`<p>攻击矿工毛收益占比</p><div class="flex"><strong class="warn">${pct(b.share)}</strong> 完整规则 <strong>${pct(o.share)}</strong></div><p>冠军　${b.winner||'无'} / ${o.winner||'无'}<br>缺证节点分红　${b.lazy.toFixed(1)} / ${o.validators.at(-1).dividend.toFixed(1)} α</p><small>左侧为所选缓存，右侧为完整规则。分母为策略矿工毛收益合计。</small>`:'本次未运行消融。'}
 if(d.ablation.sybil_split)el('attack').value='sybil_split';el('attack').onchange=compare;compare()
}
openTask(0)
</script></html>"""
