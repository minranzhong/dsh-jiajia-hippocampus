r"""distill_loop.py v2 —— 循环代谢（随包脱敏版；数据根默认＝插件内 工作区/，可用 HIPPO_SCRIPT_DATA 覆盖）

节律：BUILD 窗 ≤600s（超窗即截断，下轮断点续）→ 完成标准抽查
→ COOL 600s → 下一轮。**上限 1000 轮**（防死循环，到数正常退出）。
不达标：记 fail 计数，冷却后照常重唤（设计规范令：重置第二个十分钟
再开始，不是停下）。心跳全程落盘可观测。
"""
import json
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parents[1]
sys.path.insert(0, str(PKG))
DATA = Path(os.environ.get("HIPPO_SCRIPT_DATA") or (PKG / "工作区"))
from hippo1 import BuiltinSemEncoder, NGramEncoder, Registry  # noqa
from hippo1.read import read  # noqa
from hippo1.spec import RulerSpec  # noqa
from hippo1.vector_store import VectorStore  # noqa

HB = DATA / "后台任务进度" / "distill_loop.json"
SEM, NGR = BuiltinSemEncoder(), NGramEncoder()
REG = Registry.load(str(PKG / "06_通用尺" / "注册表_定稿.json"), enc=NGR)
AXES = [replace(e.to_spec(), origin=None, anchor_fp=None,
                encoder_fp=None, radius=0.722)
        for e in REG.entries.values() if e.role == "axis"]
LIBS = [x.strip() for x in os.environ.get("HIPPO_LOOP_LIBS", "仓/示例仓").split(",") if x.strip()]
EXP_LIB = os.environ.get("HIPPO_LOOP_EXP_LIB", "仓/示例经验仓")
CARD_STORE = DATA / "仓" / "方向卡仓_整.json"

# 设计规范 12-12 令：方向池可生长——nerve_forge 跑完自己写新方向入池；
# 池文件在＝从池取（固定 16 为种子），不在＝退回内置表
_POOL = DATA / "判据" / "账目" / "direction_pool.json"
DIRECTIONS = [
    "接口契约与读码验证", "异体验证与对账", "环境与依赖疑点",
    "版本与文档对齐", "数据与配置治理", "测试与复现方法",
    "流程与状态机设计", "知识整理与分发纪律", "工具链与自动化",
]
if _POOL.is_file():
    _p = json.loads(_POOL.read_text("utf-8"))
    # 两态池（12-12 设计规范定案）：只有正牌进正式轮转；
    # 蓝图方向只走影子吸附，身份由验证给不由生成给
    DIRECTIONS = _p.get("official", _p.get("directions", DIRECTIONS))

# 设计规范 12-12 终止信号铁律（血的教训）：无限心跳＝心跳死了——长跑
# 必须有限班次，跑完心跳写 done 干净退出；想再跑＝显式重开（每次
# 重开都是一次新监督）。无纠正的永动＝积累错误自我中毒。
# 班次制：默认 24 轮（≈6.8h），可传参 `python distill_loop.py 8`
MAX_ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 24
BUILD_BUDGET = 540       # 建窗预算（600s 窗留 60s 余量给抽查）
COOL = 600               # 冷却十分钟
STATE = DATA / "判据" / "账目" / "loop_state.json"   # 断点：下轮从 skip 的仓续


def beat(rnd, info):
    HB.parent.mkdir(parents=True, exist_ok=True)
    HB.write_text(json.dumps({"task": "distill_loop_v2", "round": rnd,
                              "max_rounds": MAX_ROUNDS,
                              "at": time.strftime("%F %T"), **info},
                             ensure_ascii=False), "utf-8")


