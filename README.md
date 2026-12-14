# EmbodiedArena · Warehouse robot policy evaluation

**[Bittensor Testnet · SN712](https://embodiedarena-amr.two13-7887.chatgpt.site/network)** · [注册凭证 / Registration snapshot](testnet/sn712.json) · Block 8,653,557 · 测试网排放已启动（区块 8,656,596） · [节点接入](testnet/DEPLOY.md)

[SN712 节点联调记录](testnet/README.md) · 矿工 UID 1 和验证者 UID 2 已完成同机双签。24 次叉车仿真中 15 次送达、9 次碰撞，评分在链下完成。

**Proof of Intelligence · Build a Subnet · 王轲逸 / Keyi Wang**

[参赛提案](docs/项目提案.md)　·　[交互原型](https://embodiedarena-amr.two13-7887.chatgpt.site/arena?task=crossing&lang=zh#arena)　·　[在线逐页查看 Deck](docs/Deck.md)　·　[路演 PDF](docs/EmbodiedArena.pdf)　·　[PowerPoint](docs/EmbodiedArena.pptx)

仓储机器人在演示中送达一次，换个场景还能通过吗？EmbodiedArena 把集成商的验收条件变成公开挑战。策略矿工提交走法，红队矿工找出可避免的失败，验证者复算结果。企业验收和网络贡献分开核算。

1. **验证难例**　在叉车竞技场点「重置」→「生成可解难例」→「播放见证解」，观察 1002 号场景从碰撞变为送达。
2. **比较验收**　打开[三维回放](https://embodiedarena-amr.two13-7887.chatgpt.site/?lang=zh#arena)，先看叉车通道，再选料箱搬运。两位冠军分别触发模拟支付和退款。
3. **核对奖励**　[下载离线放映](https://github.com/chengxiaoyu168/EmbodiedArena/raw/refs/heads/main/EmbodiedArena-离线放映.html)，用浏览器打开，在第 5 或第 8 页点「奖励看板」，切换「开启分组均分」。叉车种子 42 的六轮仿真中，五类攻击策略合计占策略矿工毛收益的比例从 34.6% 降至 13.4%。[原始记录](evidence/crossing-42.json)。
4. **核对权重**　查看[本地链验证](localnet/README.md)。两名策略矿工各跑相同的 24 道题，两笔权重回读一致。测试网 SN712 已注册，网页评分仍在链下完成，尚无公网奖励、实际订单或真机验收。

[Offline presentation](EmbodiedArena-离线放映.html) · Download and open the HTML file locally to replay both demos.

[本地权重演示 · Local runtime demo](localnet/README.md) · [离线复算](localnet/demo.html) · [双签与读回记录](localnet/receipt.json)

[Network](https://embodiedarena-amr.two13-7887.chatgpt.site/network?lang=en) · [Testnet replay & verification](testnet/README.md) · Read-only testnet data and local signed replay. SN712 is registered on testnet. No testnet weight submission verified.

[Arena](https://embodiedarena-amr.two13-7887.chatgpt.site/arena?lang=en) · [Public leaderboard](https://embodiedarena-amr.two13-7887.chatgpt.site/leaderboard?lang=en) · [Python SDK](arena/embodiedarena.py) · [开发者指南](arena/README.md)

**Sprint 01** lets you tune a six-parameter controller, inspect a failure and a working alternative in 3D, and optionally publish your score. The server recomputes 24 planar simulations. Public submissions are separate from the historical MuJoCo benchmarks below. For offline use, open [arena.html](arena/arena.html) from a downloaded copy of this repository.

[Interactive demo](https://embodiedarena-amr.two13-7887.chatgpt.site/?src=github&lang=en) · [中文演示](https://embodiedarena-amr.two13-7887.chatgpt.site/?src=github) · [Pilot requests](https://embodiedarena-amr.two13-7887.chatgpt.site/?src=github&lang=en#pilot) · [Proposal (中文)](docs/项目提案.md)

![Warehouse AMR concept illustration](docs/arena.jpg)

Compare 13 control policies across forklift crossings, tote transport and dense picking. Watch recorded MuJoCo runs, inspect delivery and collision rates, and adjust evaluation thresholds in the browser. The image above is a concept render. Simulation evidence is in [the experiment report](docs/实验报告.md).

This repository contains the local prototype and reproducible experiments for Bittensor testnet SN712. No mainnet operation, physical robot certification or real payment. The website backend and private pilot records are excluded.

### Quick start

Download [the standalone demo](EmbodiedArena-preview.html) and open the saved HTML file locally. To verify the recorded trials, use Python 3.11+ from the project root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests
python3 -m tools.check_evidence evidence
```

To discuss a pilot, send a short anonymized description of one failure to wangzixu168@gmail.com. Please keep private layouts and credentials out of issues.

## 机器人搬运策略评测子网

**王轲逸　/　Proof of Intelligence　/　赛道一 Build a Subnet**

仓库集成商发布作业条件，开发者交控制策略或带解法的失败场景，验证者复算后分配模拟奖励。通过 2D 和 3D 两道测试的冠军才触发模拟付款。当前为仿真原型，未做实体设备验收、真实托管或公共链权重提交。

[评委版提案](docs/项目提案.md) · [路演 PPT](docs/EmbodiedArena.pptx) · [离线演示](evidence/report.html) · [叉车回放](evidence/arena3d_crossing.mp4) · [实验报告](docs/实验报告.md)

## 一分钟查看

下载 evidence 目录后打开 report.html。选择叉车任务，比较公开题与完整规则，再切换女巫均分。最后看料箱与密集区退款。看板切换的是缓存，三段视频均为预选场景，绿色轨迹来自 MuJoCo 状态的软件投影。浏览器不能预览 HTML 时可直接看 MP4 和以下原始记录。

| 工单（种子 42） | 冠军 | 3D 成功 / 碰撞 | 模拟结算 |
|---|---|---|---|
| [叉车通道](evidence/crossing-42.json) | Bob | 28/30、2/30 | 释放 $12,000 |
| [料箱搬运](evidence/tote-42.json) | Alice | 23/30、4/30 | 退回 $8,000 |
| [密集拣选](evidence/dense-42.json) | Alice | 18/30、7/30 | 退回 $10,000 |

五个叉车训练种子中，完整机制和带波动惩罚的隐藏集基线都通过 3 次。完整机制的攻击矿工平均毛收益占比为 13.48%，基线为 49.52%。两者计算投入不同。等局数难例训练在独立 3D 集上平均提高 1.33 个百分点，最差一组下降 6.67 个百分点。

## 本地复现

在仓库根目录使用 Python 3.11+。已验证的具体环境见 [依赖快照](evidence/versions.txt)。仅查看材料无需安装。

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 -m tools.check_evidence evidence
python3 run_demo.py --tasks crossing --output runs/demo --ablate --films
```

最后一条会生成 runs/demo/report.html、复核凭证和视频。视频渲染需要可用的中文字体。全量复现耗时较长，建议会前运行。

```bash
bash tools/reproduce.sh runs/full --films
python3 run_demo.py --output runs/quick --tasks crossing --no3d
python3 run_demo.py --output runs/fresh --tasks crossing --fresh
python3 run_demo.py --output evidence --from-cache
```

默认固定随机性便于回归，--fresh 在策略锁定后生成新挑战。--no3d 不会支付尚未复核的订单。不同运行模式用不同目录。五组训练采用 42–46，其他工况与消融用 42。报告按证据目录生成，运行 python3 tools/analyze.py 会更新 docs/实验报告.md。原始版本 e5cfd21 的 out 是历史快照，不能与当前 ea/0.2 混用。

## 技术导航

[技术方案](docs/方案.md) · [接口与架构](docs/子网架构.md) · [激励](docs/激励机制.md) · [实验设计](docs/实验设计.md) · [路演文案](docs/路演文案.md)

- run_demo.py 训练、选择、复核并结算。sim/protocol.py 管理多轮权重，sim/proof.py 校验承诺和按场景抽查，sim/settlement.py 处理分账。
- sim/learning.py 运行普通与难例训练，sim/stress.py 模拟审计、路由和联盟，sim/reconcile.py 单独检验权重重建。sim3d/ 提供物理复核与投影回放。
- 下一阶段先做两周测试网权重与隔离推理验证，再与一家集成商比较现场调试工时。暂无已签客户、实测市场报价或生产安全保证。

## 演示与复核

下载提交包后解压，直接用浏览器打开根目录的 [EmbodiedArena-demo.html](EmbodiedArena-demo.html)，视频已内嵌。若浏览器限制播放，使用 [叉车静帧](evidence/arena3d_crossing_final.png) 和实验报告。现场可先切换“防作弊对照”，再选择料箱工单查看退款。

在根目录用已激活的 Python 环境执行下面的命令，可校验文档、视频、PPT，并重新生成离线页和提交包。校验会更新本地摘要，需保留原版时先复制目录。

```bash
python3 tools/validate.py
python3 tools/package.py
```

PPT 可直接使用。重建 PPT 另需 Node、@oai/artifact-tool 与配套演示文稿校验程序，路径配置见 [生成入口](tools/make_ppt.py)。自动节奏检查可运行 node tools/rehearse.mjs 230，按每分钟 230 字加操作时间估算。
