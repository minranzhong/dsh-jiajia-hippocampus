r"""concepts.py —— 第十五层·概念绑定注册表

任务线程整理好之后的正题：把"名字"升成"概念"——
  · 地址绑定（kind=address）：主仓根/备份区/成品区/桌面… ↔ 具体路径族；
  · 参数绑定（kind=param）：dsh web 端口 ↔ 3090/3080；
  · 自定义概念（kind=custom）：插件全家桶/向量缓存族/opencode 教训源——
    用户与佳佳自铸的词，绑定其指称实体集；
  · 主权术语（kind=sovereignty）：归化/合龙/红绿灯/防腐/微内核/全家桶
    ——1.0 时代的合成词，第四课标签方言的正名收编（一词一定义，
      定义即宪则条款摘要）。

接口三件套（全机械，零推理）：
  resolve(text) → 命中的概念列表（别名最长优先，纯字面匹配）；
  expand(concept) → {aliases, rids, definition}（概念→实体/条目反查）；
  bind(...) → 登记/更新一条绑定（命名结晶的落库口）。

下游：条目概念指针压缩（读出时按绑定还原）、按概念检索、
跨会话共用一本字典（63 文件放大时地址自动并族）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Optional

PKG = Path(__file__).resolve().parent
DEFAULT_BIND = PKG / "concepts_bind.json"

# 经验条目格式 ⟨概念｜路径⟩ 的权威定义在本模块（单一真相源）。
ENTRY_RE = re.compile(r"⟨([^｜⟩]+)(?:｜([^⟩]+))?⟩")


def parse_entry(text: str):
    """条目文本→(中文概念名, 路径/别名)。谁定义格式谁提供解析。"""
    m = ENTRY_RE.search(text)
    if not m:
        return "", ""
    return m.group(1), m.group(2) or m.group(1)


class ConceptRegistry:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else DEFAULT_BIND
        self.concepts: List[dict] = []
        if self.path.is_file():
            self.concepts = json.loads(
                self.path.read_text(encoding="utf-8"))["concepts"]

    # ── 登记（命名结晶落库口）──
    def bind(self, concept: str, aliases: List[str], kind: str = "custom",
             rids: List[int] = None, definition: str = "",
             thread: str = "") -> dict:
        for c in self.concepts:
            if c["concept"] == concept:
                c["aliases"] = sorted(set(c["aliases"]) | set(aliases))
                if rids:
                    c["rids"] = sorted(set(c.get("rids", [])) | set(rids))
                c["definition"] = definition or c.get("definition", "")
                return c
        rec = {"concept": concept, "aliases": sorted(set(aliases), key=len,
                                                     reverse=True),
               "kind": kind, "rids": rids or [], "definition": definition,
               "thread": thread}
        self.concepts.append(rec)
        return rec

    def save(self) -> None:
        self.path.write_text(
            json.dumps({"fp": "concepts-v1", "concepts": self.concepts},
                       ensure_ascii=False, indent=1), encoding="utf-8")

    # ── 命中：文本→概念（别名最长优先，字面匹配零推理）──
    def resolve(self, text: str) -> List[str]:
        hits = []
        low = text.lower()
        for c in self.concepts:
            for a in c["aliases"]:
                if a.lower() in low:
                    hits.append(c["concept"])
                    break
        return hits

    # ── 展开：概念→实体/条目（检索与压缩的解码口）──
    def expand(self, concept: str) -> Optional[dict]:
        for c in self.concepts:
            if c["concept"] == concept:
                return c
        return None

    # ── 压缩：文本中的地址别名→概念指针（读出时按 expand 还原）──
    def compress(self, text: str) -> str:
        out = text
        for c in sorted(self.concepts, key=lambda x: -max(
                len(a) for a in x["aliases"])):
            if c["kind"] != "address":
                continue
            for a in c["aliases"]:
                if a.lower() in out.lower():
                    out = re.sub(re.escape(a), f"⟨{c['concept']}⟩",
                                 out, flags=re.I)
        return out
