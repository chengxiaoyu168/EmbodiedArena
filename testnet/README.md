# EmbodiedArena · Bittensor testnet

[Network](https://embodiedarena-amr.two13-7887.chatgpt.site/network?lang=en) · [中文复算](https://embodiedarena-amr.two13-7887.chatgpt.site/network) · [Receipt](receipt.json)

[测试网操作卡](DEPLOY.md) · Run `bash testnet/ea.sh demo` for a local two-process Axon/Dendrite exchange. For the optional registration workflow install bittensor-cli==9.23.2 in the same virtual environment. Only join and standby request interactive testnet node registrations. Use your own dedicated keys.

## SN712 · Registered node test

At finalized testnet block **8,656,582**, miner UID 1 and validator UID 2 exchanged a signed challenge over localhost on one machine. Both signatures and all 24 forklift trials were checked locally. Historical chain queries confirmed ownership and both UID mappings.

| Delivered | Collisions | Timeouts | Steps | Score |
| --- | --- | --- | --- | --- |
| 15 | 9 | 0 | 722 | 140,278 |

Testnet emissions started at block **8,656,596**. At finalized block 8,656,597 the subnet was active. UID 0 held a validator permit, UID 2 did not, and UID 2 had no recorded weights. This test did not submit weights. The receipt is retained locally. Its SHA-256 digest is `8fc933dc1a32080b316e4745a3a75e251b8f9e5dac538346ad48d1961ff28d52`.

## Earlier standalone replay

The original example below uses read-only access to Bittensor testnet. The signed policy exchange runs locally over serialized Bittensor Synapses with a disposable in-memory key. EmbodiedArena is registered on [testnet SN712](sn712.json). This replay does not publish an Axon, submit weights or claim rewards. The signature proves control of the example key only. The website checks simulation results. Use Python below to check the signature and canonical block hash.

## Reproduce

Tested with Python 3.12, Node 26 and Bittensor 10.5.0. Run from the repository root. On macOS, install OpenSSL 3 if required by bittensor-wallet. No wallet setup is needed.

```bash
python3.12 -m venv .venv-testnet
source .venv-testnet/bin/activate
python -m pip install bittensor==10.5.0 bittensor-wallet==4.1.0
python testnet/test_adapter.py
python testnet/adapter.py
python testnet/adapter.py --verify
python testnet/adapter.py --live
```

The first two scripts use the committed checkpoint offline. Each new demo signs with a fresh key. The last two commands require test.finney.opentensor.ai. Verification checks genesis, finalized height and the historical hash, then verifies the signed challenge and answer and compares all trial records. Live mode uses a new finalized sample. A network failure stops the CLI. The website labels fallback data as a snapshot.

## 复算规则

固定样本取自测试网已确认区块 #8649727。每轮对 UTF-8 文本 `EA1/<区块哈希>/crossing/<序号>` 计算 SHA-256，取前四字节按大端无符号整数生成种子，序号从 0 到 23。哈希保留 0x 前缀。使用 Sprint 01 平面控制器，得分为成功次数 × 10000 − 碰撞次数 × 1000 − 总步数。固定样本成功 13 次、碰撞 11 次、超时 0 次，共 714 步，得分 118286。

此演示用公开种子，无法证明策略在隐藏任务上的泛化表现。复算结果与公开榜单分开，未执行任何用户提交的代码。重复提交拦截只在单个验证实例内有效。进入公开竞赛前还需验证注册身份、持久化去重并引入提交后揭示的挑战。

## 测试子网后续步骤

使用专用测试钱包申请测试 TAO。只公开 coldkey 的 SS58 收款地址。通过 BTCLI 查询实时创建成本，预留注册节点和交易所需的余额。核对所选网络是 test 后再由钱包持有人决定是否签名。不得使用主网资金。拿到项目 NetUID 后核对所有权，分别注册矿工与验证者，检查许可，再验证远程请求和权重回读。根网节点不计入本项目。基础示例只读。独立部署脚本的 join、standby 支持交互式注册节点，不写权重。
