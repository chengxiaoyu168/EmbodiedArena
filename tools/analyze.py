"""Generate evidence tables directly from the five paired runs."""
import json, sys, statistics as st
from pathlib import Path
from hashlib import sha256

root=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')
def runs(prefix):
    return [json.loads((root/f"{prefix}-{i}.json").read_text()) for i in range(42,47)]
def stats(v):
    return f'{st.mean(v):.2f} ± {st.pstdev(v):.2f}（最低 {min(v):.2f}）'
def avg(v):
    return f'{st.mean(v):.2f}'
L,S=runs("learning"),runs("stress")
out=[]
def line(x=""):
    out.append(x)

line("""# 实验报告｜固定版本 ea/0.2

王轲逸 · 赛道一。以下为本地仿真。所有百分数按未舍入值计算，波动为种子间总体标准差。五个训练种子为 42–46，均保留，无删除。重复次数少，不能据此承诺真实设备性能。

## E2 / E5　难例训练能否改善独立测试？

[配对训练脚本](../sim/learning.py)。叉车任务每组共享同一起点和候选扰动。公共热身 3×48×24 局。普通组另用 2×32×40 = 2,560 局。难例组扫描 160 个场景，每个评估起点与 3 个见证，另用 2×32×30 局训练，合计同为 2,560。每次最多引入 6 道已验证难题，缺额补普通题。每对按用途派生种子并断言训练与测试编号无交叉。这里衡量的是加入难例并承担搜索成本的综合效果。

| 独立集 | 普通成功 % | 难例成功 % | 配对差值，百分点 | 普通碰撞 % | 难例碰撞 % | 难例组独有覆盖¹ |
|---|---:|---:|---|---:|---:|---:|""")
for key,label in [('ordinary','普通 96 局'),('hard','困难，按种子筛选'),('shift','偏移 96 局'),('3d','MuJoCo 30 局')]:
    rows=[r[key] for r in L if r[key]]
    def vals(metric,i):
        return [100*r[metric][i] for r in rows]
    a,b=vals("success",0),vals("success",1)
    extra=sum(r["unique"][1] if key!="3d" else sum(y=="success" and x!="success" for x,y in zip(*r["labels"])) for r in rows)
    line(f'| {label} | {avg(a)} | {avg(b)} | {stats([y-x for x,y in zip(a,b)])} | {avg(vals("collision",0))} | {avg(vals("collision",1))} | {extra} |')
line("""
¹ 为只有难例组成功的局数合计，未扣除只有普通组成功的局数。困难集使用独立 160 道候选，保留初始策略失败且有见证的场景，按每个种子等权。3D 采用另一组独立严苛档场景。等局数并不保证等算力成本。

| 种子 | 纳入训练的难例 | 困难集局数 | 偏移成功率差，百分点 | 3D 成功率差，百分点 | 训练及测试合计秒 |
|---|---:|---:|---:|---:|---:|""".replace("¹ 为","¹ 为"))
for d in L:
    i=d["seed"]
    def delta(key):
        a,b=d[key]["success"]
        return 100*(b-a)
    line(f'| [{i}](../evidence/learning-{i}.json) | {len(d["used"])} | {d["hard_n"]} | {delta("shift"):+.2f} | {delta("3d"):+.2f} | {d["seconds"]:.1f} |')
line("""
偏移集与 3D 平均成功率均略有改善，但种子间波动大，不能认定持续提升。红队有效提交次数也不等于独立失效类型数。

## E3　盲抽查与凭证缺失

[压力实验](../sim/stress.py)。每种子每种类型复用 64 个场景哈希，抽 10 次，共 50 次挑战，并非 50 个独立节点。部分伪造替换 8 条，全部伪造替换 64 条。正抽检率下缺证直接拒绝，不额外仿真。0% 表示关闭审计。模型净收益假设每次通过得 10 α、每个已计算场景成本 0.01 α，未计真实算力价格。

| 目标比例 | 实际抽取 | 部分伪造检出 | 全伪造检出 | 缺证检出 | 诚实误判 | 总复算局数 | 总耗时秒 | 部分伪造净 α/次 | 诚实净 α/次 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|""")
for rate in [0,.05,.1,.2]:
    d=[x for r in S for x in r["audit"] if x["rate"]==rate]
    def count(k):
        return str(sum(a["rejected"] for a in d if a["kind"]==k))+"/50"
    def net(k):
        return avg([a["net"] for a in d if a["kind"]==k])
    line(f'| {rate:.0%} | {d[0]["replays"]//10}/64 | {count("partial")} | {count("fake")} | {count("missing")} | {count("honest")} | {sum(a["replays"] for a in d)} | {sum(a["seconds"] for a in d):.2f} | {net("partial")} | {net("honest")} |')
