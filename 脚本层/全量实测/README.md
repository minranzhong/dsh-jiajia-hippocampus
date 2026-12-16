# 全量实测（随包 · 参照脚本）

本目录只放一件：`run_full_cycle.py` —— 2026-12-15 那次全功能实测的驱动器整理版（脱敏、参数化、可复跑）。

## 它做什么（一条链跑完）

A 语料快照 → B `organize` 全量整理 → C `merge` 跨会话并条（全量走 API 避 Windows 命令行长度上限，另用 2 库短命令验 CLI 通路）
→ D `VectorStore` 建生/整仓＋出口闸 → E `sleep --rounds N`（默认 1000 轮真重放）
→ F 33 步全功能检查（audit/view/export/consult/sentinel/suspects/样本尺系/registry/route/langcheck/sweep/changelog/concepts/nerve/cards/结构酶/可选上一代入口）
→ G 固定种子抽 30 条看向量（bad／重算不一致统计）。

## 怎么跑（在包根或任意目录）

```bash
# 小规模冒烟：先确认链路通
python 脚本层/全量实测/run_full_cycle.py --sessions <会话目录> --out <包外输出目录> --rounds 3 --limit 2

# 全量：默认 rounds=1000、limit=0
python 脚本层/全量实测/run_full_cycle.py --sessions <会话目录> --out <包外输出目录>

# 可选参数
#   --pattern "*.jsonl.zstd"    来源文件名模式
#   --seed 20261215             向量抽样随机种子（抽 30 条）
#   --cards-layer <你的牌层.json>  不给则用空壳牌层测 cards 通路
#   --consult-query "你的问题"      可多次给；不给用三条中性示例
```

## 纪律

- **只写 `--out`**：脚本拒绝把 `--out` 指到插件包内；`HIPPO_HOME` 也指向该目录；定稿注册表与会话原件只读。
- 各步退出码原样进账本：`audit/accept/langcheck/sweep/nerve` 的非零是闸声或已知挂账，不算脚本失败；
  脚本只在驱动异常/输入不合法时非零退出。
- 产出：`<输出目录>/账目/全功能实测_账.json`（逐步 exit/秒/摘要）、`进度.log`、`仓/`（生/整仓、导出、视图）、`语料快照/`。
- **脱敏**：脚本内无本机个人路径、无用户名、无会话正文；原始实测账本留本机不随包分发。
  读数与口径见 [`../../说明书/全功能实测成绩_2026-12-15.md`](../../说明书/全功能实测成绩_2026-12-15.md)。

## 口径提醒

“1000 遍”是 `sleep --rounds 1000` 的睡眠重放轮次，不是 26 个子命令或 33 步检查各跑 1000 遍。
1000 轮真重放核心 28.728s（CLI 外层 31.61s）；全流程墙钟 6 分 25 秒。
