# -*- coding: utf-8 -*-
"""encoder_router_test.py — 编码器真路由回归：声明优先、显式可选、错配拒绝、CLI 实跑。"""
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hippo1.cli import main as cli_main
from hippo1.encoder_router import EncoderRouteError, EncoderRouter
from hippo1.read import read
from hippo1.registry import Registry
from hippo1.semtable import BuiltinSemEncoder
from hippo1.spec import RulerSpec

REG = ROOT / "06_通用尺" / "注册表_定稿.json"
SAMPLE = ROOT / "样本" / "尺系样本" / "尺_负荷.json"
TEXT = "我已经确认过，查证过了"


def main() -> int:
    # 1) 定稿注册表声明 ngram128：auto 逐尺跟随，route 不再跨宇宙
    reg = Registry.load(str(REG), enc=EncoderRouter("auto"))
    res = reg.route(TEXT)
    assert res["room_short"] == "G1:4", res["room_short"]
    assert any(h["id"] == "G1" and h["level"] == 4 for h in res["reference"])
    assert res["unrouted"] is False

    # 2) 单尺 read 也按声明选磁头，coord_id 记录真实编码器
    g1 = reg.entries["G1"].to_spec()
    r = read(TEXT, g1, EncoderRouter("auto"))
    assert r["level"] == 4 and r["coord_id"]["encoder"] == "ngram128-v1", r

    # 3) 显式选错磁头：拒绝，不静默降级/不拿 28 维读 128 维
    try:
        read(TEXT, g1, EncoderRouter("semtable"))
        raise AssertionError("semtable 读 ngram 冻结尺应该被拒绝")
    except EncoderRouteError as exc:
        assert "ngram128-v1" in str(exc)

    # 4) 未声明坐标系的相对尺：两种磁头都可显式选，默认仍是 ngram
    rel = RulerSpec.from_json(json.loads(SAMPLE.read_text(encoding="utf-8")))
    assert EncoderRouter("auto").for_spec(rel).fp == "ngram128-v1"
    assert EncoderRouter("semtable").for_spec(rel).fp.startswith("semtable")
    assert read("他背着行囊，脚步渐渐沉了下去", rel, EncoderRouter("semtable"))["level"] == 4

    # 5) CLI 默认 auto 可跑通；显式错配退出码 2
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli_main(["route", "--registry", str(REG), "--text", TEXT])
    assert rc == 0 and "确定性尺 第4档" in buf.getvalue(), (rc, buf.getvalue())
    buf2 = io.StringIO()
    with redirect_stdout(buf2):
        rc2 = cli_main(["route", "--registry", str(REG), "--text", TEXT, "--encoder", "semtable"])
    assert rc2 == 2
    print("encoder_router_test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
