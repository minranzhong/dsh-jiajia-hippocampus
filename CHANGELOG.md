## v1.2.2（2026-12-27 · PATCH：使用排班修复——AI 阅读与调用顺序重排）

纯文档/接口提示层修复：不改算法、数据格式与子命令参数兼容性。起因：v1.1/v1.2 功能增多后说明书体系与插件注入段"排班混乱"——新会话 AI 不知先读哪份、红线与用法互相穿插，易跳步踩雷或把结果扁平堆进主仓。

- **systemPrompt 注入段重排六步**：①何时用→②动手前红线→③存放规约防扁平→④基础用法速查→⑤进阶按需读→⑥读数口径；原十条散句按主题归位。
- **README 文档索引表加显式台阶**：快速入门(第1步)→路由表(第2步·字典)→1.0总说明书(第3步·原理)→1.2.1增量册(第4步)，附册殿后；此前无步骤语义且顺序易误导新人硬啃总纲。
- **SKILL.md 阅读顺序改为同套四步排班**，消除两处口径打架。
- **快速入门 §二 加章节排班导览**。
- 同日配套修复一并计入本版：记忆存放位置规约（八类住哪决策表）、joint_engine 定位修正（附属引擎不会自动调用的修复）、.npmignore 补运行时排除、文档去硬编码路径、合并 origin/main 后域结构重排。
- 版本串六处同步；`python setup.py` 对账全绿。

## v1.2.1（2026-12-26 · PATCH：坐标读数编码器真路由修复＋联合推理执行器）

本次为缺陷修复与执行链补齐，不改记忆库/注册表/尺表的数据格式，不改变既有 27 个子命令的参数兼容性。

- **文档整理**：`视觉记忆/设计/` 收录 10 篇设计稿（档位表、微积分逻辑、时间流积分、变化记忆单元、结构字典、体系总纲及探索笔记等），`视觉记忆/实验报告/` 收录 51 份离线对照记录与数据；设计稿中的未来构想均已标为未实装，实验记录属内部定性观察、非基准评测。

- **修复「假路由」：读数磁头按尺的声明选择。** 新增 `hippo1/encoder_router.py`。`read / rooms / lookup / route` 新增 `--encoder {auto|ngram|semtable|corpsem:<词表.json>}`，默认 `auto`：逐把尺读取 `encoder_fp`（或注册表 `coord_id.encoder`）并选用匹配的编码器；未冻结的相对尺沿用 ngram 默认。显式指定与尺声明不一致时拒绝读数并返回退出码 2，不再用 28 维语义磁头去读 128 维 n-gram 原点。
- **修复 `route` 在定稿注册表上的维度报错。** 定稿注册表的 18 把尺声明为 `ngram128-v1`，现在 `route --registry 06_通用尺/注册表_定稿.json --text "…"` 可正常返回命中尺与档位（如「确定性尺 第4档」）。注册表加载时校验 `coord_id.encoder` 与 `spec.encoder_fp` 不一致即拒绝。
- **联合引擎从“只打标签”变为可执行——修复附属引擎不会被自动调用**。新增 `hippo1/joint_engine.py`：此前深度整理写出的 `engine_route` 只是纸面路由建议，没有执行器去调对应附属引擎；本件读取 `engine_route` 与 `engine_cross_routes`，按 `math-principles / numerical-semantic / programmer-common-sense / model-reasoning` 四条通道构造提示，真实提交到用户配置的 OpenAI 兼容 `/chat/completions` 后端。用法：`python -m hippo1.joint_engine --store <*_structured.json> [--dry-run] [--max-calls N] [--out 报告.json]`。后端地址/模型/密钥只从 `HIPPO_JOINT_BASE_URL / HIPPO_JOINT_MODEL / HIPPO_JOINT_API_KEY`（或 `--base-url/--model`）读取；未配置时明确报不可用，不伪造推理。每个调用逐条记录成功/失败与耗时，结果写入独立报告、不回写源仓，属候选推论需人工复核。（吸附层磁铁的自动探测另由 `vectorlib.AutoConfig` 负责，管读数引擎选型，与本件互不相干。）
- **深度整理脚本如实标注职责。** `深度整理/indefinite_integral_structure.cjs` 回写 `engine_routes` 与 `engine_cross_routes`；报告改为说明“本脚本只产出路由标签，不调用模型”。
- **新增回归样本**：`样本/encoder_router_test.py`（声明优先、显式选择、错配拒绝、CLI 实跑）与 `样本/joint_engine_test.py`（本地 HTTP 桩验证真实请求、通道分发、调用上限、跨条目任务、未配置后端报错）。

## v1.2.0（2026-12-25 · MINOR：新增视觉记忆工具链（研究预览））

> 本次新增可选的「视觉记忆」工具链（研究预览，research preview），向后兼容，不改 v1.1 文本整理管线。

- **新增 10 个离线脚本**（`视觉记忆/工具/`）：`pixel_tier`（两图/相邻帧变化档位）、`full_video_tier`（整片档位曲线）、`tier_tree`（候选区段层级）、`tier_calculus`（线性片段与同构归族）、`object_track`（网格随时间的占用变化）、`human_view`（优先查看帧建议）、`text_track`（OCR 文字区域变化，可选依赖）、`rhythm_detect`（周期性运动信号）、`structure_memory`（结构条目入仓与查看计划）、`behavior_read`（运动签名到候选行为类型）。
- **定位**：输出的是画面变化的粗粒度测量与候选线索，不做语义理解或身份判断；语义结论由人或上层模型在看到候选帧后给出。
- **验证状态**：仅在作者构建的六类离线素材上做过内部定性对照，用于检查主线流程是否跑通。**未经大规模测试、独立基准评测或生产环境验证；没有公开的准确率／召回率数据。** 不应作为生产功能或高风险决策依据。
- **已知限制**：非实时；抽帧率、网格、锚点与阈值需要按素材调整；快速剪辑、镜头运动、光照与水面反光会干扰读数；候选标签与归族可能出错；自适应抽帧、档位句翻译器等仍是后续工作；接口未冻结。
- **入口**：`视觉记忆/入门用法.md`。

