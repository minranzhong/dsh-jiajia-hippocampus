# -*- coding: utf-8 -*-
"""lit_word_rulers.py —— 场景薄壳入口（真正实现在内核 `hippo1/litwords.py`，同实现双入口）。

用法（包根目录）：
    python 场景资产/文学/词级/lit_word_rulers.py --list
    python 场景资产/文学/词级/lit_word_rulers.py --word "月光"
    python 场景资产/文学/词级/lit_word_rulers.py --text "一段文字"
    python 场景资产/文学/词级/lit_word_rulers.py --self-check
或直接 `python -m hippo1.cli litwords ...` / `python -m hippo1.litwords ...`。
"""
from __future__ import annotations

import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[3]      # .../佳佳的海马体插件
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from hippo1.litwords import (  # noqa: E402,F401
    LitWordEncoder, analyze_text, load_assets, main, read_word_all, self_check, tokenize,
)

if __name__ == "__main__":
    sys.exit(main())
