r"""semtable.py —— 内置语义编码器（零依赖：纯数据表＋查表运算）

设计原理：
  · 语义＝特征。文本向量不靠外部模型/服务/语料，靠**冻结的语义特征表**：
    24 个正交语义维度（-1..1），核心字/词逐条标注，未标注字走部首语义回退；
  · 词表由大模型标注生成、随包分发——运行期零网络零模型，确定性可复现；
  · 末尾 4 维为字面锚（n-gram 指纹前 4 维），保证同义不同指的句子可分；
  · fp = "semtable-v1-28d"：与 ngram128-v1、corpsem 并列为第三个坐标系。

维度定义（dim: 负极 ↔ 正极）：
  0 具体↔抽象  1 无主体↔能动  2 静↔动  3 负↔正  4 过去↔未来
  5 小↔大     6 少↔多       7 慢↔快  8 轻↔重  9 柔↔硬
 10 冷↔热     11 简单↔复杂  12 乱↔序 13 变↔稳 14 表↔深
 15 个体↔集体 16 他↔自      17 情绪  18 认知  19 交流
 20 动作      21 时间        22 空间  23 评价
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Dict, List

from .encoder import NGramEncoder

DIM = 28
name = "builtin-sem"

# ── 核心字词表：token → {维度: 值}（未列维度＝0）──
LEXICON: Dict[str, Dict[int, float]] = {
    # 抽象/结构/系统
    "原理": {0: .95, 14: .8, 11: .7, 18: .6},
    "逻辑": {0: .85, 12: .8, 14: .6, 18: .7},
    "系统": {0: .7, 11: .8, 12: .8, 15: .6},
    "结构": {0: .6, 11: .7, 12: .8},
    "规则": {0: .6, 12: .85, 3: .1, 13: .6},
    "秩序": {12: .95, 13: .7, 3: .5},
    "混乱": {12: -.9, 13: -.7, 3: -.6},
    "变化": {13: -.85, 2: .7, 4: .4},
    "稳定": {13: .9, 2: -.5},
    "正交": {0: .8, 11: .6, 12: .8},
    "抽象": {0: .95, 14: .7},
    "字面": {0: -.8, 14: -.7},
    "语义": {0: .75, 18: .7, 19: .6},
    "记忆": {18: .9, 4: -.5, 14: .5},
    "整理": {2: .6, 12: .8, 20: .7},
    "推理": {18: .9, 2: .3},
    "判断": {18: .8, 23: .6, 2: .4},
    "分类": {18: .7, 12: .7},
    "坐标": {22: .85, 12: .6},
    "空间": {22: .95},
    "时间": {21: .95},
    "速度": {7: .9, 21: .5},
    # 感知/情绪/主体
    "风": {2: .7, 9: -.7, 22: .5, 0: -.3},
    "轻": {8: -.9, 9: -.7, 3: .3},
    "重": {8: .9, 9: .7, 3: -.3},
    "快": {7: .9, 2: .5},
    "慢": {7: -.9},
    "冷": {10: -.9}, "热": {10: .9},
    "软": {9: -.85}, "硬": {9: .85},
    "大": {5: .85}, "小": {5: -.85},
    "多": {6: .85}, "少": {6: -.85},
    "深": {14: .9}, "浅": {14: -.8},
    "新": {4: .8, 13: -.5}, "旧": {4: -.8, 13: .5},
    "前": {4: .6, 22: .4}, "后": {4: -.6, 22: -.4},
    "人": {1: .9, 15: -.4, 17: .4},
    "自我": {16: .95, 17: .5},
    "情绪": {17: .95, 14: .4},
    "感觉": {17: .7, 18: .5, 0: -.5},
    "想": {18: .8, 2: .3},
    "说": {19: .9, 2: .5},
    "写": {19: .7, 20: .7},
    "读": {18: .7, 19: .6, 20: .5},
    # 动作/状态
    "做": {20: .9, 2: .7},
    "行": {20: .8, 2: .6},
    "动": {2: .95}, "静": {2: -.9},
    "开": {2: .6, 13: -.4}, "关": {2: -.6, 13: .4},
    "走": {20: .85, 2: .7, 22: .4},
    "拿": {20: .85, 8: .3},
    "托": {20: .8, 8: .5},
    "拂": {20: .6, 8: -.8, 9: -.7},
    "吹": {20: .7, 2: .6},
    "过": {4: -.4, 22: .3},
    # 评价/真伪
    "好": {3: .85, 23: .85}, "坏": {3: -.85, 23: -.85},
    "对": {3: .6, 23: .7, 12: .4}, "错": {3: -.6, 23: -.7},
    "真": {14: .6, 23: .6}, "假": {14: -.6, 23: -.6},
    "美": {3: .8, 23: .9},
    "重要": {23: .8, 5: .5},
    "必须": {13: .5, 23: .4},
    # 事物/载体
    "物": {0: -.8, 1: -.7},
    "事": {0: -.6, 2: .4},
    "字": {19: .6, 0: -.7},
    "词": {19: .6, 0: -.6},
    "句": {19: .5, 0: -.5},
    "文": {19: .6},
    "书": {18: .6, 19: .6, 0: -.4},
    "图": {22: .6, 19: .4},
    "码": {12: .7, 19: .5},
    "数": {6: .6, 12: .5},
    "点": {5: -.7, 22: .3},
    "线": {22: .6, 5: .3},
    "面": {22: .7, 5: .5},
    "体": {11: .5, 15: .5},
    "水": {0: -.7, 9: -.7, 22: .3},
    "火": {10: .85, 2: .5},
    "石": {9: .85, 8: .6},
    "木": {0: -.6, 13: .3},
    "金": {9: .7, 0: -.5},
    "光": {2: .4, 10: .3, 22: .4},
    "声": {19: .6, 2: .4},
    "电": {2: .6, 7: .6},
    # 虚词/功能（低语义，接近零向量但留一点时态/情态）
    "的": {}, "了": {4: -.3}, "是": {12: .2}, "在": {22: .4, 21: .3},
    "不": {3: -.4}, "要": {2: .4}, "可": {1: .3}, "能": {1: .5},
    "会": {1: .4}, "就": {}, "都": {6: .5}, "也": {}, "很": {5: .3},
    "这": {22: .3}, "那": {22: -.3}, "它": {1: -.5}, "他": {1: .6, 16: -.4},
    "们": {15: .8}, "个": {15: -.6}, "之": {}, "与": {15: .4},
    "和": {15: .4, 3: .2}, "或": {}, "但": {13: -.3}, "而": {},
}

# ── 部首语义回退（未标注的字按部首给弱特征）──
RADICAL_FALLBACK: Dict[str, Dict[int, float]] = {
    "氵": {9: -.5, 22: .3}, "讠": {19: .6}, "忄": {17: .6}, "心": {17: .6, 18: .4},
    "扌": {20: .6}, "手": {20: .6}, "足": {20: .5}, "走": {20: .6}, "辶": {2: .5, 22: .4},
    "口": {19: .5}, "目": {18: .4}, "耳": {18: .4}, "日": {21: .5}, "月": {21: .4},
    "木": {0: -.4}, "火": {10: .5}, "钅": {9: .5}, "石": {9: .5}, "纟": {11: .4},
    "竹": {19: .3}, "雨": {10: -.4, 2: .3}, "土": {0: -.5}, "艹": {13: -.4},
    "鸟": {2: .5}, "鱼": {2: .4}, "车": {2: .5, 7: .4}, "门": {22: .4},
    "页": {18: .3}, "页": {18: .3}, "力": {8: .5}, "刀": {9: .5},
    "宀": {22: .3, 13: .3}, "广": {5: .5}, "白": {3: .3}, "色": {22: .3},
    "食": {0: -.4}, "金": {9: .5}, "言": {19: .6}, "革": {13: -.4},
    "衣": {0: -.4, 22: .3}, "贝": {23: .4}, "马": {7: .5}, "鬼": {3: -.4},
}

_RAD1 = {k: v for k, v in RADICAL_FALLBACK.items()}


def _tokenize(text: str) -> List[str]:
    """最长匹配：先双字词，后单字。"""
    toks, i, n = [], 0, len(text)
    while i < n:
        if i + 1 < n and text[i:i + 2] in LEXICON:
            toks.append(text[i:i + 2]); i += 2
        else:
            toks.append(text[i]); i += 1
    return toks


def _word_vec(tok: str) -> List[float]:
    v = [0.0] * 24
    if tok in LEXICON:
        for d, val in LEXICON[tok].items():
            v[d] = val
        return v
    # 单字部首回退：取该字命中部首的弱特征（部首表以单字键代表整部）
    for rad, feat in _RAD1.items():
        if len(rad) == 1 and rad == tok:
            for d, val in feat.items():
                v[d] = val * 0.6
            break
    else:
        # 查不到：给极小的"未知语义"标记，保持零向量近邻性（不硬编造）
        pass
    return v


class BuiltinSemEncoder:
    """内置语义编码器：24 维语义特征均值 ＋ 4 维字面锚 = 28 维。

    词表扩展走正交通道（不改动内置 LEXICON）：
    `semtable_lexicon.json` 随包数据文件加载并入**实例**（多实例互不污染）；
    扩展指纹计入 fp——词表变＝向量内容变，缓存/向量库按 fp 自动隔离，
    杜绝"旧向量配新词表"的静默错配。缺文件静默跳过，坏文件留痕。
    """

    name = "builtin-sem"
    dim = DIM
    fp = "semtable-v1-28d"

    def __init__(self, lexicon_path=None):
        import hashlib
        self._ngram = NGramEncoder()
        self._cache: Dict[str, List[float]] = {}
        self.lex: Dict[str, Dict[int, float]] = dict(LEXICON)
        self.lex_extra = 0
        self.lex_error = None
        path = Path(lexicon_path) if lexicon_path else (
            Path(__file__).resolve().parent / "semtable_lexicon.json")
        if path.is_file():
            try:
                ext = json.loads(path.read_text(encoding="utf-8"))
                assert isinstance(ext, dict)
                for w, feats in ext.items():
                    self.lex[w] = {int(k): float(x) for k, x in feats.items()}
                self.lex_extra = len(ext)
                tag = hashlib.md5(
                    path.read_bytes()).hexdigest()[:6]
                self.fp = f"{self.fp}+lex{self.lex_extra}-{tag}"
            except Exception as e:            # 坏文件不静默：标记并留痕
                self.lex_error = type(e).__name__

    def encode(self, text: str) -> List[float]:
        if text in self._cache:
            return self._cache[text]
        toks = [t for t in self._tokenize(text) if not t.isspace()]
        if not toks:
            return [0.0] * DIM
        acc = [0.0] * 24
        for t in toks:
            wv = self._word_vec(t)
            for d in range(24):
                acc[d] += wv[d]
        sem = [a / len(toks) for a in acc]
        ng = self._ngram.encode(text)
        vec = sem + [ng[0], ng[1], ng[2], ng[3]]        # 4 维字面锚
        nrm = math.sqrt(sum(x * x for x in vec)) or 1.0
        vec = [x / nrm for x in vec]
        self._cache[text] = vec
        return vec

    # ── S1 覆盖率声明：词表命中 token 占比 ──
    # "看不懂这句"与"离锚很远"是两回事：低覆盖句子不该被当成"远"，
    # 而是引擎自报"这句我大多不认识"——读数拒发，孤儿原因如实区分。
    MIN_COVERAGE = 0.3

    def coverage(self, text: str) -> float:
        # 指针与标点都不算知识缺口（视图实测三连教训）：
        # ① 路径/拉丁名/数字＝名字不是生词，先摘出；
        # ② 分母只数汉字段——全角标点（冒号引号逗号）既不是词、
        #    也不该截词，旧版把"，""："当未知单字计入，正常中文
        #    被系统性冤枉成低覆盖（#20 缺词表 122 个多为标点）。
        body = re.sub(r"[A-Za-z0-9_\\/:.\-]+", " ", text)
        toks: List[str] = []
        for seg in re.findall(r"[\u4e00-\u9fff]+", body):
            toks.extend(t for t in self._tokenize(seg) if not t.isspace())
        if not toks:
            # 无汉字段：拉丁词（路径/名字/代码）＝指针无缺口；
            # 纯奇符（ⅧΩΨΦ）＝中文词表读不懂，如实低覆盖（T31）。
            return 1.0 if re.search(r"[A-Za-z]", text) else 0.0
        return sum(1 for t in toks if t in self.lex) / len(toks)

    def _sem24(self, text: str) -> List[float]:
        return self.encode(text)[:24]

    def _tokenize(self, text: str) -> List[str]:
        """最长匹配：先双字词（本实例词表），后单字。"""
        toks, i, n = [], 0, len(text)
        while i < n:
            if i + 1 < n and text[i:i + 2] in self.lex:
                toks.append(text[i:i + 2]); i += 2
            else:
                toks.append(text[i]); i += 1
        return toks

    def _word_vec(self, tok: str) -> List[float]:
        v = [0.0] * 24
        if tok in self.lex:
            for d, val in self.lex[tok].items():
                v[d] = val
            return v
        for rad, feat in _RAD1.items():      # 部首回退（全局表，弱信号）
            if len(rad) == 1 and rad == tok:
                for d, val in feat.items():
                    v[d] = val * 0.6
                break
        return v


class SemFrameView:
    """每尺子鉴别子 frame（S0）：把 28 维投影到"这把尺区别于全局"的维度。

    选维依据＝本尺锚句均值向量对全局锚句均值的逐维偏离，取 top-k；
    偏离全零（词表覆盖不足）→ 回退全 24 维并标 framed=False（如实降级）。
    投影后重归一化：尺与尺在各自 frame 里互不共享判据维度——
    共用 28 维空间串读 50/153 的正交性塌陷由此机械修复。
    """

    def __init__(self, dims, base, framed: bool = True, mid: str = ""):
        self.dims, self.base, self.framed = dims, base, framed
        self.name = f"builtin-sem:{mid}" if mid else "builtin-sem:frame"
        self.fp = base.fp + ("+frame" if framed else "+fallback")
        self.dim = len(dims) + 1          # ＋残差惩罚维（与 encode 输出一致）

    def encode(self, text: str) -> List[float]:
        v = self.base.encode(text)
        sub = [v[d] for d in self.dims]
        # 实证结论（S0 初版实验）：投影后重归一化把非鉴别维噪声放大，
        # 跨尺串读 6→16。正解＝**残差惩罚**：附加一维 frame 外分量范数。
        # 本尺锚句的意义集中在鉴别维上（残差小），无关句 frame 外分量大
        # （残差大）——cosine 归一化后残差维自然压低跨尺相似度。
        sq_in = sum(x * x for x in sub)
        sq_all = sum(x * x for x in v)
        residual = math.sqrt(max(0.0, sq_all - sq_in))
        return sub + [residual]

    def coverage(self, text: str) -> float:
        return self.base.coverage(text)


def sem_views(specs, base: BuiltinSemEncoder, k: int = 8) -> Dict[str, SemFrameView]:
    """批量构建：{尺id: 子frame 视图}。确定性可复现，不碰冻结注册表。"""
    per = {}
    for sp in specs:
        acc = [0.0] * 24
        for a in sp.anchors.values():
            v = base._sem24(a)
            for d in range(24):
                acc[d] += v[d]
        n = max(1, len(sp.anchors))
        per[sp.id] = [x / n for x in acc]
    glob = [0.0] * 24
    for m in per.values():
        for d in range(24):
            glob[d] += m[d]
    ng = max(1, len(per))
    glob = [g / ng for g in glob]
    views = {}
    for sp in specs:
        diff = [abs(per[sp.id][d] - glob[d]) for d in range(24)]
        if max(diff) <= 1e-9:                     # 全零偏离：降级回退
            dims = list(range(24)) + [24, 25, 26, 27]
            views[sp.id] = SemFrameView(dims, base, framed=False, mid=sp.id)
            continue
        top = sorted(range(24), key=lambda d: -diff[d])[:k]
        views[sp.id] = SemFrameView(sorted(top) + [24, 25, 26, 27], base,
                                    framed=True, mid=sp.id)
    return views