## v1.1.0（2026-12-22 · MINOR：新增深度整理模式）

本次更新了"一点点"内容：**深度整理模式**——附加能力，不改旧 organize/consult/sleep 管线。

- **语义微积分框架**（随包文档）：极限＝最小引力结构；导数＝极限下变化率；微分＝切分＋线性主部＋余项；积分＝累积还原（不定积分 F(x)+C 消假断点）；做题五步（偏导→二阶导→定上下限→不定积分→语义变换）。算法说明书区分已实现/部分实现/未实现与已知坑，不装完全形式化。
- **三种特殊脚本尺子**：【佳佳/jiajia】尺（density_signal，全程检查器——任何阶段查可整理性）；积分结构（indefinite_integral_structure，未知目标混合库自认原理＋结构边回写仓）；微分组装（differential_assembly，切局部项带完整元数据）。
- **新增脚本 13 个**（`深度整理/` 目录，Node.js 零依赖直跑）：pipeline.cjs 管线编排、to_standard_store.cjs 单向格式转换、gradient_discover / second_derivative / deep_organize / fix_coordinates / chain_reasoning_v2 / chain_gate / partial_recall_test / cut_signal 等。
- **引擎路由标签**：按关键词给条目写出路由建议；v1.2.1 起由 `hippo1.joint_engine` 实际执行（见最新条目）。
- **局部微积分**：多决策/临时决策/场景决策的已有标签直接作为微积分结构贡献被识别，模型无需懂语义数学。
- **修复**：①积分结构不回写→持久化入仓（修前 sleep 空转根因）②organize→consult 格式断层→单向转换器接通 ③浓度档位适配原子级输入 ④text-in-key 仓格式兼容。
- **早期内部探索记录**（历史，非随包可复现的基准）：曾在内部交互会话中用网络公开知识（CRISPR/Git/丝绸之路）做过混合语料探索，其中的推理环节由当时接入的外部模型参与，不是本插件内置能力；现行边界以 v1.2.1 条目与 `深度整理/设计说明书.md` §五、§八为准。
- **长期尺注册示范**（accept 七问全过）：语义微积分/设计架构/工程元认知/工程纪律/架构决策，三认可冻结，尺名即极限名。
- **绘画推理线文档**：现实物理逻辑公理 P1-P9（光影比例定量闸）、模型参数固定推理公理 R1-R10（同题逆光 Anima vs 豆包差分实测）。
- 版本六处同步；脱敏扫描零个人路径。


## 说明对齐真实入口＋全量实测成绩（2026-12-15 夜·修说明）
- **起因**：全新零记忆默认原始模型子代理两轮闭卷＋反事实考验，逻辑理解到位（主干/双层引擎/五档边界/G5 数字指纹豁免等全对），
  但照着旧文档“复制即跑”大面积失败；可读懂性综合 6.5/10（概念≈8，工程上手≈5）。当天按项目决定只修说明与入口提示，不动算法/坐标层/路由行为。
- **入口对齐**：README/总说明书/路由表/SKILL/CONTRIBUTING 把 `hippo.py selftest/ask/serve`、`ingest/status/attach`、
  `--raw/--tidy`、`register --auth` 等上一代 `dsh-hippo1` 的过期示例，改为本包真实入口
  `python -m hippo1.cli <26 子命令>`＋`python setup.py`；`audit/view/sleep` 示例一律显式 `--registry 06_通用尺/注册表_定稿.json`（默认查找漏包内路径的坑写入「已知边界」）。
- **口径统一**：README/总说明书「换编码器＝换坐标系」旧口径改为 v1.28 双层引擎铁律（动锚句/定盘星＝重冻；换吸附磁铁不重冻）；
  五档 consult 灰带改按 `consult.py` 真实分支（未达 gear1/gear2 且 `max(n,s)≥0.30` 即进判定；肌肉答“是”记 gear3 命中，不是纯候选；牌层才是纯候选）；
  路由表 accept 由“六问”改“A1–A7 七问”；命令数统一按 argparse＝**26**（含 cards）；回归项数只归同级 `../dsh-hippo1`。
- **版本对齐**：总说明书标题 `v1.22.0`→`v1.28.0-beta`；`hippo1/__init__.py` `__version__`→`1.28.0-beta`（`02_内核` 同步）；
  `setup.py` 版本对账从 README/meta/CHANGELOG 三处扩到六处（＋总说明书、`hippo1.__version__`、setup.VERSION）。