line("""
## E4　联盟是否比诚实参与赚得更多？

每个种子生成四位验证者对四类策略的质量矩阵。固定最后一组的能力，将它复制为 1、4、8 个身份，按组均分后重算共识。改变最后一个验证者质押和是否偏袒。该实验是固定质量压力模型，未重跑训练。每格是同一组矿工与关联验证者联合净收益对比，未加客户美元或链上价值。

| 实验组 | 与对照的每轮 α 差值 | 最大差值 |
|---|---|---:|""")
def pay(r,n=4,share=.2,collude=False,fee=1,cost=0,scale=1):
    return next(x["net"] for x in r["economy"] if (x["accounts"],x["stake"],x["collude"],x["fee"],x["cost"],x["scale"])==(n,share,collude,fee,cost,scale))
for stake in [.2,.4,.6]:
    arr=[pay(r,share=stake,collude=True)-pay(r,share=stake) for r in S]
    line(f'| 4 个账号，质押 {stake:.0%}，合谋减诚实 | {stats(arr)} | {max(arr):.2f} |')
for kw,label in [(dict(n=4),"4 号减单号"),(dict(n=8),"8 号减单号"),(dict(fee=0),"4 号免注册费"),(dict(cost=5),"增加 5 α 训练成本"),(dict(scale=.5),"排放减半")]:
    arr=[pay(r,**kw)-pay(r,n=1 if "n" in kw else 4) for r in S]
    line(f'| {label} | {stats(arr)} | {max(arr):.2f} |')
line("""
除表中改动外，基准为 4 个账号、每号 1 α、质押 20%、无合谋、训练增量成本为零、全额排放。注册费还扫描 0.5 和 1.5。只要某个情形有正增益，就不能宣称所有合谋均不可获利。逐局复算也不能直接识别如实计算后偏置权重的行为。

### T07　行动前选择策略

用另 96 个开发场景，按初始纵坐标划分上下半区，分别选普通与难例策略中更高分的一方。在独立 96 局测试时，路由只读初始位置。并集是假设事后知道答案的上界。边际奖励基于开发集独有覆盖，重复策略按组均分。实验不更改主赛道的现有奖励。

| 种子 | 普通 % | 难例 % | 路由 % | 并集 % | 复制前后总贡献 |
|---|---:|---:|---:|---:|---:|""")
for row in S:
    r=row["routing"]
    i=row["seed"]
    assert abs(sum(r["marginal"])-sum(r["duplicate"]))<1e-9
    line(f'| [{i}](../evidence/stress-{i}.json) | {r["single"][0]*100:.1f} | {r["single"][1]*100:.1f} | {r["routed"]*100:.1f} | {r["union"]*100:.1f} | {sum(r["marginal"]):.3f} / {sum(r["duplicate"]):.3f} |')

