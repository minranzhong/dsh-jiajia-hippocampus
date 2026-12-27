# hippo1

内核包（27 层全在此）：坐标读数/仓与闸/整理管线/壳酶/双层引擎/三管理器/神经信号。层→文件对照见包根《README.md》层地图与《1.0版本说明书.md》各节。

## 文件清单（自动生成本段，重跑 gen_folder_readme 刷新）

| 文件 | 说明 |
|---|---|
| `__init__.py` | hippo1 —— 海马体 V1 · 坐标系统（大房子 · 三种尺 · 递归造房子 |
| `activity.py` | activity.py —— 活动层：推理 / 熔炼 / 尺间信息组织 |
| `card_layer.py` | card_layer.py —— 经验牌层机制件（第二十九层·应用环 |
| `cascade.py` | cascade.py —— 触发环：整理→识别→压缩→推理→再循环。 |
| `changelog.py` | changelog.py —— 第十六层·变更台账（文件版本演变轨迹 |
| `cli.py` | cli.py —— 命令行入口：accept / read / rooms / lookup / house / register / re |
| `concepts.py` | concepts.py —— 第十五层·概念绑定注册表 |
| `concepts_bind.json` | hippo1-concepts-v1 |
| `config.py` | config.py —— 一个 json 管全部功能：hippo.config.json |
| `consult.py` | consult.py —— 第二十四层·调用分档路由（项目约定（12-10 |
| `crossmerge.py` | crossmerge.py —— 第十七层·跨会话提炼（海马体自己合并，佳佳只决策修改 |
| `embed_engine.py` | embed_engine.py —— Ollama embedding 真引擎（第二十六层·引擎补装 |
| `encoder.py` | encoder.py —— 编码器接口与零依赖实现（海马体 V1 |
| `encoder_router.py` | encoder_router.py — 编码器真路由（坐标读数的磁头选择 |
| `engine_manager.py` | engine_manager.py —— 引擎管理器（第二十六层·服务管理层 |
| `enzyme.py` | enzyme.py —— 第十二层·催化酶（壳酶：低覆盖文本里挖高频未知结构词→抗原→表位归并→酶/翻译/potency；实验原料，生产低覆 |
| `folder_guard.py` | folder_guard.py —— 落盘守门件（第二十八层·防无限递归建夹 |
| `gate.py` | gate.py —— 验收算法闸：这把尺能不能用（问尺，不问模型 |
| `gating.py` | gating.py —— T2 状态层：胆碱能门控两态（生物原理翻译清单 T2 |
| `highdim.py` | highdim.py —— 高维整理层：方法库目录队列（方法由大模型撰写 |
| `house.py` | house.py —— 递归造房子：接住 |
| `intent.py` | intent.py —— 第十九层·意图文件（后台佳佳的自主调用胶囊 |
| `joint_engine.py` | joint_engine.py — 联合推理执行器（深度整理引擎路由的真正落点 |
| `judge_muscle.py` | judge_muscle.py —— 灰带判定肌肉（consult gear3 的实现侧 |
| `litwords.py` | litwords.py —— 词级多维文学尺读词器（内核版；随包预置词库，零外部依赖 |
| `memory_manager.py` | memory_manager.py —— 记忆管理器（第二十六层·服务管理层 |
| `micro.py` | micro.py —— 小模型层：0.5B 高维分类器（深度整理才点亮 |
| `modelrouter.py` | modelrouter.py —— 模型路由：小模型住进插件（内置打底＋目录注册＋优雅降级 |
| `nerve_signals.py` | nerve_signals.py —— 第二十七层：神经信号脚本层（项目约定（12-12 |
| `organize.py` | organize.py —— 第十三层·整理管线（会话档案 → 对话记忆，六段正交 |
| `playbook.py` | playbook.py —— 剧本层：自定义尺子体系与合作方式的声明式配置。 |
| `pointers.json` | 列表数据 |
| `read.py` | read.py —— 读数：报房间号 + 看人在不在（最小逻辑单元 |
| `registry.py` | registry.py —— 尺子注册表：把 |
| `replay.py` | replay.py —— 睡眠重放层：向量缓存、双层编码、高频遍历消化。 |
| `report.py` | report.py —— 呈现层：说人话，不堆三角读数 |
| `router_table.py` | router_table.py —— 第二十层·路由表运行时解析器（唯一地址入口 |
| `semtable.py` | semtable.py —— 内置语义编码器（零依赖：纯数据表＋查表运算 |
| `semtable_lexicon.json` | （读取失败） |
| `sentinel.py` | sentinel.py —— 第十四层·画像哨兵（organize 输出的算术体检 |
| `serve.py` | serve.py —— 前端基础接口：给开发者的手动输入界面（HTTP JSON-RPC |
| `shell_rules_ext.json` | 列表数据 |
| `spec.py` | spec.py —— 尺的定义（冻结三件：锚集 / 刻度 / 原点 |
| `store.py` | store.py —— 上架：先建容器坐标，再暴力遍历吸附（**全程不用软归属** |
| `store_manager.py` | store_manager.py —— 向量库管理器（第二十六层·服务管理层 |
| `structure_enzyme.py` | structure_enzyme.py —— 结构酶（壳酶机械层 · 可运行版 v1，2026-12-15 新写 |
| `suspects.py` | suspects.py —— 第十八层·疑似结构隔离区（未被识别格式的候补间 |
| `suspects_log.json` | hippo1-suspects-v1 |
| `sweep.py` | sweep.py —— 第二十二层·全山巡检（每层自己高效遍历，一条令全山跑 |
| `vector_store.py` | vector_store.py —— 第二十一层·向量存储管理库（项目约定：容器守，不参数守 |
| `vectorlib.py` | vectorlib.py —— 向量基建三件套：引擎自动配置、永久记忆库、外库路由。 |
| `view.py` | view.py —— 活仓实时视图（第二十三层呈现件，项目约定（12-10 |

<!-- 清单段自动生成，勿手改；重跑 gen_folder_readme 刷新 -->