- **setup 修正**：30 秒上手 INTENTS 全部换成真实可跑命令；[1/5]…[4/5] 进度号修正为 [1/6]…；子命令空跑补 `cards`＝26 个并传 `cwd=HERE`（外部 cwd 不再 ModuleNotFoundError）；控制台强制 UTF-8 输出（防 GBK 打印 ✓ 崩）。
- **逻辑树补注**：澄清“两条主干写路径”与 organize S6 写的是自产库不是 VectorStore 整仓；注明“L11 源码扫描闸”＝纪律＋`formal_check.py` AST 静态机检（非运行时拦截）；回归套件归同级 `../dsh-hippo1`。
- **随包自带样本**：复制 `尺_负荷/尺_情绪/尺_速度/语料.txt` 到 `样本/尺系样本/`，使 read/rooms/lookup/activity/house/accept 示例脱离开发树也能跑。
- **新增全功能参照脚本**：`脚本层/全量实测/run_full_cycle.py`（参数化：`--sessions/--out/--rounds/--limit/--seed/--cards-layer/--consult-query`；
  流程：A 快照→B organize 全量→C merge（API 全量避 Windows 命令行长度上限＋CLI 2 库验通路）→D 建 VectorStore 过闸→E sleep N 轮→F 33 步功能检查→G 抽样看向量；
  只写 --out（拒绝包内目录）、注册表只读、原会话只读；`--rounds 3 --limit 2` 冒烟实测 18.8s 全链跑完（33 步 27 exit0＋6 闸声，抽样 bad=0）。
  **全量复跑**（同 150 档快照、`--rounds 1000`）：墙钟 223.8s；organize 137.4s/0 失败/rows45556/cores2452；merge 1696；建仓喂1640升902拦651（640/4/7）；
  sleep 1000 轮内层 28.712s、外层 31.51s、巡检333、终态生651整902、真重放房129对11937成熟11937；33 步 27 exit0＋同 6 步非零；抽样30/902 bad=0、重算不一致=0——核心计数逐项与首次实测一致。
- **新增实测成绩附册**：`说明书/全功能实测成绩_2026-12-15.md`（说明书/README.md 阅读顺序与 README 文档索引已登记）。
  口径：**“1000 遍”＝ `sleep --rounds 1000` 的睡眠重放轮次，不是 26 命令/33 步各跑 1000 遍**。全流程墙钟 **6 分 25 秒**；1000 轮核心 **28.728s**（CLI 外层 31.61s）；
  150 份会话 39.0MB→organize 0 失败/rows 45556/cores 2452→merge 1696 条→建仓喂 1640 升 902 拦 651→1000 轮收敛 生651/整902、真重放 房129/对11937/成熟11937；
  33 步 27 exit0＋6 步闸声/已知挂账（route 跨宇宙仍失败、audit C3×6、accept 样本尺拒、langcheck 违例、sweep 台账红灯、nerve 未登记）；抽样 30/902 bad=0/重算不一致=0，导出 vec128/vec_sem28 nonfinite=0。
- **脱敏**：成绩附册只留数字与口径，不含本机个人路径、用户名、会话正文片段；参照脚本无写死机器路径（会话目录/输出目录由参数给）；原始账本留本机不随包分发。
- **未动（明确挂账待项目决定）**：route 跨宇宙崩溃修法、`audit/view/sleep` 默认注册表查找补包内候选、场景前缀表补 PNT/TTS/SPC、regrade 是否补 ruler_anchor 机检——均属核心代码改动，本批只写进「已知边界」不改。

## v1.0.2（2026-12-18 · PATCH：修复 npm 发布包打包清单，含新人上手文档修订）
- **版本判据**：修复 v1.0.1 发布 tarball 的打包缺陷（README/文档引用的 37 个链接目标里 29 个不在包内，`setup.py`、`make_demo.py`、`gen_folder_readme.py`、`meta.json`、`说明书/`、`样本/`、`演示/` 等未随包），属发布打包修复 → 按《版本号纪律》只升 **PATCH**：v1.0.1 → **v1.0.2**；README/总说明书/附册标题、SKILL、`setup.VERSION`、`meta.json`、`hippo1.__version__` 六处同步，`package.json` 版本同为 1.0.2。
- **打包清单修复**：`package.json` 的 `files` 补入 `setup.py`、`make_demo.py`、`gen_folder_readme.py`、`meta.json`、`CONTRIBUTING.md`、`版本号纪律.md`、`说明书.md`、`说明书/**/*.md`、`设计文档/**/*.md`、`演示/**/*.html|json|png|md`、`样本/**/*.py|txt|json|md`、`脚本层/**/*.py|md`。说明：`package.json` 本身一直在 tarball 中（npm 强制包含），真正缺的是上述文件。
- **打包实测**：`npm pack` → `dsh-jiajia-hippo1-1.0.2.tgz`（142 个文件、约 533 KB、0 个 `__pycache__`/pyc）；解包到临时目录后 `python setup.py` 全绿（DSH bundle 1.0.2、952 词×9 尺、27 子命令、死链 0、版本串六处一致）、`python -m hippo1.cli litwords --word 月光` 正常、`read --spec 样本/尺系样本/尺_负荷.json --text "他背着行囊，脚步渐渐沉了下去"` 命中负荷轴第 4 档、`node` 加载 `lib/index.js` 正常；37 个文档链接目标全部随包（`说明书/../说明书.md` 为路径归一化误报，文件即 `说明书.md`）。
- 按外部逐行评审修补"新人第一分钟"五处卡点（纯文档/资产，未动代码与版本号）：
  ① 副标题补"坐标"一句大白话注释；② 核心术语"尺"在首次使用前给出一行定义（冻结的主题分类标尺，5 档＋锚句）；③ 三分钟上手四条命令逐条标注**实测预期输出**，read 示例句换成实测能落位的体感句（原示例句"夜班整理要省算力"实测无落位，改为如实说明"无落位是诚实设计不是故障"）；④ 第一屏对齐三套名字（仓库 hippocampus＝内核 hippo1＝插件显示名佳佳的海马体）；⑤ DSH 宿主补官网/GitHub 链接；另加 Windows cmd 中文路径 `chcp 65001` 提示，第一屏新增演示仪表盘真实截图 `演示/仪表盘预览.png`（Edge 无头渲染实测）。