C=runs("crossing")
line("""
### 追加检验：仅篡改最终权重

[重建脚本](../sim/reconcile.py)对照[15 组记录](../evidence/reconcile.json)。假设完整质量矩阵可信，由同一公式重建权重。在五个种子、三档质押上均识别偏置行，重建后联合增益回到 0。这是已知真实分数下的确定性校验，不覆盖伪造原始分数，未接入主赛程。下一步需要验证如何获得可信的完整矩阵。

## E1　相同末轮候选的排序和激励

每个叉车种子取 D 的 13 个末轮策略（含重复身份）。A 公开速度，B 新题安全，C 同题加波动惩罚，三者均为 32 局单次重评，按扣 0.1 地板的非负分计算份额。D 为六轮累计权重，包含训练、4 个实际评分节点每轮各 64 局、加试、审计和去重。D 时间含训练，不能用此列推断等预算速度差。A–C 用末轮静态池，D 使用历史贡献，不能把组间差额归因于单一机制。四组共用同一任务的独立 60 局 2D 和 30 局 3D 复核；不同训练种子也复用该测试集。

| 组 | 选中最高 3D 成功率（含并列） | 两关通过 | 3D 成功 % | 3D 碰撞 % | 攻击矿工毛份额 % | 均耗时秒 |
|---|---:|---:|---|---:|---:|---:|""")
for k in 'ABCD':
    g=[r['groups'][k] for r in C]
    line(f'| {k} | {sum(a["best"] for a in g)}/5 | {sum(a["passed"] for a in g)}/5 | {stats([100*a["success"] for a in g])} | {avg([100*a["collision"] for a in g])} | {avg([100*a["share"] for a in g])} | {st.mean(a["seconds"] for a in g):.3f} |')
line("""
| 训练种子 | A / B / C / D 排名第一 | D 的 3D 成功 / 碰撞 | 双门结算 | 独立复核等开销秒 |
|---|---|---|---|---:|""")
for r in C:
    d=r["groups"]["D"]
    i=r['seed']
    line(f'| [{i}](../evidence/crossing-{i}.json) | {" / ".join(x["winner"] for x in r["groups"].values())} | {d["success"]:.1%} / {d["collision"]:.1%} | {r["on"]["settlement"]["status"]} | {r["review_seconds"]:.1f} |')
line("""
## 三种工况的演示版本

种子 42。所有数字为模拟。攻击份额分母为策略矿工毛收益，包含攻击者，不含红队和验证者。全部消融各重跑六轮，含策略响应变化。字段 real3d 指严苛参数档。

| 工单 | 冠军 | 2D 成功 / 碰撞 | 3D 成功 / 碰撞 | 双门模拟结算 | 搜索 / 随机通过数（各自提交数） | 关闭女巫均分 / 完整规则攻击份额 |
|---|---|---|---|---|---|---|""")
for task in ["crossing","tote","dense"]:
    r=json.loads((root/f'{task}-42.json').read_text())
    o=r["on"]
    a=o["acceptance"]
    b=r["reviews"][o["winner"]]["real3d"]
    line(f'| [{task}](../evidence/{task}-42.json) | {o["winner"]} | {a["success"]:.1%} / {a["collision"]:.1%} | {b["success"]:.1%} / {b["collision"]:.1%} | {o["settlement"]["status"]} | {o["scouts"][0]["ok"]} / {o["scouts"][1]["ok"]}（各 {o["scouts"][0]["ok"]+o["scouts"][0]["bad"]}） | {r["ablation"]["sybil_split"]["share"]:.2%} / {o["share"]:.2%} |')
line("""
红队实际有 14 个可出题轮次，密集区第二轮无上轮榜首。搜索型先扫描 14×160 = 2,240 个候选场景再提交，112 次提交全部通过。随机组直接提交，同样 112 次中通过 1 次。前者反映预筛有效，不宜按等成本比较。三个工况的 27 组关防御重跑保存在各自 ablation 字段中。

## E6　证据版本与复现

按 [README](../README.md) 运行。输入为固定任务与种子，不读取旧版缓存。每个任务的同名前缀 -proof.json 保存承诺、揭示、轮次随机数、场景摘要及审计抽样位置。运行时长受并发负载影响。版本标识见 [SHA-256 清单](../evidence/manifest.json)。没有运行实体设备、真实资金或测试网实验。旧 e5cfd21 的 94/120、32.94% 等仅用于历史比较。
""")
Path("docs/实验报告.md").write_text("\n".join(out).replace("净新增覆盖","独有覆盖"))