def quick_check() -> bool:
    """完成标准（内置抽查器核心两条）：锚自读全落位＋坐标零漂移。"""
    # 两级读盘（12-12 归位后修）：判据自有件优先（HOLD 补搬后
    # 落 判据\账目\），缺位回落 14_自有资产不随包\ 母资产
    cands = [DATA / "判据" / "账目" / "beacons.json",
             DATA / "判据" / "beacons.json"]
    bp = next((p for p in cands if p.is_file()), None)
    if bp is None:
        raise FileNotFoundError("beacons.json 三候选位均缺——"
                                "锚检查无数据，如实炸")
    bc = json.loads(bp.read_text("utf-8"))
    for code, b in bc.items():
        sp = RulerSpec(id=f"L-{code}", name=b["name"], role="domain",
                       anchors={1: b["anchor"], 2: "完全无关的另一种事"},
                       scene="编程")
        r = read(b["anchor"], sp, SEM)
        if r["band"] != "in" or r["level"] != 1:
            return False
    import random
    random.seed(rnd_global * 7)
    p = CARD_STORE
    if p.is_file():
        vs = VectorStore(HERE / "仓" / "prgnav_生.json", p, NGR, SEM,
                         specs=AXES)
        # 千问 E1 修复（12-12）：coords_for 不存在→hasattr 恒假→此段
        # 死代码。改用真方法 coords()，且缺方法显式炸不静默跳
        if not hasattr(vs, "coords"):
            raise SystemExit("🔴 VectorStore.coords 缺失——抽查器瞎了")
        d = json.loads(p.read_text("utf-8"))
        for t in random.sample(list(d["items"]), 5):
            old = d["items"][t].get("coords") or {}
            if not old:
                continue
            new = vs.coords(t)
            # 档位级比对（distance 浮点容差 1e-6）
            if set(new) != set(old) or any(
                    new[k][0] != old[k][0]
                    or abs(new[k][1] - old[k][1]) > 1e-6 for k in new):
                return False
    return True


def directional_summary(direction: str, rnd: int) -> dict:
    """有方向的整理：跨仓检索该方向 top 条目→归并成方向卡入 prgnav
    仓（links 回指各源，dna --where 命中方向即得跨仓聚合）。"""
    from hippo1.encoder import cosine
    qv = SEM.encode(direction)
    best = []
    # 12-12 情景抽查纠错三轮定位：脏源是旧参考仓（早期建仓混入
    # session-4121 会话碎片，source=session-*）——方向卡只用
    # exp 仓（318 条全 source=日志:，唯一纯经验源），仓不动守冻结区
    for lib in (EXP_LIB,):
        p = DATA / f"{lib}_整.json"
        if not p.is_file():
            continue
        d = json.loads(p.read_text("utf-8"))
        for t, it in d.get("items", {}).items():
            best.append((cosine(qv, SEM.encode(t)), t,
                         it.get("source", lib)))
    best.sort(reverse=True)
    top = best[:5]
    if not top or top[0][0] < 0.35:
        return {"direction": direction, "hits": 0}   # 无料不硬凑
    # 千问 E3 修复（12-12）：入卡前语义回读——0.5B 单字判每条源是否
    # 真属于该方向，不相关超半数退回（R0 卡"3源0真"就是没这道闸）
    import urllib.request

    def rel(src_text: str) -> bool:
        ask = (f"方向：{direction}\n条目：{src_text[:60]}\n"
               "该条目是否属于这个方向？只回答一个字：是 或 否")
        try:
            body = json.dumps({"model": "qwen2.5:0.5b", "prompt": ask,
                               "options": {"temperature": 0,
                                           "num_predict": 4},
                               "stream": False}).encode()
            req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                         body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                ans = json.loads(r.read()).get("response", "")
            return "是" in ans[:4]
        except Exception:
            return False          # 0.5B 不可用＝宁缺毋滥退回
    judged = [(s, t, src, rel(t)) for s, t, src in top]
    good = [j for j in judged if j[3]]
    if len(good) * 2 <= len(judged):
        return {"direction": direction, "hits": len(top),
                "退回": f"语义回读不相关过半({len(good)}/{len(judged)})"}
    top = [(s, t, src) for s, t, src, _ in good]
    card = (f"【方向卡】{direction}：" +
            "；".join(f"{t[:40]}({s})" for _, t, s in top[:3]))
    pv, pt = CARD_STORE.with_name("方向卡仓_生.json"), CARD_STORE
    vs = VectorStore(pv, pt, NGR, SEM, specs=AXES)
    vs.admit(card, {"reality": "已应用", "cov": 0.9,
                    "source": f"方向卡:{direction}:R{rnd}",
                    "links": [s for _, t, s in top]})
    r = vs.promote_all()
    vs.save()
    return {"direction": direction, "hits": len(top),
            "入卡": r["promoted"] == 1}


rnd_global = 0
fail_streak = 0
st = json.loads(STATE.read_text("utf-8")) if STATE.is_file() else {}


def material_fingerprint() -> str:
    """增量指纹：日志行数总和＋dev/exp 仓条数——没新料指纹就不变。"""
    import hashlib
    h = hashlib.md5()
    mem_env = os.environ.get("HIPPO_MATERIAL_DIR")
    if mem_env:
        mem = Path(mem_env)
        if mem.is_dir():
            for f in sorted(mem.glob("*.md")):
                h.update(f.read_bytes())
    for lib in LIBS:
        p = DATA / f"{lib}_整.json"
        if p.is_file():
            h.update(str(len(json.loads(p.read_text("utf-8"))["items"]))
                     .encode())
    return h.hexdigest()[:12]



