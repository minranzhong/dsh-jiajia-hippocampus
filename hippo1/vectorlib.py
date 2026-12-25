r"""vectorlib.py —— 向量基建三件套：引擎自动配置、永久记忆库、外库路由。

设计目标：分发件不得要求用户自建向量基础设施——引擎、缓存、准入
全部随包自带并自动配置，开箱即完整。

  ① `AutoConfig` —— 首次运行自动探测选引擎，写 `vector_engine.json`：
       ollama-embedding（本机服务可达且有 embedding 模型）
       → corpus-semantic（包内/指定路径有语义库 json）
       → builtin-ngram（保底，永远能跑）。
     降级链最后一格保证"不存在装好但跑不起来"；探测结果带理由，可查可改。

  ② `MemoryVectorLib` —— 永久记忆向量库（原子写落盘）：
     入仓全收（每条带 quality：房间号/归属尺/引擎指纹），
     `export_personal()` **只放合格（有房间号）的记忆出仓**——
     闸门设在出口而非仓内：不合格的不删除，留下继续被重放消化。

  ③ `VectorLibRouter` —— 外库接入接口（VectorSource 协议：has/encode/fp）：
     `attach(name, json路径或对象)` 即接入海马体体系；
     个人库导出格式＝接入格式——出去还能接回来（双向同一协议）。
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Dict, List, Optional

from .encoder import NGramEncoder
from .replay import CorpusSemanticEncoder, _atomic_write


class AutoConfig:
    """自动配置：探测 → 选引擎 → 落盘；已有配置直接复用（幂等）。"""

    def __init__(self, config_path: Path, package_dir: Path):
        self.config_path = Path(config_path)
        self.package_dir = Path(package_dir)

    def _probe_ollama(self) -> Optional[str]:
        import urllib.request
        try:
            req = urllib.request.Request("http://127.0.0.1:11434/api/tags")
            with urllib.request.urlopen(req, timeout=0.4) as r:
                tags = json.loads(r.read())
            for m in tags.get("models", []):
                low = m.get("name", "").lower()
                if any(k in low for k in ("embed", "bge", "m3", "minilm")):
                    return m["name"]
        except Exception:
            return None
        return None

    def _find_corpus(self) -> Optional[Path]:
        for cand in (self.package_dir / "registry" / "语义库.json",
                     self.package_dir / "registry" / "标准向量_语义_corpus.json"):
            if cand.is_file():
                return cand
        return None

    def _probe_bailian(self) -> bool:
        """云端 embedding 路探测：环境有钥即算可达（真验证在 engine()）。"""
        import os
        return bool(os.environ.get("BAILIAN_API_KEY")
                    and os.environ.get("BAILIAN_BASE_URL"))

    def configure(self, force: bool = False) -> dict:
        if self.config_path.is_file() and not force:
            return json.loads(self.config_path.read_text(encoding="utf-8"))
        choice, why, extra = "builtin-sem", "内置语义特征表（零依赖，永远可用）", None
        model = self._probe_ollama()
        if model:
            choice, why, extra = "ollama-embedding", f"本机服务可达（{model}）", model
        elif self._probe_bailian():
            choice, why = "ollama-embedding", "本机 embedding 缺位，云端 embedding 环境在位（engine() 内自动落 BailianEmbedEncoder）"
        corpus = self._find_corpus()
        if corpus is not None and choice == "builtin-sem":
            choice, why, extra = "corpus-semantic", f"包内语义库 {corpus.name}", str(corpus)
        conf = {"engine": choice, "reason": why, "extra": extra,
                "chain": ["ollama-embedding", "onnx-embed（本地磁铁，有缓存才用）",
                          "bailian-embedding（云，充值后自动入档）",
                          "corpus-semantic", "builtin-sem（语义保底）",
                          "builtin-ngram（字面保底）"],
                "coord_layer": "builtin-sem 定盘星：freeze 只锁坐标层；换吸附引擎不重冻",
                "configured_at": time.strftime("%Y-%m-%d %H:%M")}
        _atomic_write(self.config_path, json.dumps(conf, ensure_ascii=False, indent=1))
        return conf

    def engine(self):
        """按配置返回 Encoder 实例（VectorSource 协议同源）。"""
        conf = self.configure()
        if conf["engine"] == "corpus-semantic" and conf.get("extra"):
            return CorpusSemanticEncoder(Path(conf["extra"]))
        if conf["engine"] == "ollama-embedding":
            from .embed_engine import OllamaEmbedEncoder
            try:
                e = OllamaEmbedEncoder(model=conf.get("extra") or "bge-m3")
                if e.health()["ok"]:
                    return e
            except Exception:
                pass
            # 吸附层第二档：本地 ONNX 磁铁（有缓存才用——绝不静默下载；
            # 首装＝显式 OnnxEmbedEncoder.fetch()，双层引擎 12-12 定案）
            from .embed_engine import OnnxEmbedEncoder
            if OnnxEmbedEncoder.available():
                try:
                    return OnnxEmbedEncoder()
                except Exception:
                    pass
            # 本机 embedding 不可用 → 试云端（密钥由环境注入，不私存）
            from .embed_engine import BailianEmbedEncoder
            b = BailianEmbedEncoder()
            if b.health()["ok"]:
                return b
            # 两路皆不可用：落语义保底（不是字面——主读数链=sem 定案）
            from .semtable import BuiltinSemEncoder
            return BuiltinSemEncoder()
        if conf["engine"] == "builtin-sem":
            from .semtable import BuiltinSemEncoder
            return BuiltinSemEncoder()
        from .semtable import BuiltinSemEncoder
        return BuiltinSemEncoder()   # 兜底也走语义（字面 ngram 只作对比引擎）


class MemoryVectorLib:
    """海马体永久记忆向量库：全收，但出口有闸——只有合格记忆出得了仓。"""

    def __init__(self, path: Path, enc):
        self.path = Path(path)
        self.enc = enc
        self.fp = getattr(enc, "fp", getattr(enc, "name", "?"))
        self.data: Dict[str, dict] = {}
        if self.path.is_file():
            d = json.loads(self.path.read_text(encoding="utf-8"))
            self.data = d.get("items", {})

    def admit(self, text: str, level=None, ruler=None) -> dict:
        """入仓＝全收（不合格也留档，供 house/熔炼再消化），quality 如实记。"""
        vec = self.enc.encode(text)
        self.data[text] = {"vec": [round(float(x), 5) for x in vec],
                           "engine": self.fp,
                           "vec_engine": self.fp,   # 吸附层（随环境可变）
                           "coord_engine": "semtable-v1-28d",  # 坐标层（钉死随 freeze）
                           "level": level, "ruler": ruler,
                           "qualified": level is not None,
                           "since": time.strftime("%Y-%m-%d")}
        return self.data[text]

    def save(self) -> None:
        _atomic_write(self.path, json.dumps(
            {"schema": "hippo1-memory-vectorlib/1.0", "engine": self.fp,
             "items": self.data}, ensure_ascii=False))

    def qualified(self) -> List[str]:
        return [t for t, it in self.data.items() if it.get("qualified")]

    def search(self, query: str, topk: int = 10, qualified_only: bool = False):
        """S2 召回主路：**编码器原始向量**余弦排序（非 profile——
        profile 是无符号"贴不贴锚"谱，判别力与编码器准确度成反比）。
        同引擎指纹才可比：换过编码器的旧条目跳过并计数。"""
        qv = self.enc.encode(query)
        hits, skipped = [], 0
        for text, it in self.data.items():
            if it.get("engine") != self.fp:
                skipped += 1
                continue
            if qualified_only and not it.get("qualified"):
                continue
            v = it.get("vec") or []
            num = sum(a * b for a, b in zip(qv, v))
            da = math.sqrt(sum(a * a for a in qv)) or 1.0
            db = math.sqrt(sum(b * b for b in v)) or 1.0
            hits.append((text, round(num / (da * db), 4),
                         it.get("level"), it.get("qualified")))
        hits.sort(key=lambda x: -x[1])
        return {"candidates": hits[:topk], "lib_size": len(self.data) - skipped,
                "engine_mismatch_skipped": skipped}

    def export_personal(self, dest: Path, owner: str = "default") -> dict:
        """**出口闸门**：只有合格（有房间号）的记忆进个人向量库。
        导出格式＝VectorLibRouter 接入格式——出去还能接回来。"""
        out = {t: {"vec": it["vec"], "level": it["level"], "ruler": it["ruler"]}
               for t, it in self.data.items() if it.get("qualified")}
        _atomic_write(Path(dest), json.dumps(
            {"schema": "hippo1-personal-vectorlib/1.0", "owner": owner,
             "engine": self.fp, "exported_at": time.strftime("%Y-%m-%d %H:%M"),
             "items": out}, ensure_ascii=False))
        return {"exported": len(out), "held_back": len(self.data) - len(out),
                "dest": str(dest)}


class JsonLibAdapter:
    """把个人库/外库 json 包成 VectorSource 协议（has/encode/fp/dim）。"""

    def __init__(self, path: Path):
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        raw = d.get("items", d)
        self.m: Dict[str, List[float]] = {}
        for k, v in raw.items():
            vec = v.get("vec") if isinstance(v, dict) else v
            if isinstance(vec, list) and len(vec) >= 2:
                self.m[k] = vec
        self.dim = len(next(iter(self.m.values()))) if self.m else 0
        self.name = "jsonlib"
        self.fp = f"jsonlib-{Path(path).stem}-n{len(self.m)}"

    def has(self, text: str) -> bool:
        return text in self.m

    def encode(self, text: str) -> List[float]:
        v = self.m.get(text)
        if v is None:
            return [0.0] * self.dim
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]


class VectorLibRouter:
    """向量库路由接口：任何实现了 has/encode/fp 的库都能 attach 进海马体体系。"""

    def __init__(self, registry=None):
        self.libs: Dict[str, object] = {}
        self.rulers: Dict[str, str] = {}   # 库名→配套尺（无尺不得接入）
        self.registry = registry           # 给了注册表就校验尺在册

    def attach(self, name: str, source, ruler: str = "") -> dict:
        """外库接入（项目约定（12-11））：**必须带配套尺**——任何标准向量库
        进海马体入册都要有配套尺子登记过，无尺不入库（库是房间，尺是门牌，
        没有门牌的房间进不了体系）。"""
        if not str(ruler).strip():
            return {"ok": False, "name": name,
                    "reason": "无配套尺——外库必须声明配套尺名（ruler=，"
                              "且该尺须已在注册表登记）"}
        if self.registry is not None and \
                self.registry.call(str(ruler).strip()) is None:
            return {"ok": False, "name": name,
                    "reason": f"配套尺『{ruler}』未在注册表登记——"
                              "登记过的尺才是尺，字符串不是"}
        if isinstance(source, (str, Path)):
            source = JsonLibAdapter(Path(source))
        for attr in ("has", "encode", "fp"):
            if not hasattr(source, attr):
                return {"ok": False, "name": name,
                        "reason": f"缺 {attr} —— 外库必须实现 VectorSource 协议"}
        self.libs[name] = source
        self.rulers[name] = str(ruler).strip()
        return {"ok": True, "name": name, "fp": getattr(source, "fp", "?"),
                "ruler": self.rulers[name]}

    def detach(self, name: str) -> bool:
        return self.libs.pop(name, None) is not None

    def lookup(self, text: str) -> List[str]:
        """这条记忆在哪些库里有向量。"""
        return [n for n, lib in self.libs.items() if lib.has(text)]

    def encode_via(self, text: str, prefer: Optional[str] = None) -> Optional[List[float]]:
        order = ([prefer] if prefer else []) + [n for n in self.libs if n != prefer]
        for n in order:
            lib = self.libs.get(n)
            if lib and lib.has(text):
                return lib.encode(text)
        return None
