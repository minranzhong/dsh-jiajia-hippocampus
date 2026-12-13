
## v1.28.0-beta（2026-12-12·双层引擎与神经信号层）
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