## v1.0.1（2026-12-17 · PATCH：DSH 插件包适配与社区市场收录准备）
- **版本更正（按《版本号纪律》）**：DSH 插件包适配只是向后兼容的打包/兼容补充，不是新核心能力组 → 只应升 **PATCH**：v1.0.0 → **v1.0.1**。早先误升的 v1.1.0 版本号、tag 与 GitHub Release 已撤回，由 v1.0.1 取代；教训已固化进 [`版本号纪律.md`](版本号纪律.md)。
- **版本**：v1.0.0 → **v1.0.1**（PATCH，向后兼容；v1.0.0 已在 GitHub 公开发布；本版新增 DSH Host bundle 形态；README/总说明书/附册标题、SKILL、`setup.VERSION`、`meta.json`、`hippo1.__version__` 六处同步，`package.json` 版本同为 1.0.1）。
- **仓库根目录成为可安装的 DSH Host bundle**：新增 `package.json`（`dsh.bundle.patch=./cordis.patch.yml`，`engines.dsh >=0.3.0-rc.2 <0.4.0-0`，`exports` 含 `.`/`./locale/*.json`/`./icon`，`files` 使用文件类型 glob 只打包运行所需 Python/JSON/MD/JS，不含 `__pycache__`）、`cordis.patch.yml`（insert `tool-hippo1`，name `dsh-jiajia-hippo1`）、`lib/index.js`、`locale/en.json`、`locale/zh.json`、原创 `icon.svg`。
- **可移植 Host 插件**：引擎根默认取已安装 npm 包根目录（`PACKAGE_ROOT`，随包自带 `hippo1/`、`06_通用尺/`、`场景资产/`）；Python 自动探测 `python`/`python3`/`py -3` 与 Windows 常见 Python 安装目录，可用 `HIPPO_PYTHON`/`DSH_HIPPO_PYTHON` 或插件配置 `python` 指定；`root`、`outDir` 均可配置（默认系统临时目录下 `hippo1-output/`）；27 个子命令（含 `litwords`）原样透传；**无任何本机硬编码路径**。
- **实测**：`node --check lib/index.js` 通过；用模拟 DSH context 加载 `apply`，`litwords --word 月光` 返回九维读数、`litwords --self-check` 通过、`consult --help` 返回 `exit=0`、未知命令正确拒绝；`npm pack` 产出 `dsh-jiajia-hippo1-1.0.1.tgz`（83 个文件、压缩约 256KB、无 `__pycache__`），解包后直接加载 `lib/index.js` 再跑上述三个调用同样成功；`setup.py` 新增 DSH bundle 清单检查（name/version/patch/入口/图标/双语 locale）。
- **社区收录准备**：已把仓库 topic 设为 `dsh-plugin` 等 11 个并填写简介；GitHub Release v1.0.1 上传预构建 tarball `dsh-jiajia-hippo1-1.0.1.tgz`；`awesome-dsh-plugin` 的 `category: memory` 收录条目与说明已备好（PR #23780 已提交；仓库创建未满 1 天时 gate 年龄门槛需满 24h 后自动重跑；本仓库未发 npm，用 GitHub Release v1.0.1 tarball 字段）。

## v1.0.0（2026-12-16 · 首个正式版暨首次开源发布）
- **版本定号**：首次对外正式发布定为 **v1.0.0**。此前内部试验号 v1.28.0-beta / v1.28.0 / v1.29.0 均未对外发布、全部作废，不再作为公开版本；README 标题、总说明书标题、逻辑树/神经逻辑层附册标题、SKILL、`setup.VERSION`、`meta.json`、`hippo1/__init__.py __version__` 统一为 **1.0.0**（`02_内核` 同步），`setup.py` 版本六处对账通过。配套 DSH 接口 `dsh-jiajia-hippo1` 同样定为首发 **1.0.0**。
- **开源许可统一为 MIT**：根目录 `LICENSE`（MIT License，Copyright (c) 2026 泯然众）随源包；`meta.json` 的 `license` 由旧稿“私有（佳佳与主人专用）”改为 `MIT`；`LICENSES.md` 顶部明示项目自身为 MIT、该文件只是可选第三方引擎许可台账（核心零第三方模型依赖，不捆绑第三方模型）。
- **词级多维文学尺与预置词库（首发核心新能力）**：随包 `场景资产/文学/词级/` 预置 **`词级文学库.json`（952 个中文文学词的多维标注：6 梯度维＋3 类别维）** 与 **`词级文学尺表.json`（9 把已冻结的词级文学专用尺 `LIT-W-01..09`）**：具身感官度、情绪效价、情绪强度、语体雅俗、抽象层级、动势力度、意象域、感官通道、话语功能。每把尺 `gate.accept` 复测 7/7 通过；`--self-check` 全词逐维读回自身档位自洽。`_build_word_assets.py` 为词库来源＋重建脚本；`README.md` 含使用说明/边界/扩充方法。
- **接入内核与当前 DSH 运行时**：词级读词器内核化为 `hippo1/litwords.py`；`hippo1.cli` 新增第 **27** 个子命令 `litwords`（`--list/--word/--text/--file/--self-check/--json`）；`02_内核/hippo1/` 同步 `cli.py`＋`litwords.py`；`dsh-jiajia-hippo1` 的 `COMMANDS` 加入 `litwords`、工具说明与 systemPrompt 加逐词文学提示。`场景资产/文学/词级/lit_word_rulers.py` 成为薄壳入口（同实现）。词库指纹对 CRLF/LF 归一化，跨平台 checkout（git eol=lf）后冻结指纹一致。
- **同步与集成**：`setup.py` 场景资产自检新增词级检查（952 词、9 尺、运行 `--self-check`）并跑 27 子命令；`场景资产/文学/README.md`、主 `README.md`、`SKILL.md`、`说明书/路由表.md` 均已登记入口。`--self-check` 实测：952 词·9 尺 accept ✓、全词读回自洽；演示句“月光落在旧怀表上，父亲沉默了很久。”→ 11/11 词已收录（100%）；`--word 月光` 输出九维读数。
- **首发基线**（此前 2026-12-15~16 内部整理，未单独发布）：双层引擎与神经信号层；说明对齐真实入口、全功能实测成绩附册与 `run_full_cycle.py` 参照脚本；随包脚本层/样本尺系/结构酶；`dsh-jiajia-hippo1` 用户向插件页文案与 README；GitHub 风格 README 重写；开源发布按流程导出完整 Git 库（清理本机个人路径；历史提交在导出件中重写脱敏；附 bundle 与 zip）。
- **边界**：词级尺为 `scene=文学 / role=domain / grade=temporary` 独立宇宙预置尺，不是通用尺；原有 18 根冻结通用轴、10 把句子级文学通用尺、243 词 `lit_lexicon.json` 未动、不混算。标注为文学描述性初标（非学术定论），多义词取常用文学义项；词库可扩充，改后重跑 builder 更新指纹；未收录词如实报未知不硬猜。

