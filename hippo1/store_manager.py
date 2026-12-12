r"""store_manager.py —— 向量库管理器（第二十六层·服务管理层）

库是被管理的对象，不是散文件：建/开/列/查/并/档/体检/统计，
全部经 stores.json 台账（命名即数据生存权）。
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path


class StoreManager:
    """多库生命周期管理。

    用法：
        sm = StoreManager(base_dir)          # 库根目录
        sm.create("日记仓", specs=[...])      # 建仓（登记台账）
        vs = sm.open("日记仓")               # 取 VectorStore 实例
        sm.list(); sm.stats("日记仓")
        sm.health("日记仓")                  # audit＋哨兵口径
        sm.merge("日记仓", "工作仓")          # 跨库合并（crossmerge 口径）
        sm.archive("日记仓")                 # 归档（移 archive/，台账留痕）
    """

    def __init__(self, base_dir):
        self.base = Path(base_dir)
        self.base.mkdir(parents=True, exist_ok=True)
        self.ledger = self.base / "stores.json"
        self._led = (json.loads(self.ledger.read_text("utf-8"))
                     if self.ledger.is_file() else {"stores": {}})

    # ── 建/开/列 ────────────────────────────────────────
    def create(self, name: str, specs=None, ngr=None, sem=None):
        if name in self._led["stores"]:
            return {"ok": False, "reason": f"库 {name} 已存在（台账防重名）"}
        d = self.base / name
        d.mkdir(exist_ok=True)
        self._led["stores"][name] = {
            "created": time.strftime("%F %T"), "dir": str(d),
            "raw": str(d / f"{name}_生.json"),
            "tidy": str(d / f"{name}_整.json"),
            # 库自带尺系户口：建仓时序列化 specs，open 自动复原
            # （无尺系的仓＝G1 全拦的裸仓，管理器不允许存在）
            "specs": [sp.to_json() for sp in (specs or [])],
            "archived": False}
        self._save()
        return {"ok": True, "dir": str(d),
                "specs": len(self._led["stores"][name]["specs"])}

    def open(self, name: str, ngr=None, sem=None, specs=None):
        """返回 VectorStore 实例；specs 缺省用建仓登记（库自带户口）。"""
        rec = self._led["stores"].get(name)
        if not rec or rec["archived"]:
            raise FileNotFoundError(f"库不存在或已归档: {name}")
        from .vector_store import VectorStore
        if specs is None:
            from .spec import RulerSpec
            specs = [RulerSpec.from_json(s)
                     for s in rec.get("specs", [])]
        if ngr is None or sem is None:
            from .encoder import NGramEncoder
            from .semtable import BuiltinSemEncoder
            ngr = ngr or NGramEncoder()
            sem = sem or BuiltinSemEncoder()
        return VectorStore(Path(rec["raw"]), Path(rec["tidy"]),
                           ngr, sem, specs=specs)

    def list(self) -> dict:
        return {n: {"archived": r["archived"], "created": r["created"]}
                for n, r in self._led["stores"].items()}

    # ── 查/体检/统计 ────────────────────────────────────
    def stats(self, name: str) -> dict:
        rec = self._led["stores"][name]
        tidy = Path(rec["tidy"])
        if not tidy.is_file():
            return {"count": 0}
        d = json.loads(tidy.read_text("utf-8"))
        # 整仓结构（实测核对）：{schema, engine, items:{text: meta}}
        items = d.get("items", {})
        metas = items.values() if isinstance(items, dict) else items
        metas = list(metas)
        landed = sum(1 for it in metas
                     if isinstance(it, dict) and (it.get("coords") or {}))
        return {"count": len(metas), "落位": landed,
                "落位率": round(landed / len(metas), 3) if metas else 0}

    def health(self, name: str, vs=None) -> dict:
        """体检＝audit 四项（C1 坐标 C2 出处 C3 重复 C4 覆盖）。"""
        vs = vs or self.open(name)
        try:
            return {"ok": True, "audit": vs.audit()}
        except Exception as e:
            return {"ok": False, "reason": f"{type(e).__name__}: {e}"}

    # ── 并/档 ───────────────────────────────────────────
    def merge(self, src: str, dst: str) -> dict:
        """跨库合并：src 整仓条目重过 dst 的闸（不直插正账）。"""
        a, b = self.open(src), self.open(dst)
        moved = 0
        for t, it in a.tidy.data.items():
            meta = {k: it.get(k) for k in
                    ("reality", "source", "turn", "cov")}
            b.admit(t, meta)
            moved += 1
        r = b.promote_all()
        return {"moved_in": moved, "promoted": r["promoted"],
                "拦由": r.get("拦由", {})}

    def archive(self, name: str) -> dict:
        rec = self._led["stores"].get(name)
        if not rec:
            return {"ok": False, "reason": "库不存在"}
        ad = self.base / "archive"
        ad.mkdir(exist_ok=True)
        for f in (rec["raw"], rec["tidy"]):
            p = Path(f)
            if p.is_file():
                shutil.move(str(p), ad / p.name)
        rec["archived"] = True
        rec["archived_at"] = time.strftime("%F %T")
        self._save()
        return {"ok": True, "note": "文件移入 archive/，台账留痕可溯"}

    def _save(self):
        tmp = self.ledger.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._led, ensure_ascii=False, indent=1),
                       "utf-8")
        tmp.replace(self.ledger)
