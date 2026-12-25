# -*- coding: utf-8 -*-
"""hippo1 —— 海马体 V1 · 坐标系统（大房子 · 三种尺 · 递归造房子）

设计依据结构：

  ① **通用尺**（role="axis"，像 xyz）→ 建大房间/容器，给向量绝对坐标。
     它同时是**给尺子住的、给尺子意义的坐标**（`ruler_coord` 拿它给每把尺定位），
     由人钦定且冻结，**不许被自动扩张**。
  ② **专用尺**（role="domain"）→ 暴力遍历切分逻辑单元，按距离吸附整理。
  ③ **衍生尺**（role="derived"）→ 为孤儿另造的新房子；它给的**只是这把尺自己的
     绝对坐标**（配冻结原点＝父坐标），只在本 frame 内有效。

硬纪律：

  · **标准向量＝房子**：锚句所在即房间，坐标尺与域尺给出的房间号**都算入住**
    （"通用尺子还是要有标准向量，理解为这个地方有房子，不然怎么吸附"）。
  · **距离一刀切**：吸附判定只看 `distance(=sin) <= radius`；cos 不进判定，只作方向记录。
  · **没有软归属**：无 margin、无 pending、无 top1 投票——超半径就是不在，没有灰色地带。
  · **不硬塞**：读不出的保持孤儿态（身份＝物理出处 + 距离剖面），不降门槛硬塞。
  · **frame 隔离**：衍生尺不许进 root，通用轴不许进子房子（混用直接 raise）。
    否则"将来多次无关轴绝对会让向量或者 ai 失去真正方向，以为自己上在通用尺子下的向量"。
  · **A7 尺定位**：新立的衍生尺若在通用轴上读得出坐标 ⇒ 本该归并，拒绝另立。
  · **注册制**（`Registry`）：尺子要把**名字/概念登记进通用房子**才可被调用
    （整理／推理／熔炼）；个人需求可 `owner="personal"` 自己玩自己的（独立 frame）。
    注册的**根本理由是防"语义相似过头错乱"**——两把尺太像时必须有通用轴作第三方参照
    把它们分开，分不开就拒绝登记（R4 可区分），绝不留下一对无法区分的尺。
  · **活动层与坐标层分层**（`activity`）：推理／熔炼／尺间信息组织属于**活动**，
    可以用 cos、排序、余量、聚类；但产物一律是候选与结论，**永不写回坐标层**。
    旧海马体"向量打架"的病根就是活动结果反过来决定房间号——分层后那些机制全部合法。
"""
from __future__ import annotations

__version__ = "1.2.1"   # 2026-12-16 首个正式版定号 1.0.0 并对外发布；2026-12-17 DSH 插件包适配升 PATCH 1.0.1（误升的 1.1.0 已撤回）；2026-12-18 打包清单修复升 PATCH 1.0.2；2026-12-26 PATCH 1.2.1：编码器真路由修复＋联合推理执行器

from .activity import (COVARY_R, ORTHOGONAL_R, infer, preplay, propose,  # noqa: F401
                       relate, smelt)
from .semtable import (BuiltinSemEncoder, SemFrameView,  # noqa: F401
                       sem_views)
from .config import Config
from .serve import COMMANDS as SERVE_COMMANDS, dispatch, serve
from .modelrouter import (  # noqa: F401
    ModelRouter, OllamaMicro, OpenAICompatMicro, load_model_sources)
from .cascade import (ACT_LEX, CODE_RULES, VERDICT, cascade, compress,  # noqa: F401
                      flush_pending, reason_code, scan_actions)
from .highdim import (candidates as hd_candidates, describe_candidates,  # noqa: F401
                      load_methods, register as hd_register)
from .micro import is_deep, micro_available, micro_organize  # noqa: F401
from . import organize  # noqa: F401  第十三层：会话档案→对话记忆六段管线
from .organize import blocks, classify, events, memory, shells  # noqa: F401
from .sentinel import check as sentinel_check  # noqa: F401
from .sentinel import verdict as sentinel_verdict  # noqa: F401
from .concepts import ConceptRegistry  # noqa: F401
from . import changelog  # noqa: F401  第十六层：文件变更台账（append-only）
from . import suspects  # noqa: F401  第十八层：疑似结构隔离区（收而不显）
from . import intent  # noqa: F401  第十九层：意图文件（前缀护缓存）
from .vector_store import VectorStore, audit_items  # noqa: F401  第二十一层：向量存储管理库（容器守＋宪法循环检查）
from .view import store_html  # noqa: F401  第二十三层呈现件：活仓实时视图
from .consult import consult, LINE_LITERAL, LINE_SEM, LINE_NOISE  # noqa: F401  第二十四层：调用分档路由
from . import sweep  # noqa: F401  第二十二层：全山巡检（每层自扫一条令）
from .router_table import (PointerUnresolvable, resolve_endpoint,  # noqa: F401
                           resolve_path)  # 第二十层：唯一地址入口