## GitHub 风格 README 重写（2026-12-16）
- **README.md 重写为对外首页**：开头用"聊过就忘/笔记找不到/相似被当成同一件事/角色扮演被当成真事"四类场景说人话，讲清它解决什么问题、适合谁、三分钟上手、典型场景与实测读数；26 子命令与原理压到可折叠的「给开发者和 AI 读者」；技术细节与已知边界保留并链接到 `说明书/`。
- 保留原版全部技术信息入口（总说明书/逻辑树/路由表/实测成绩/贡献/许可），未删功能说明；所有相对链接经 link_check 0 死链。
- **配套 DSH 插件（dsh-jiajia-hippo1 dev.4）文案重写**：`locale/zh.json` 标题改「佳佳的海马体 (hippo1)」、描述缩为 55 字说人话价值；`locale/en.json` 与 `package.json` description 同步；插件 README 改为"它能帮你解决什么/怎么用/使用说明书节选/常见问题/配置/数据与权限/核心原理（想深入再读）"；`lib/index.js` 工具说明与会话 systemPrompt 同步去术语（26 子命令口径，先查再答、带出处、找不到如实说）。版本 1.0.0-dev.3→dev.4；接口行为未改。
- **Git 仓**：目标 Git 仓同步新 README 并重新 `git add -A`；当时仍停在正式 commit 前（新内容只在暂存区，HEAD 仍指旧提交）。

## 文档结构归拢（2026-12-15 夜·项目决定）
- **根级只留 `说明书.md` 为唯一总说明书**；其余说明书全部移入 `说明书/` 文件夹：
  逻辑树说明书、神经逻辑层脚本说明书、附属引擎说明书、功能总览、壳酶脚本说明书、
  功能蛋白质设计说明书、尺子体系权责说明、登记表、路由表（并加 `说明书/README.md` 阅读顺序索引）。
- 总说明书末尾新增 **§32「说明书文件夹（必读要求·放最后）」**：读完总说明书后必须仔细读 `说明书/` 文件夹；
  明列阅读顺序与权重/优先级（冻结通用尺与代码实测最高 → 总说明书总纲 → 说明书/ 附册按序；附册不得越级）。
- README/SKILL/链接体检同步新路径；`样本/link_check.py` 已跟到 `说明书/附属引擎说明书.md` 并加 `说明书` 候选目录；
  `hippo1\cli.py`、`registry.py` 的提示文字改为 `说明书/尺子体系权责说明.md`（内核＋主包副本同 hash）。
- README 文档索引表重写为根级总说明书＋说明书/ 全部附册；
  `说明书.md` §32 的阅读顺序：逻辑树→神经逻辑层→附属引擎→功能总览→壳酶/功能蛋白质→尺子体系/登记表/路由表。