def _fire_shift_end(reason: str, rnd: int) -> None:
    """退场发 shift_end 冲动（接线：班次体检与报告）。"""
    try:
        import nerve_wiring  # noqa: F401
        from hippo1.nerve_signals import fire as _nf
        _nf("shift_end", {"reason": reason, "round": rnd})
    except Exception as e:  # noqa: BLE001
        print(f"shift_end 传导失败（不阻断收工）: {e}", flush=True)

def main():
    global rnd_global, fail_streak, st
    zero_streak = 0          # 千问 E2：收敛即退（连续 3 轮无新卡收工）
    idle_streak = 0          # 设计规范 12-12 补刀：无新料空转即退——
    # 显卡/机器空转本身就是病，不是"没产出但也健康"
    for rnd in range(1, MAX_ROUNDS + 1):
        rnd_global = rnd
        t0 = time.time()
        # ── 增量触发闸：指纹没变＝没新料，千轮都不跑，直接收班 ──
        fp = material_fingerprint()
        if st.get("mat_fp") == fp:
            idle_streak += 1
            beat(rnd, {"phase": "idle", "ok": True, "mat_fp": fp,
                       "idle_streak": idle_streak,
                       "note": "无新材料，跳过整理轮（不空转）"})
            if idle_streak >= 2:
                beat(rnd, {"phase": "done", "ok": True,
                           "reason": "无新料空转退场——等增量重开",
                           "round": rnd})
                print("连续无新料，收班（空转不是代谢）")
                return
            time.sleep(COOL)
            continue
        st["mat_fp"] = fp
        idle_streak = 0
        stats, skipped = {}, []
        start_idx = st.get("resume_idx", 0)
        for i, lib in enumerate(LIBS):
            if i < start_idx:
                continue
            if time.time() - t0 > BUILD_BUDGET:
                skipped.append(lib)      # 超窗截断，下轮断点续
                continue
            raw, tidy = HERE / f"{lib}_生.json", HERE / f"{lib}_整.json"
            if not tidy.is_file():
                continue
            vs = VectorStore(raw, tidy, NGR, SEM, specs=AXES)
            vs.sleep(1000)
            r2 = vs.promote_all()
            vs.save()
            stats[lib.split("/")[-1]] = r2["promoted"]
        st["resume_idx"] = (LIBS.index(skipped[0]) if skipped else 0)
        # 本轮方向（轮转）：有方向的跨仓归并，防无效整理
        dres = directional_summary(
            DIRECTIONS[st.get("dir_idx", 0) % len(DIRECTIONS)], rnd)
        st["dir_idx"] = st.get("dir_idx", 0) + 1
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(st), "utf-8")
        ok = quick_check()
        fail_streak = 0 if ok else fail_streak + 1
        # 有效进展判据（千问："上限必须配进展判据，否则只是空转合法化"）
        zero_streak = 0 if dres.get("入卡") else zero_streak + 1
        # ── 神经信号：整理完一个方向＝发冲动（入卡与否都发——
        #    无卡走 wiring 的挂账分支；idle 轮不建窗不 fire）
        try:
            import nerve_wiring  # noqa: F401 注册链路
            from hippo1.nerve_signals import fire as nerve_fire
            nerve_fire("direction_done", {"direction": dres["direction"],
                                          "入卡": dres.get("入卡", False),
                                          "hits": dres.get("hits", 0)})
        except Exception as e:  # noqa: BLE001
            print(f"神经传导失败（不阻断主循环）: {e}", flush=True)
        beat(rnd, {"phase": "cooling", "ok": ok,
                   "secs": round(time.time() - t0, 1),
                   "新升": stats, "skip": skipped,
                   "fail_streak": fail_streak, "本轮方向": dres,
                   "zero_streak": zero_streak})
        if zero_streak >= 3:
            print(f"第 {rnd} 轮收敛（连续 3 轮无新卡），正常收工")
            _fire_shift_end("收敛退场", rnd)
            beat(rnd, {"phase": "done", "ok": ok, "reason": "收敛退场",
                       "round": rnd})
            return
        time.sleep(COOL)                 # 冷却十分钟再唤
    # 班次跑满也要心跳写 done——心跳有终点才是活信号（设计规范铁律）
    _fire_shift_end("班次跑满", MAX_ROUNDS)
    beat(MAX_ROUNDS, {"phase": "done", "ok": True,
                      "reason": f"班次跑满 {MAX_ROUNDS} 轮，收工"})
    print(f"循环到班次上限 {MAX_ROUNDS} 轮，正常退出（想再跑＝显式重开）")


if __name__ == "__main__":
    main()
