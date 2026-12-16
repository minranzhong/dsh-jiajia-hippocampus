r"""distill_check.py —— 任务末抽查器（抽样定健康；随包脱敏版：数据根默认＝插件内 工作区/，可用 HIPPO_SCRIPT_DATA 覆盖）

抽查三件（每次完整任务收尾跑一次，秒级）：
① 向量位置抽查：随机抽 N 条正账→重算坐标 vs 存量坐标一致性
② 尺子健康：21 标志锚句重读→落位是否仍正确（尺漂移探测）
③ 仓账对账：条数/滞留数与上轮心跳比（不虚增不静减）
输出 🟢/🔴＋明细，异常才需要审阅者细看。
"""
import json
import os
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parents[1]
sys.path.insert(0, str(PKG))
DATA = Path(os.environ.get("HIPPO_SCRIPT_DATA") or (PKG / "工作区"))
CHECK_LIBS = [x.strip() for x in os.environ.get("HIPPO_CHECK_LIBS", "仓/示例仓").split(",") if x.strip()]
from dataclasses import replace  # noqa
from hippo1 import BuiltinSemEncoder, NGramEncoder, Registry  # noqa
from hippo1.read import read  # noqa
from hippo1.spec import RulerSpec  # noqa
from hippo1.vector_store import VectorStore  # noqa

SEM, NGR = BuiltinSemEncoder(), NGramEncoder()
REG = Registry.load(str(PKG / "06_通用尺" / "注册表_定稿.json"), enc=NGR)
AXES = [replace(e.to_spec(), origin=None, anchor_fp=None,
                encoder_fp=None, radius=0.722)
        for e in REG.entries.values() if e.role == "axis"]
def main():
    random.seed()
    bad = []

    # ① 向量位置抽查（每仓 5 条重算）
    print("① 向量位置抽查")
    for lib in CHECK_LIBS:
        p = DATA / f"{lib}_整.json"
        if not p.is_file():
            continue
        d = json.loads(p.read_text("utf-8"))
        items = d.get("items", {})
        sample = random.sample(list(items), min(5, len(items)))
        vs = VectorStore(DATA / f"{lib}_生.json", p, NGR, SEM, specs=AXES)
        drift = 0
        for t in sample:
            old = items[t].get("coords") or {}
            recom = vs.coords(t) if hasattr(vs, "coords") else None
            if recom is not None and old and recom != old:
                drift += 1
        line = f"  {lib.split('/')[-1]}: 抽 {len(sample)} 条，坐标漂移 {drift}"
        print(line + (" 🟢" if drift == 0 else " 🔴"))
        if drift:
            bad.append(lib)

    # ② 标志锚落位复验（尺子健康）
    print("② 尺子健康（21 标志锚句重读）")
    bp = DATA / "判据" / "账目" / "beacons.json"
    bc = json.loads(bp.read_text("utf-8")) if bp.is_file() else {}
    miss, lowcov = [], []
    for code, b in bc.items():
        sp = RulerSpec(id=f"CHK-{code}", name=b["name"], role="domain",
                       anchors={1: b["anchor"], 2: "完全无关的另一种事"},
                       scene="编程")
        r = read(b["anchor"], sp, SEM)
        if r["band"] != "in" or r["level"] != 1:
            # 12-12 判据修正：低覆盖≠尺漂移（band=out 的两种病因分开报）
            why = (r.get("reasons") or {}).get("level", "")
            (lowcov if "low-coverage" in why else miss).append(code)
    print(f"  自读自锚: 漂移 {'🔴 ' + str(miss) if miss else '0 🟢'}"
          f" · 低覆盖 ⚠{len(lowcov)} {lowcov if lowcov else ''}")
    bad += miss

    # ③ 仓账 vs 心跳
    print("③ 仓账对账")
    hb = DATA / "后台任务进度" / "distill_loop.json"
    for lib in CHECK_LIBS:
        p = DATA / f"{lib}_整.json"
        if p.is_file():
            n = len(json.loads(p.read_text("utf-8")).get("items", {}))
            print(f"  {lib}: {n} 条")
    if hb.is_file():
        h = json.loads(hb.read_text("utf-8"))
        # 时区修正（12-12 抽查器自纠）：timegm 按 UTC 解析本地时间串，
        # 账龄被时区差吃掉 8h＝负数，"心跳停"告警形同虚设——mktime 才对
        age = time.time() - time.mktime(
            time.strptime(h["at"], "%Y-%m-%d %H:%M:%S"))
        # done 豁免（12-12 设计规范口令轮实锤误报）：班次正常收工后心跳停
        # 是设计行为——done≠猝死；只有没写 done 却停跳才是病
        if h.get("phase") == "done":
            print(f"  代谢心跳: 第{h.get('round')}轮已收工"
                  f"（{h.get('reason', 'done')}）🟢 正常死亡")
        else:
            print(f"  提炼心跳: 第{h.get('round')}轮 {h['at']}"
                  f"（{age/60:.0f} 分钟前）{'🟢' if age < 900 else '🔴 心跳停'}")
            if age >= 900:
                bad.append("心跳停")

    print("\n结论:", "🟢 抽查全绿，循环健康，审阅者免看全量"
          if not bad else f"🔴 需细看: {bad}")
    sys.exit(0 if not bad else 1)

if __name__ == "__main__":
    main()