from .playbook import build_rulers, describe, load_playbook, run as playbook_run
from .vectorlib import (AutoConfig, JsonLibAdapter, MemoryVectorLib,  # noqa: F401
                        VectorLibRouter)
from .gating import CONSOLIDATE_OPS, MODES, Gate  # noqa: F401
from .replay import (MATURE_COUNT, CorpusSemanticEncoder, HippoIndex,  # noqa: F401
                     LinkStore, VectorCache, carry, house2, route_layer,
                     semantic_of, subtitle, sweep)
from .encoder import (DIM, INVARIANTS, Encoder, NGramEncoder, cosine, grams,  # noqa: F401
                      invariance, normalize)
from .gate import accept  # noqa: F401
from .house import (MAX_DEPTH, MIN_CLUSTER, TOL, build_houses,  # noqa: F401
                    cluster_orphans, derived_spec, flatten, mutual_ok)
from .read import (coord_id, invariant_report, ladder, project, read,  # noqa: F401
                   read_many, read_rooms, read_vec, ruler_coord)
from .registry import SCHEMA, Registry, RegistryEntry  # noqa: F401
from . import report  # noqa: F401  呈现层：默认说人话，--json 才吐全量证据
from .spec import (COS45, COS_BLUR, ROLES, SIN45, RulerSpec, SpecError,  # noqa: F401
                   nearest)
from .store import (ROOT_FRAME, address, coord_givers, lookup,  # noqa: F401
                    lookup_room, room_key, room_short, split_roles)

__all__ = [
    "DIM", "INVARIANTS", "Encoder", "NGramEncoder", "cosine", "grams",
    "invariance", "normalize",
    "COS45", "COS_BLUR", "SIN45", "ROLES", "RulerSpec", "SpecError", "nearest",
    "read", "read_vec", "ruler_coord", "read_many", "read_rooms", "coord_id",
    "ladder", "project", "invariant_report",
    "accept", "address", "lookup", "lookup_room", "room_key", "split_roles",
    "coord_givers", "ROOT_FRAME", "room_short",
    "build_houses", "flatten", "cluster_orphans", "derived_spec", "mutual_ok",
    "Registry", "RegistryEntry", "SCHEMA",
    "relate", "infer", "smelt", "propose", "preplay", "COVARY_R",
    "ORTHOGONAL_R", "report",
    "Gate", "MODES", "CONSOLIDATE_OPS",
    "sweep", "VectorCache", "LinkStore", "CorpusSemanticEncoder", "HippoIndex",
    "route_layer", "house2", "subtitle", "semantic_of", "carry", "MATURE_COUNT",
    "AutoConfig", "MemoryVectorLib", "VectorLibRouter", "JsonLibAdapter",
    "load_playbook", "build_rulers", "describe", "playbook_run",
    "cascade", "compress", "flush_pending", "reason_code",
    "ACT_LEX", "CODE_RULES", "VERDICT", "scan_actions",
    "hd_candidates", "hd_register", "load_methods", "describe_candidates",
    "organize", "events", "shells", "classify", "blocks", "memory",
    "micro_available", "micro_organize", "is_deep",
    "ModelRouter", "OllamaMicro", "OpenAICompatMicro", "load_model_sources",
    "BuiltinSemEncoder", "sem_views", "SemFrameView",
    "Config", "serve", "dispatch", "SERVE_COMMANDS",
    "MAX_DEPTH", "TOL", "MIN_CLUSTER",
    "__version__",
]


# 第二十六层·服务管理层（v1.25）
from .engine_manager import EngineManager
from .embed_engine import OllamaEmbedEncoder, BailianEmbedEncoder, OnnxEmbedEncoder
from .nerve_signals import register as nerve_register, fire as nerve_fire, history as nerve_history
from .store_manager import StoreManager
from .memory_manager import MemoryManager
