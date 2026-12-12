r"""T2 海马入仓炉模板（佳佳写法骨架，出处 script_digest/mem_digest 真件）

用法：改 SOURCES → python 新件.py。纪律：空壳注册表显式炸/入仓必携
source 文件:行号/coords 入仓即铸/过闸拦由全记/活视图配套。
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "02_内核"))
from hippo1 import BuiltinSemEncoder, NGramEncoder, Registry  # noqa
from hippo1.vector_store import VectorStore  # noqa

# 纪律 registry_never_silent：候选表按实测非空取，全空显式炸
REG_PATHS = [HERE.parent / "06_通用尺" / "注册表_定稿.json"]
_ng = NGramEncoder()
reg = None
for p in REG_PATHS:
    if p.is_file():
        _d = json.loads(p.read_text("utf-8"))
        if _d.get("entries") or _d.get("rulers"):
            reg = Registry.load(str(p), enc=_ng)
            break
if reg is None:
    raise SystemExit("[拒绝] 注册表全空/全缺——空轴集误报比漏报毒")
SPECS = [replace(e.to_spec(), origin=None, anchor_fp=None,
                 encoder_fp=None, radius=0.722)
         for e in reg.entries.values()]

vs = VectorStore(HERE / "仓" / "新品仓_生.json",
                 HERE / "仓" / "新品仓_整.json",
                 NGramEncoder(), BuiltinSemEncoder(), specs=SPECS,
                 export_to=str(HERE / "仓" / "导出向量库_新品.json"))
                 # ↑ 主动导出钩子：执行即导出，不靠人记得

SOURCES = [  # ── 语料段：(文件列表, 来源标签) ──
]
n = 0
for files, tag in SOURCES:
    for f in files:
        txt = f.read_text("utf-8", errors="replace")
        for i, ln in enumerate(txt.splitlines()):
            ln = ln.strip()
            if len(ln) >= 40:
                vs.admit(ln[:400], {          # 纪律 source_tag：行号必携
                    "level": None, "cov": 0, "reality": "发言",
                    "source": f"{tag}:{f.name}:L{i+1}"})
                n += 1
r = vs.promote_all()
print(f"喂 {n} 条 → 升 {r['promoted']} 拦 {r['held_raw']} 由 {r['拦由']}")
vs.save()