## 修复补丁（2026-12-15·实测暴露问题第一批）
- **organize 不截断**：rows 段文 `p[:180]`→全量；cores `joined[:300]`→全量（修后整篇档案小说 core 531 字符，不再被砍到 300）。
- **CLI sleep 接真重放**：`VectorStore.sleep`（只重过闸）之后追加 `HippoIndex.sleep`＋`LinkStore`，落盘 `<仓>_links.json`，`--json` 增 `replay` 字段（texts/rooms/pairs/mature/links_file…）；1000 轮实测 18 原子：房15/对3/成熟3。
- **CLI consult 接磁铁**：`AutoConfig` 探测定吸附引擎（本机 `qwen3-embedding:0.6b`，1024d）作 `VectorStore.enc`；坐标层 `BuiltinSemEncoder` 定盘星不动；verdict 的引擎名如实标注；灰带仍需判定肌（本机缺位→gear5 交人）。
- 同步副本：本包 `hippo1\{organize.py,cli.py,consult.py}` ≡ `02_内核\hippo1\`。旧快照 `dsh-hippo1`（704 行 cli）未同步。
- 未动坐标层：词/字级绝对坐标覆盖的根因与证据见实测报告 §3.8（动词表/锚粒度＝动坐标层，须项目决定）。
- 新增工作草稿：`设计文档\07_逻辑功能说明_草稿_2026-12-15.md`（记录坐标尺子成长体系 accept→register→freeze→regrade、LEX1 新尺实做、磁铁双层、真重放接入与待测缺口；最终版待全部测试后整理）。
- **临时向量库自动落盘（2026-12-15 夜）**：`cli.py organize` 在用户不额外请求的情况下，同目录自动写
  `<out>_临时向量库_首执.json`（未分解/未过闸 rows 的 vec＋尽可能读出的 coords）与
  `<out>_临时向量库_首轮末.json`（首轮干净 cores 带 coords+vec＋拦截杂质与 blocked 清单）；
  实测整篇档案：首执 13 条(6 条有坐标)、首轮末 干净 2 拦 0；仅只读候选，不入正账。
- **临时向量库接全正交脚本（2026-12-15 夜·`cli.py` main 统一钩子 `_auto_temp_runtime`）**：
  除 organize（另有上述两份专门库）外，每个独立命令执行完都会把本次触及的记忆文本写入统一滚动临时库
  `<HIPPO_HOME|内核>/.hippo_work/临时向量库.jsonl`（`hippo1-temp-runtime/1.0`：cmd/at/encoder/n/with_coords/
  entries[text, vec 28d, coords]）。抽取来源：text/query/name/concept、file/corpus 行、spec 锚句、
  lib 的 cores/items、store 的 items；无文本命令不写。实测 route→1 条(0 坐标)、consult→7 条(6 坐标)。
- **ONNX 回退序列化修复**：Ollama 断线时 AutoConfig 落到 ONNX bge-small-zh，`OnnxEmbedEncoder.encode`
  原返回 numpy float32 → `consult --json` json.dumps TypeError；已转 Python float（embed_engine.py）
  并在 consult.py 把 cn/cs 强转 float。复测 Ollama 离线时 consult 正常出 gear5（bge-small-zh top1 正确 0.586）。
- **结构酶可运行脚本（2026-12-15 夜）**：新增 `hippo1/structure_enzyme.py`（内核+本包同步）——
  把 shell_scan 的 0/1/2/3 正交依赖级（0自声明/1毫无联系/2半依赖/3完全依赖）做成 `classify_shell`、
  `analyze_document`、`shell_chains` 与 CLI `python -m hippo1.structure_enzyme --text/--file`；
  壳链压栈（内向外如 1-1、2-2）、family_key、chains_heavy（≥4 或含2-2-2）。
  实测 7 行样例 level_dist {0:1,1:2,2:2,3:2}、深链 1-1-1；独立脚本未接 organize 主链。
  说明写入《壳酶脚本说明书.md》§1.1–§1.3。
- **文档补进（2026-12-15 夜·项目决定）**：《说明书.md》末尾追加 §31「库 · 功能蛋白质 · 结构酶」摘要；
  《功能总览.md》增 `structure_enzyme.py` 条目（职能：给库用，0/1/2/3 判壳+壳链，让库合法标准）；
  新增《功能蛋白质设计说明书.md》（为什么要有库/为什么叫功能蛋白质/为什么库必须与尺配套标准化/
  为什么结构酶用粗暴正交1/2/3+壳链压栈/为什么主用途是库/其他蛋白质设计通则/边界现状）。
- **补齐神经逻辑层脚本（2026-12-15 夜·发布件核对）**：此前发布件只有内核件（nerve_signals/judge_muscle/
  card_layer/cli cards），脚本层缺失。现将 `12_整理实测\蒸馏管线` 的脱敏版放入
  `脚本层/神经逻辑层/`：`nerve_wiring.py`、`nerve_forge.py`、`distill_loop.py`、`distill_check.py`、
  `pool_two_state.py`（+ 两级 README）。数据根改 `HIPPO_SCRIPT_DATA`（缺省 `工作区/`）；绝对路径、
  个人仓名/方向池默认表、主人口语均已脱敏；`des_check.py` 🟢 167 件全扫六类红线零命中；
  5 脚本 py_compile 全过。未随包：`nerve_audit_mcp_mem.py`/`nerve_mcp_runner_mem.py`（外依 mcp/httpx2/
  vault_tokens+个人端点）、cards_* 一次性个人数据脚本；详见 `发布件核对_2026-12-15` 报告。
  《神经逻辑层脚本说明书.md》表与实际路径/脱敏说明同步。

## 文档补记（2026-12-15·核心原理强调）
- 项目决定：在插件说明里再强调一次——**冻结的通用尺坐标系才是海马体核心算法与机制根基**；
  绝对坐标让每个坐标有自己的独立意义与位置、终结相似度过头的混乱；其他算法与引擎都是磁头（磁铁）。
  已加注于《说明书》总纲、SKILL、README、DSH 接口层（dsh-jiajia-hippo1 dev.3）的
  README／locale 描述／工具描述／会话 systemPrompt 通告。仅文档强调，未动内核与坐标层。

## 历史内测记录（v1.28.0-beta，2026-12-12，未对外发布）
- **双层引擎铁律**（入《尺子体系权责说明》）：坐标层＝builtin-sem
  定盘星，freeze 只锁坐标层；吸附层＝附属引擎链——动锚句＝重冻，
  换磁铁不重冻。仓头字段 coord_engine（钉死）/vec_engine（随环境
  可变）分列，账本跨机互通。
- **OnnxEmbedEncoder 多引擎参数化**（吸附层本地磁铁，可选增强件）：
  bge-small-zh 512d（中文默认，同义 0.709）／all-MiniLM 384d
  （代码/英文场景专用，同义 0.863/跨域 0.170）；首装必须显式
  fetch()——引擎链绝不静默下载；自锚式 SHA256 校验（首下载锁指纹
  再载对账）；onnxruntime 为可选依赖，不装＝完整功能库照常。
- **神经信号层（第二十七层 nerve_signals）**：register(信号,链路)/
  fire(传导留痕，断链如实报)/history(反射弧审计)；CLI 第 25 命令
  nerve；台账三级路径（HIPPO_HOME→件树→包工作区，分发环境不静默
  丢账）；共享 ctx 中继语义。
- **长度守卫与建尺三纪律**（spec.validate）：非记忆场景建尺语料
  等长（极差≤6）且单条≤22 字——28d 均值编码 22 字语义断崖实测
  入宪；冻结区不被新律追溯。
- **许可与选型文档**：LICENSES.md（MIT/Apache 白名单、传染性许可
  排除、边界评估表、磁铁分工设计）＋附属引擎说明书.md（岗位表/
  决策表/三件套接入协议）。
- **修复**：CLI 全体命令 UnboundLocal（函数级 import 遮蔽，--help
  测不出——setup 增设核心命令真跑段）；consult 跨宇宙维度诚实
  （存量 vec 与当前引擎不符即现算）；fire 坏台账自愈（JSONDecode
  不再猝死神经）；ctx falsy 引用陷阱。
- **灰带判定肌肉 judge_muscle（consult gear3 实现侧）**：谱探上任制（qwen3.8→r1:8b→0.5b 探针全对者上任）＋白名单兜底（垃圾答→不确定）＋3正3负探针自证＋校准读数如实档（大模型 0/6 不跟一字约束、探针波动公示）；gear3 验证矩阵全格✓。
- **经验牌层应用环 card_layer（第二十九层）**：牌层补"使用"
  一半——cli cards 磁铁召回候选（报而不裁，dry-run 默认）＋
  --apply 显式写回 reality/count/last_hit（原子写）；机制随包
  数据不随包（--layer 自指）。首战即自指闭环：首批写回的两张
  牌正是"记录验证"族。
- **落盘守门件 folder_guard（第二十八层）**：生成资产入夹纪律的
  机器底线——ensure_dir/safe_write 三重闸（深度≤20 层防无限递归、
  resolve 后越界闸防 ../ 逃逸、symlink 环探测），超闸显式炸不静默；
  随包 folder_guard_test 实测 5/5。
- **设计模式沉淀**（说明书 §15，供接入方复用）：方向自繁殖与
  两态池——孤儿经验＝现有方向的排斥反应，排斥处即矿脉；新方向
  出生只配当猜想（蓝图区只走影子吸附），**身份由验证给，
  不由生成给**。
- **逻辑树说明书（文档件，12-14 增）**：补"运行顺序"视角——
  主干十站数据流（编码→坐标→壳酶→生仓→出口闸→整仓→睡眠→
  活动→五档路由→导出）＋神经信号控制流（fire 传导/代谢环/
  方向繁殖/技能库应用环）＋分层归属表＋三道链路验收题。
  缘起（作者 12-14）：正交不代表逻辑清晰——只看功能总览=看太全
  抓不住线，只看单层=看不全；两种都是逻辑不通，病根相同。
  README"先看这里"与文档群行已联动更新；配套铁律见
  《开发者记忆与经验》可运行性律（PNT 原子 A:2a76ecccf474）。
- **阅读要求入说明书总纲（12-14 项目决定）**：使用本插件必须看完所有
  代码与所有说明书——设计环环相扣，少看任何一件，功能与使用能力
  都会下降。实证附注：同日全功能实测因未读《附属引擎说明书》导致
  磁铁缺装、牌层召回空转；补读后同链一次闭合（详见
  12_整理实测\全功能实测_2026-12-14\README 第四节）。

## v1.23.0（2026-12-11）场景分区与文学通用层
- 主人明令：文学尺体系（10 把）与文学库（lit_lexicon 243 词）升格**通用尺（文学）**，独立场景与记忆 18 轴互不隶属，授权原文留痕文学尺表 auth。
- RulerSpec.scene 字段＋场景前缀机检（LIT-/PRG-，无前缀＝记忆场景）：非记忆场景缺前缀拒、乱挂前缀拒、未知场景拒——情景打架防线（T52 6/6）。
- 权责说明新增第六/七节（场景分区＋机器层对照）；SKILL/README 同步。
- 同日实测链：绕话压力（组织满分/召回3/5→文学层5/5）、tpl_limit 模式决策表（A18/B44/C21）、小说稿暗层探测（伏笔/言行/借词/断言/留白五探测器）。

# 变更日志

## v1.22.0（2026-12-10 夜·仓宪法与分发整容）
- 新增：仓宪法入核（vector_store：稀疏绝对坐标 coords／source 必存／
  links／升格本体随行／G1 坐标真值判）＋audit_items 节律自检（增量每轮
  ＋全量每3轮按轮数触发）＋sleep(rounds) 千轮 3.6s 指纹全等＋view 活
  页面组（总览＋会话下钻＋候处区＋报警样本锚点）＋consult 三引擎五档
  路由（线位实测：字面0.85／语义0.95／灰带0.30→0.5B 判定／静默／交人）。
- CLI 18→22 命令；回归 161→184 测。
- 修复：read() 低覆盖分支全键集（address KeyError 真 bug）；G5 包含型
  重复护栏；S1 v4 媒体 part 留痕；G1 行级标签假升格（14 条实证）。
- 文档：README 门牌/房间模型＋五档表＋仓宪法；说明书升 v1.22（22 命令、
  §13 接线与成因、七断言、184 项）；examples/ 补实；陌生 AI 审计五伤全修。

## v1.21.0
- **organize 六段管线（第十三层）**：会话档案→记忆库。S1 格式适配器自动探测（v1 空壳 message＋chunk block-end／v4 message 带正文＋source.kind 直宣发言者／向量库文本档案），S2 壳栈（结构先于内容），S3 内容五态＋块状态机，S4 话语块聚合，S5 记忆条目（去重 count＝权重），S6 编排。新格式＝新 S1 适配器，六段零改动（三次实战验证）
- **sentinel 六断言（第十四层）**：壳残留/回显残留/节律嫌疑/异体正文/刀口复检/空壳核——报而不裁，人审闭环入口
- **concepts 概念注册表（第十五层）**：四型（地址/参数/自定义/主权），bind/resolve/expand/compress；⟨概念｜路径⟩条目格式权威（parse_entry 单一真相源）；中文概念名＝意图召回字典
- **changelog 变更台账（第十六层）**：append-only，写者≠调用者（actor 机器署名），按文件/线程/时刻反查
- **crossmerge 跨会话提炼（第十七层）**：全局哈希并条、count＝出现会话数（fork 冗余消解、跨会话重复＝最强显著性）、threads 并集、reality 取权重最高
- **现实层（reality）入 S5**：已应用/假设/陈述/发言四值——**看应用链不看声明**（同轮/次轮 tool/call＝已应用）；应用优先于一切身份判定
- **酒馆/前端支持**：status_bar/sys_tavern 壳对、html_inline 行内壳、路0 fiction_mode 档案旗（"虚构剧情/勿作现实记录"自声明）、虚构态判定（剧情台词入账但隔离）；**自包含壳修正**（同行开闭的壳即开即闭不留栈——v1/v4 单行 system-reminder 同患此病，一并治好）
- **编程寻指链路**：意图→字面指针主路（concepts.resolve）→身份→现场（轨迹反查 session+turn+date）→原文，每步物理可寻址
- CLI 新增 5 子命令（organize/sentinel/concepts/changelog/merge），共 17；hippo.py 功能地图与 README 生物对照表同步
- 130 测全绿；zstandard 仅 .zstd 档案需要（可选依赖，缺省报错引导）

## v1.20.0
- S1 coverage 声明：编码器自报词表命中率，低覆盖（<0.3）读数拒发，孤儿原因区分 `low-coverage` 与 `outside-radius`（"看不懂"≠"离锚远"）
- S2 `MemoryVectorLib.search(query, topk)`：召回主路走**编码器原始向量**余弦排序；跨引擎条目跳过并计数（不可比不瞎排）
- S0 `sem_views`/`SemFrameView` 每尺子鉴别子 frame（8 鉴别维＋4 字面锚＋1 残差惩罚维）
- 实证修正两条：投影后重归一化放大非鉴别维噪声（跨尺命中 6→16，弃）；不重归一化同样无效（cosine 自带归一）→ 采残差惩罚维
- 已知边界（如实）：定稿 18 轴锚句在 24 维词表覆盖率近零，子 frame 在其上串读未降（6→11）——S0 在 18 轴生效的前置是词表扩到定稿锚句用词；高覆盖小尺系上机制经测试锁定
- 127 测全过双布局；probe 17 项；pack 运行态清除＋meta 每次刷新

## v1.19.0
- semtable.py：内置语义编码器（零依赖：24 维语义特征表＋部首回退＋4 维字面锚，fp=semtable-v1-28d）
- AutoConfig 降级链升级：ollama-embedding → corpus-semantic → **builtin-sem（语义保底）** → builtin-ngram；无外无库时语义层首次点亮
- 实测：对话 9 句落位 0/9 → 6/9；近义对语义 0.68~0.74 vs 字面 0.00；反义 -0.62；语义层建议 radius 0.495（p50 校准）

## v1.18.0
- config.py：`hippo.config.json` 一个文件管全部（13 层开关＋参数，深合并，首次运行自动落盘完整默认）
- serve.py：前端基础接口 HTTP JSON-RPC（POST /api ＋ GET /api/help 自述；CORS；dispatch 纯函数可单测）
- 修：PKG_ROOT 布局自适应（聚合包/真源双对）；空注册表伪装链堵死（定稿表缺失当场 FileNotFoundError）
- 修：cascade 码系与 highdim when_code 并轨（ORG 模式入方法表）
- 说明书.md 12 章（全部实测示例）；`pack` 命令（打包卫生自动化：清杂项/生成 meta+SKILL/版本一致性校验）

## v1.17.0
- probe_standalone.py：16 层独立点火探针（子模块直接 import ＋ 最小闭环自足 ＋ 计时；基线 16/16 全 ≤60ms）

## v1.16.0
- micro.py：0.5B 高维推理层——节能门（深度整理才点亮）／质量闸（拒偷懒残渣）／升级只传话不写回
- 三态实测：normal / micro_done / escalate

## v1.15.0
- modelrouter.py：模型住进插件（ModelSource 协议 id/available/infer ＋ models/ 目录注册 ＋ 失败换源不断线 ＋ via 追溯）
- playbook：尺子 kind 分种（literal/semantic/code，错种当场拦）＋ highdim 原语
- highdim.py：方法库目录队列（方法＝大模型写的 json，候选并列不独选）；首批三法：正交分解/跨域对标/痕迹剥本体

## v1.14.0
- cascade.py：五步环「整理→识别→压缩→推理→再循环」（词典识别＋规则表推理＋二遍队列 flush_pending）
- 教训固化：识别用词典不用向量（cos 稀释）；码推理用规则表不用向量（前缀稀释）

## v1.13.0
- playbook.py：剧本层（when 界定 / rulers 造尺七问照跑永不进冻结表 / flows 合作编排）
- 正交保护铁证：跑剧本前后定稿注册表字节级不变（有测试）

## v1.12.0
- vectorlib.py：引擎自动配置（ollama-embedding → corpus-semantic → builtin-ngram 保底）
- MemoryVectorLib 永久向量库；export_personal 出口闸门（只有合格＝有房间号才出仓）
- VectorLibRouter 外库接入（VectorSource 协议 has/encode/fp；导出格式＝接入格式）

## v1.11.x
- replay.py 睡眠重放层：HippoIndex 矩阵引擎（100 遍 33.5ms ≈ 8600×）／weights 偏心重放／
  LinkStore count 消化＋decay/wake（dormant≠删除）／house2 双层入住四闸／subtitle·semantic_of·carry 合作三件套
- 独立审计修复：原子写（tmp+replace）／propose 四修／sleep weights 长度校验／MAX_ROOM 截断／空房子根因点名

