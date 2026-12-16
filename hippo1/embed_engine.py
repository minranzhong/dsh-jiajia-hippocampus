r"""embed_engine.py —— Ollama embedding 真引擎（第二十六层·引擎补装）

千问定案"先锁引擎再建尺"的落地件：bge-m3（1024 维真语义空间）
经 Ollama /api/embed 编码。fp 按**实际维度与模型名**写，不猜。
接口与内核引擎协议对齐：encode(text)->list[float]、fp、coverage
（embedding 无词表概念，coverage 恒 1.0——S1 闸对它天然放行，
 长度守卫由 spec.validate 承担，bge 自身吃 8k token 无稀释断崖）。
失败显式抛（Ollama 离线/模型缺失），不静默降级成 ngram。
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path


class OllamaEmbedEncoder:
    name = "ollama-embed"

    def __init__(self, model: str = "bge-m3", base: str = "http://127.0.0.1:11434",
                 instruct: str | None = None, mrl_dim: int | None = None):
        self.model = model
        self.base = base.rstrip("/")
        # qwen3 系官方用法（12-13 文档消化）：query 侧带
        # "Instruct: <task>\nQuery:<q>" 前缀、document 侧裸文本；
        # 本参数＝"此实例是 query 侧编码器"，文档侧另建无 instruct
        # 实例。instruct 进 fp＝换宇宙（存 vec 不可跨混）。
        # mrl_dim（12-14 接，官方 MRL 客户端实现）：前导维截断＋
        # L2 重归一；仅 qwen3 系等 MRL 模型可用；进 fp＝换宇宙。
        self.instruct = instruct
        self.mrl_dim = mrl_dim
        self._cache: dict[str, list[float]] = {}
        self._fp = None                      # 首次编码后按实际维度定

    @property
    def fp(self) -> str:
        if self._fp is None:
            v = self.encode("指纹锚")
            tag = "+ins" if self.instruct else ""
            tag += f"+mrl{self.mrl_dim}" if self.mrl_dim else ""
            self._fp = f"ollama-{self.model}-{len(v)}d{tag}"
        return self._fp

    @property
    def dim(self) -> int:
        tail = self.fp.split("-")[-1].split("+")[0]   # 剥 +ins/+mrl 标签
        return int(tail.rstrip("d"))

    def encode(self, text: str) -> list[float]:
        if text in self._cache:
            return self._cache[text]
        payload = text
        if self.instruct:
            payload = f"Instruct: {self.instruct}\nQuery:{text}"
        body = json.dumps({"model": self.model, "input": payload}).encode()
        req = urllib.request.Request(self.base + "/api/embed", body,
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read())
        vec = d["embeddings"][0]
        if not isinstance(vec, list) or not vec:
            raise RuntimeError(f"embedding 空返回（{self.model}）")
        if self.mrl_dim:
            if self.mrl_dim >= len(vec):
                raise ValueError(
                    f"mrl_dim {self.mrl_dim} ≥ 原维 {len(vec)}——"
                    f"MRL 只降不升")
            vec = vec[:self.mrl_dim]
            norm = sum(x * x for x in vec) ** .5
            if norm > 1e-12:
                vec = [x / norm for x in vec]
        self._cache[text] = vec
        return vec

    def coverage(self, text: str) -> float:
        return 1.0                           # 真语义空间无词表盲区

    def health(self) -> dict:
        try:
            v = self.encode("健康检查")
            return {"ok": True, "model": self.model, "dim": len(v)}
        except Exception as e:
            return {"ok": False, "reason": f"{type(e).__name__}: {e}"}


class BailianEmbedEncoder:
    """百炼 embedding 云路线（本机 ollama 目录 ACL 损坏时的等价引擎）。
    接口与 OllamaEmbedEncoder 同协议；fp 按实际维度定，不猜。"""

    name = "bailian-embed"

    def __init__(self, model: str = "text-embedding-v3"):
        import os
        self.model = model
        # 密钥与 base 走调用方环境/内核配置，本件不私存
        self.key = os.environ.get("BAILIAN_API_KEY", "")
        self.base = (os.environ.get("BAILIAN_BASE_URL", "") or "").rstrip("/")
        self._cache: dict[str, list[float]] = {}
        self._fp = None

    @property
    def fp(self) -> str:
        if self._fp is None:
            v = self.encode("指纹锚")
            self._fp = f"bailian-{self.model}-{len(v)}d"
        return self._fp

    def encode(self, text: str) -> list[float]:
        if text in self._cache:
            return self._cache[text]
        if not self.key or not self.base:
            raise RuntimeError("BAILIAN_API_KEY/BASE_URL 未注入（不私存密钥）")
        url = self.base.replace("/chat/completions", "") + "/embeddings"
        if not url.endswith("/embeddings"):
            url = url + "/embeddings"
        body = json.dumps({"model": self.model, "input": text,
                           "encoding_format": "float"}).encode()
        req = urllib.request.Request(url, body,
                                     {"Content-Type": "application/json",
                                      "Authorization": "Bearer " + self.key})
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read())
        vec = d["data"][0]["embedding"]
        self._cache[text] = vec
        return vec

    def coverage(self, text: str) -> float:
        return 1.0

    def health(self) -> dict:
        try:
            v = self.encode("健康检查")
            return {"ok": True, "model": self.model, "dim": len(v)}
        except Exception as e:
            return {"ok": False, "reason": f"{type(e).__name__}: {e}"}


class OnnxEmbedEncoder:
    """吸附层第二档（哥哥 12-12 双层引擎定案）：本地 ONNX bge-small-zh。

    坐标层定盘星＝builtin-sem 不随本件变——**换磁铁不重冻**；
    本件只影响吸附动作（聚类/联想/导航）质量。
    设计：构造只吃已有缓存（引擎链绝不静默下载 24MB——磁铁不会
    自己出现）；首下载必须显式 fetch()；校验＝自锚式（首下载锁
    SHA256 入 cache.json，此后再载对账；官方 API 不吐 sha256，
    如实记"一致性锚"非"官方锚"）；onnxruntime 为可选依赖——
    没装的用户拿完整功能库，装了的人吸附变聪明，两边账本互通。
    """
    name = "onnx-embed"
    fp = "onnx-bge-small-zh-512d"          # 实例化按 engine 覆盖
    # 引擎档案（均 MIT 可捆绑，见 LICENSES.md；磁铁按场景分工·哥哥改判）
    ENGINES = {
        "bge-small-zh": {          # 中文记忆库默认磁铁
            "sub": "",             # 根目录（兼容首建缓存）
            "repo": "https://hf-mirror.com/Xenova/bge-small-zh-v1.5"
                    "/resolve/main",
            "files": {"vocab.txt": "vocab.txt",
                      "onnx/model_quantized.onnx": "model_quantized.onnx"},
            "fp": "onnx-bge-small-zh-512d"},
        "minilm": {                # 代码/英文场景专用磁铁
            "sub": "minilm",
            "repo": "https://hf-mirror.com/Xenova/all-MiniLM-L6-v2"
                    "/resolve/main",
            "files": {"vocab.txt": "vocab.txt",
                      "onnx/model_quantized.onnx": "model_quantized.onnx"},
            "fp": "onnx-minilm-L6-v2-384d"},
    }
    CACHE_DIR = Path.home() / ".hippo1" / "embed_cache"

    def __init__(self, engine: str = "bge-small-zh",
                 cache_dir: Path | None = None, fetch: bool = False):
        prof = self.ENGINES[engine]
        self.engine = engine
        self.fp = prof["fp"]
        self._prof = prof
        self.dir = Path(cache_dir or self.CACHE_DIR) / prof["sub"]
        if not self.available(engine, cache_dir):
            raise RuntimeError(
                f"onnx 磁铁[{engine}]缓存未就绪（缺模型或 onnxruntime 未装）"
                "——显式 OnnxEmbedEncoder.fetch() 首跑下载，引擎链不静默拉")
        if fetch:
            self._download()
        self._verify()
        self._load_vocab()
        self._load_model()

    @classmethod
    def available(cls, engine: str = "bge-small-zh",
                  cache_dir: Path | None = None) -> bool:
        prof = cls.ENGINES[engine]
        d = Path(cache_dir or cls.CACHE_DIR) / prof["sub"]
        if not (d / "model_quantized.onnx").is_file():
            return False
        try:
            import onnxruntime  # noqa: F401
            return True
        except ImportError:
            return False

    @classmethod
    def fetch(cls, engine: str = "bge-small-zh",
              cache_dir: Path | None = None) -> dict:
        """显式首跑下载（装磁铁是用户/主人的动作，不是链的自动行为）。"""
        prof = cls.ENGINES[engine]
        o = object.__new__(cls)
        o.engine = engine
        o.fp = prof["fp"]
        o._prof = prof
        o.dir = Path(cache_dir or cls.CACHE_DIR) / prof["sub"]
        o.dir.mkdir(parents=True, exist_ok=True)
        return o._download()

    def _download(self) -> dict:
        import hashlib
        import urllib.request
        ledger = self.dir / "cache.json"
        led = json.loads(ledger.read_text("utf-8")) if ledger.is_file() else {}
        got = {}
        for remote, local in self._prof["files"].items():
            dst = self.dir / local
            if not dst.is_file():
                req = urllib.request.Request(f"{self._prof['repo']}/{remote}",
                                             headers={"User-Agent": "Mozilla/5.0"})
                tmp = dst.with_suffix(dst.suffix + ".tmp")
                with urllib.request.urlopen(req, timeout=600) as r, \
                        open(tmp, "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                tmp.rename(dst)
                led[local] = hashlib.sha256(dst.read_bytes()).hexdigest()
            got[local] = led.get(local, "")[:16]
        ledger.write_text(json.dumps(led, indent=1), "utf-8")
        return {"cached": str(self.dir), "sha256_anchor": got}

    def _verify(self):
        import hashlib
        ledger = self.dir / "cache.json"
        if not ledger.is_file():
            return
        for local, sha in json.loads(ledger.read_text("utf-8")).items():
            f = self.dir / local
            if f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest() != sha:
                raise RuntimeError(
                    f"吸附引擎缓存损坏：{local} 与首下载一致性锚不符——"
                    "删缓存目录重新 fetch（换磁铁不重冻，但磁铁必须完好）")

    def _load_vocab(self):
        self._vocab = {tok: i for i, tok in enumerate(
            (self.dir / "vocab.txt").read_text("utf-8").splitlines())}

    def _load_model(self):
        import onnxruntime as ort
        self._sess = ort.InferenceSession(
            str(self.dir / "model_quantized.onnx"),
            providers=["CPUExecutionProvider"])

    def _tokenize(self, text: str, maxlen: int = 128):
        unk, cls, sep, pad = (self._vocab.get("[UNK]", 100),
                              self._vocab.get("[CLS]", 101),
                              self._vocab.get("[SEP]", 102), 0)
        ids = [cls]
        for ch in text.lower():
            if ch.isspace():
                continue
            ids.append(self._vocab.get(ch, unk))
            if len(ids) >= maxlen - 1:
                break
        ids.append(sep)
        mask = [1] * len(ids)
        return ids + [pad] * (maxlen - len(ids)), mask + [0] * (maxlen - len(mask))

    def encode(self, text: str) -> list[float]:
        ids, mask = self._tokenize(text)
        feed = {}
        for i in self._sess.get_inputs():
            if i.name == "input_ids":
                feed[i.name] = [ids]
            elif i.name == "attention_mask":
                feed[i.name] = [mask]
            else:
                feed[i.name] = [[0] * len(ids)]
        out = self._sess.run(None, feed)[0][0]
        dim = len(out[0])
        vec, tot = [0.0] * dim, sum(mask)
        for ti, m in enumerate(mask):
            if m:
                for d in range(dim):
                    vec[d] += out[ti][d]
        vec = [v / max(1, tot) for v in vec]
        nrm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [float(v / nrm) for v in vec]   # 2026-12-15 修：ONNX 输出 float32，必须归 Python float，否则 consult --json 序列化 TypeError

    @property
    def coverage(self) -> float:
        return 1.0


if __name__ == "__main__":
    enc = OllamaEmbedEncoder()
    h = enc.health()
    print("健康:", h)
    if h["ok"]:
        from math import sqrt

        def cos(a, b):
            d = sum(x * y for x, y in zip(a, b))
            return d / (sqrt(sum(x * x for x in a)) *
                        sqrt(sum(y * y for y in b)) or 1)
        # 稀释断崖复测：bge 空间里长度是否无害
        core = "他说这是猫蹬倒的花盆"
        tail = core + "，后来大家都知道了这件事并且做了记录，虽然当时没有人看见全过程但是证据都在那里了"
        c = cos(enc.encode(core), enc.encode(tail))
        print(f"长度免疫验证: 同义长短句 cos = {c:.3f}"
              f"（查表空间此值 0.314，bge 应显著更高）")
        # 无关句塌缩复测
        s = ["门开着", "茶凉了", "下雨了", "猫在睡"]
        L = [x + "，窗外的风把晾在外面的衣服吹得摇摇晃晃，屋里的灯还亮着但是没有人" for x in s]
        vs = [enc.encode(x) for x in L]
        avg = sum(cos(vs[i], vs[j]) for i in range(4) for j in range(i + 1, 4)) / 6
        print(f"长句塌缩验证: 无关长句平均 cos = {avg:.3f}"
              f"（查表空间 0.892，bge 应显著更低）")
