# EmbodiedArena Sprint 01

[竞技场](https://embodiedarena-amr.two13-7887.chatgpt.site/arena) · [排行榜](https://embodiedarena-amr.two13-7887.chatgpt.site/leaderboard) · [开发者入口](https://embodiedarena-amr.two13-7887.chatgpt.site/developers)

## 45 秒演示

1. 选择叉车通道，点击重置。默认策略在 24 局里送达 15 次、碰撞 9 次，得分 140260。
2. 首次点击生成可解难例，场景 1002 中原策略碰撞。点击播放见证解，在相同起点和障碍轨迹下观察另一套策略送达。切换见证不替换待提交的参数。
3. 拖动视角、切换俯视、暂停或拖动进度条。修改滑块后重新试算。公开提交前确认参数可分享，服务端复算后返回策略 ID 和排名。
4. 切换公开榜单，载入条目复测。展示页的 13 套 MuJoCo 基准、公开提交与四套本地参考策略分开统计。

## 在线与离线

直接打开 arena.html 即可离线试跑。离线端没有公共写入功能。Python SDK 使用标准库，默认请求在线评测但不发布。

```bash
python3 embodiedarena.py --task crossing
python3 embodiedarena.py --board --task dense
```

显式加入 --publish 会把参数和成绩公开写入榜单。不要上传专有控制参数。导入仅支持 1 KiB 以内的策略 JSON，例如下列文件。

```json
{"theta":[4,3,0.065,0.145,1.3,1.2]}
```

六项参数依次为 kp、kd、k_rep、rho、k_tan、umax。上下限与 sim/env.py 一致，规范化到三位小数。导出的难例包含版本、任务、种子、原策略 theta 与见证 witness。按对应参数和种子复测，导出的完整难例文件不能直接作为策略上传。

## 公平性和限制

三个工况使用相互独立的榜单，参数与工况共同决定策略 ID。服务端拒收客户端分数。同一工况相同参数只保留一条。每页 20 条，每工况最多 2000 条，满额后只允许复查已收录策略。纯参数去重无法阻止近似策略或多账号，排行榜仅作研究演示。

运动为二维确定性控制器，3D 场景使用高度、视角和轨迹实时投影。每局 220 步，每步 50 毫秒。送达与碰撞由平面距离判定。公开种子 1–24 可用于调参，排行榜不能证明未见场景泛化。难例从 1001 起另行搜索。评分为 10000 × 送达数 − 1000 × 碰撞数 − 总步数，按得分降序、策略 ID 升序。成绩与原六轮 MuJoCo 报告不可互换，无真实付款或排放。

## 测试网只读工具

另建 Python 3.11 环境安装 bittensor 10.x。在确认自己子网的实际测试网编号后，可使用以下命令。脚本没有默认编号，不读取钱包，不发起链上交易。

```bash
python3 -m pip install 'bittensor>=10,<11'
python3 testnet_status.py --netuid "$EA_TEST_NETUID" --watch
```

每分钟读取一次参与节点、活跃标记、验证许可、激励和分红。许可不等于正在验证，其他节点也不能直接记成活跃矿工。该工具尚未连接本项目测试网，也未将数据写入网站。接入前先核实子网所有权、实际编号、验证者签名和区块高度，并保留失联提示。

[Metagraph 参考](https://guides.learnbittensor.org/subnets/metagraph) · [子网注册说明](https://guides.learnbittensor.org/subnets/create-a-subnet)
