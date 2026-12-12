r"""modelrouter.py —— 模型路由：小模型住进插件（内置打底＋目录注册＋优雅降级）。

设计目标：推理源不得硬编码在代码里，也不得依赖插件外部服务存在——
管线必须在插件**内部**接续。与 vectorlib 同构（协议＋目录注册＋路由），
同构即熟悉，学一套就会两套。

  · **ModelSource 协议**：id() / available() / infer(prompt) ——
    任何小模型实现三方法即可入册；
  · **目录＝注册队列**：`models/*.json` 落盘即注册（内置 ollama 打底，
    外部 llama.cpp/LMStudio/vLLM 等 OpenAI 兼容端点一行配置入册）；
    id 唯一拒重、disabled 跳过、坏文件留痕；
  · **ModelRouter 路由**：按 priority 逐个试；infer 失败自动换源；
    全不可用返回 None 由调用方（micro）走升级路径——优雅降级不崩。

冲突排查支持：每个结果带 via（用了哪个源），可查可追。
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import List, Optional


class OllamaMicro:
    """内置形态：本机 Ollama 的小模型（默认 qwen2.5:0.5b）。"""

    def __init__(self, mid: str, model: str = "qwen2.5:0.5b",
                 url: str = "http://127.0.0.1:11434", priority: int = 0):
        self.mid, self.model, self.url, self.priority = mid, model, url, priority

    def id(self) -> str:
        return self.mid

    def available(self, timeout_s: float = 1.5) -> bool:
        try:
            with urllib.request.urlopen(f"{self.url}/api/tags",
                                        timeout=timeout_s) as r:
                tags = json.loads(r.read())
            return any(self.model in m.get("name", "")
                       for m in tags.get("models", []))
        except Exception:
            return False

    def infer(self, prompt: str, timeout_s: float = 60.0) -> Optional[str]:
        payload = {"model": self.model,
                   "messages": [{"role": "user", "content": prompt}],
                   "stream": False,
                   "options": {"temperature": 0.1, "num_ctx": 2048,
                               "num_predict": 160}}
        try:
            req = urllib.request.Request(f"{self.url}/api/chat",
                                         data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout_s) as r:
                return json.loads(r.read()).get("message", {}).get("content", "")
        except Exception:
            return None


class OpenAICompatMicro:
    """外部注册形态：任何 OpenAI 兼容端点（llama.cpp server/LMStudio/vLLM…）
    ——外面 0.5B 复制一个 json 进 models/ 就入册。"""

    def __init__(self, mid: str, model: str, base_url: str,
                 api_key: Optional[str] = None, priority: int = 10):
        self.mid, self.model, self.base = mid, model, base_url.rstrip("/")
        self.api_key, self.priority = api_key, priority

    def id(self) -> str:
        return self.mid

    def available(self, timeout_s: float = 2.5) -> bool:
        try:
            req = urllib.request.Request(f"{self.base}/models")
            if self.api_key:
                req.add_header("Authorization", f"Bearer {self.api_key}")
            with urllib.request.urlopen(req, timeout=timeout_s) as r:
                data = json.loads(r.read())
            names = str(data)
            return self.model in names or not data.get("data")  # 无列表也算可达
        except Exception:
            return False

    def infer(self, prompt: str, timeout_s: float = 60.0) -> Optional[str]:
        payload = {"model": self.model, "messages":
                   [{"role": "user", "content": prompt}],
                   "temperature": 0.1, "max_tokens": 200}
        try:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            req = urllib.request.Request(f"{self.base}/chat/completions",
                                         data=json.dumps(payload).encode(),
                                         headers=headers)
            with urllib.request.urlopen(req, timeout=timeout_s) as r:
                d = json.loads(r.read())
            return d["choices"][0]["message"]["content"]
        except Exception:
            return None


def load_model_sources(models_dir) -> List:
    """目录即注册队列：models/*.json 每个一条模型源；disabled/坏文件留痕。"""
    out, skipped = [], []
    seen = set()
    for p in sorted(Path(models_dir).glob("*.json")):
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError) as e:
            skipped.append({"file": p.name, "why": type(e).__name__})
            continue
        if m.get("disabled"):
            continue
        mid = m.get("id")
        if not mid or mid in seen:          # 冲突防护：id 唯一
            skipped.append({"file": p.name, "why": "缺 id 或 id 重复"})
            continue
        seen.add(mid)
        kind = m.get("type")
        try:
            if kind == "ollama":
                from .router_table import resolve_endpoint
                out.append(OllamaMicro(mid, m.get("model", "qwen2.5:0.5b"),
                                       m.get("url") or "http://"
                                       + resolve_endpoint("ollama端点"),
                                       m.get("priority", 0)))
            elif kind == "openai_compat":
                out.append(OpenAICompatMicro(mid, m["model"], m["base_url"],
                                             m.get("api_key"),
                                             m.get("priority", 10)))
            else:
                skipped.append({"file": p.name, "why": f"未知 type: {kind}"})
        except KeyError as e:
            skipped.append({"file": p.name, "why": f"缺字段 {e}"})
    load_model_sources.last_skipped = skipped
    out.sort(key=lambda s: s.priority)
    return out


class ModelRouter:
    """路由：内置优先逐个试；infer 失败自动换源——管线在插件内部接续。"""

    def __init__(self, sources: List):
        self.sources = list(sources)

    @classmethod
    def from_dir(cls, models_dir) -> "ModelRouter":
        return cls(load_model_sources(models_dir))

    def pick(self):
        for s in self.sources:
            if s.available():
                return s
        return None

    def infer(self, prompt: str, timeout_s: float = 60.0):
        for s in self.sources:                    # 按优先级，失败换源不断线
            if s.available():
                raw = s.infer(prompt, timeout_s=timeout_s)
                if raw:
                    return s.id(), raw
        return None, None

    def status(self) -> List[dict]:
        return [{"id": s.id(), "type": type(s).__name__,
                 "priority": s.priority, "available": s.available()}
                for s in self.sources]
