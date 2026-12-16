# 神经逻辑层 · 脚本层（脱敏随包版）

对应《神经逻辑层脚本说明书.md》的「层内七件」中**脚本层**的实物：
`nerve_signals.py` / `judge_muscle.py` / `card_layer.py` 与 `cli cards` 在内核 `hippo1/` 已有；
本目录补齐此前只在实验目录里、未随发布件走的脚本层实现（已脱敏）：

| 文件 | 干什么 |
|---|---|
| `nerve_wiring.py` | 挂三条反射弧：`direction_done`（读流程轴定站→抽查该方向卡→修建/挂账→换方向）、`shift_end`（班次体检与报告）；首步读 PRG-FLOW 流程轴。 |
| `nerve_forge.py` | 方向自繁殖 `forge_directions`：磁铁定位孤儿/弱覆盖经验→mutual-kNN 聚类→0.5B 判名回读→只入蓝图池（不自封正牌）。 |
| `distill_loop.py` | 循环代谢 v2：BUILD≤600s 窗→抽查→COOL 600s；上限班次、无新料/连续 3 轮无新卡/班次满 三退场；心跳落盘；每轮整理完 fire `direction_done`、退场 fire `shift_end`。 |
| `distill_check.py` | 任务末抽查器：向量坐标抽查、尺/标志锚自读、仓账与心跳对账（缺数据时如实报/跳过）。 |
| `pool_two_state.py` | 方向池两态 schema（official 正牌 / blueprint 蓝图）：把池迁到 `hippo1-direction-pool/2.0` 两态。 |

## 数据根与可配置环境变量（脱敏）
- `HIPPO_SCRIPT_DATA`：数据根，缺省＝插件根 `工作区/`。数据布局（用户自备）：
  - `仓/<库名>_生.json`、`仓/<库名>_整.json`（VectorStore 生/整仓；默认示例库名 `仓/示例仓`）
  - `仓/示例经验仓_整.json`：forge 读的经验仓（可用 `HIPPO_FORGE_STORE` 覆盖）
  - `仓/方向卡仓_生.json` / `方向卡仓_整.json`：方向卡仓（wiring 抽查 / loop 入卡 / check 对账）
  - `判据/账目/direction_pool.json`：方向池（`HIPPO_LOOP_EXP_LIB` 可改经验源库名，缺省 `仓/示例经验仓`）
  - `判据/账目/beacons.json`：标志锚表（distill_loop.quick_check 用；缺则如实炸）
  - `判据/神经/神经审计台账.json`：审计台账（wiring 写自有账，整仓零回写）
  - `后台任务进度/distill_loop.json`：心跳（`data` 下自动建目录）
- `HIPPO_LOOP_LIBS`：`distill_loop` 要过闸的库清单（逗号分隔，缺省 `仓/示例仓`）。
- `HIPPO_CHECK_LIBS`：`distill_check` 抽查的库清单（逗号分隔，缺省 `仓/示例仓`）。
- `HIPPO_MATERIAL_DIR`：`distill_loop` 增量指纹读取的原材料目录（可选，缺省只用仓条数）。
- `HIPPO_FORGE_STORE`：`nerve_forge` 经验仓库路径（可选覆盖）。
- `HIPPO_LOOP_EXP_LIB`：`distill_loop` 方向卡取料的经验库名（缺省 `仓/示例经验仓`）。

## 用法
```powershell
# 把插件根放进 PYTHONPATH（或脚本已自带 sys.path 处理）
$env:PYTHONPATH = "<插件根>"
python 脚本层\神经逻辑层\distill_loop.py 4      # 最多 4 轮（缺省 24）
python 脚本层\神经逻辑层\nerve_wiring.py "某个方向"   # 手发 direction_done 自查
python 脚本层\神经逻辑层\nerve_forge.py            # 手发 forge_directions
python -m hippo1.cli nerve                       # 看已挂通路（import wiring 后才挂上）
```
注意事项：这些是**脚本层**——内核 `hippo1/nerve_signals.py` 不反向依赖它们；整仓（`*_整.json`）零回写，
审计/报告字段只进自有台账；未配数据时脚本要么如实炸（缺 beacons）要么空跑/跳过（库不存在），不编造。
--- 随包脚本已按 des_check 六类红线脱敏；个人数据与实测账不随包。
