# EmbodiedArena • 本地权重演示

[离线单页](demo.html) · [本轮证据](receipt.json) · [官方 Subtensor v501](https://github.com/opentensor/subtensor/releases/tag/v501) · [Chopsticks](https://github.com/AcalaNetwork/chopsticks)

## 现场 30 秒

打开单页，先看两位矿工的成功次数，点「重新仿真 48 次」。若使用现场服务，再点「从本地链回读」，最后展开交易明细查看 setWeights。单页可下载后离线打开，只有服务版能回查内存状态。

> 两位开发者把不同的控制策略交给同一名考官。每套策略都要过同样 24 道叉车通道题。我们把碰撞和耗时计入成绩。考官签名把成绩换成权重，写进本地 Bittensor 运行时，再读回来核对。现场可以重算每一道题。这里展示的是本地技术验证，尚未产生公共网络奖励。

## 复现

在根目录使用 Python 3.12、Node 26、npm，先完成 [Python 环境](../testnet/README.md) 的安装。首次下载依赖及官方 WASM 需要网络，本机已备齐则可离线启动。支持在同一个终端按 Ctrl+C 结束服务。

```bash
bash localnet/run.sh --serve
```

看到 VERIFIED 和网址后，访问 http://127.0.0.1:8765/ 。服务仅监听本机，GET /weights 读取当前内存链，GET /receipt.json 返回当轮证据。无 --serve 参数时生成 runs/localnet.json 和 runs/localnet.html 后退出。每次重建独立创世，签名与区块哈希会变化，试题和分数也会变化。勿重复启动占用相同端口。使用已运行的页面即可。

在已激活的虚拟环境执行 `python localnet/check.py` 验证归档，或 `python localnet/check.py runs/localnet.json` 验证最新结果。检查双签、试验和记录间的一致性，不提供独立区块共识证明。节点内的 weights_submitted=false 表示评分签名阶段未写权重，之后由 local.mjs 单独提交，见 ledger 最后一项及 actual。

## 技术边界

使用 Chopsticks 内存链和官方 Subtensor v501 WASM，禁用模拟签名。允许加载未调用的宿主导入。仅使用公开开发身份 Alice、Bob、Charlie、Dave、Eve，在创世预置开发余额。Alice 创建子网，Bob 为所有者热钥。两名矿工 Charlie、Eve 依次运行独立 Axon 进程，Dave 使用 Dendrite 验签复算。矿工和验证者分别通过 burnedRegister 注册。验证者通过 addStake 和等待周期获得许可。未直接写入许可或权重存储。

为加速演示，启动延迟设为 0，开发管理员以 sudo 关闭权重提交揭示，将权重限频设为 0、tempo 设为 5。相同区块派生同一组 24 道题。权重按非负得分除以最高正分乘 65535 四舍五入。它是相对评分，不能当作实际分账比例。读回值来自 SubtensorModule.Weights。归档中的 NetUID 2 仅在本地有效。本演示未启动原生多节点共识网络、未验证公网服务、公共测试网注册、真实排放或红队权重。开发身份禁止用于持有任何真实资产。
