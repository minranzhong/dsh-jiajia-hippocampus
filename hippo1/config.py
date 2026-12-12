r"""config.py —— 一个 json 管全部功能：hippo.config.json

设计方 2026-12-08："功能那么多，最好有一个文件 json 界面方便配置。"

原则：
  · **一个文件**：`hippo.config.json` 落在包根，所有层的开关与参数都在里面；
  · **默认内建、用户覆盖**：DEFAULTS 打底，用户文件里只写想改的键（深合并）；
  · **配置是数据不是代码**：改参数不碰引擎（正交保护自指）；
  · 首次运行自动落盘一份完整默认配置，开发者看得见全部可调项。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

DEFAULTS: Dict[str, Any] = {
    "layers": {   # 功能开关（serve 会按此拒绝未启用层的调用）
        "read": True, "store": True, "gate": True, "house": True,
        "registry": True, "activity": True, "replay": True,
        "playbook": True, "cascade": True, "highdim": True,
        "micro": True, "gating": True, "vectorlib": True,
        "organize": True, "sentinel": True, "concepts": True,
        "changelog": True,
    },
    "registry_path": "registry/注册表_定稿.json",
    "replay": {"margin": 0.03, "max_room": 64, "sleep_rounds": 100,
               "semantic_radius": 0.886},
    "cascade": {"rounds": 3},
    "highdim": {"methods_dir": "04_样本/高维方法"},
    "micro": {"models_dir": "models", "deep_only": True},
    "serve": {"host": "127.0.0.1", "port": 37717},
}


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base.get(k, {}), v) if isinstance(v, dict) \
            and isinstance(base.get(k), dict) else v
    return out


class Config:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(json.dumps(DEFAULTS))   # 深拷贝
        if self.path.is_file():
            self.data = _merge(self.data, json.loads(
                self.path.read_text(encoding="utf-8")))
        else:
            self.save()                                 # 首次落盘完整默认

    def get(self, dotted: str, default=None) -> Any:
        cur = self.data
        for part in dotted.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur

    def set(self, dotted: str, value: Any) -> dict:
        parts = dotted.split(".")
        cur = self.data
        for p in parts[:-1]:
            cur = cur.setdefault(p, {})
        cur[parts[-1]] = value
        self.save()
        return {"ok": True, "key": dotted, "value": value}

    def enabled(self, layer: str) -> bool:
        return bool(self.data["layers"].get(layer, False))

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.path)
