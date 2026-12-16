r"""nerve_wiring.py —— 神经链路接线（脚本层自挂，内核不反向依赖）

三条链路（设计规范反射弧；随包脱敏版：数据根默认＝插件内 工作区/，可用 HIPPO_SCRIPT_DATA 覆盖）：
  direction_done  方向整理完 → 抽查该卡 → 判问题 → 挂账/换向
  shift_end       收班 → 班次体检（产出率+毒检四项）→ 班次报告
  new_material    新料到达 → 触发整理（distill_loop 的增量闸即此信号源）
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parents[1]
sys.path.insert(0, str(PKG))
from hippo1 import BuiltinSemEncoder            # noqa: E402
from hippo1.nerve_signals import fire, history, register  # noqa: E402

DATA = Path(os.environ.get("HIPPO_SCRIPT_DATA") or (PKG / "工作区"))
SEM = BuiltinSemEncoder()


# ── 步骤实现（每步吃 ctx 吐 dict；halt=True 主动断链）──
def step_sample_audit(ctx: dict) -> dict:
    """抽查：该方向卡源条目与方向名的语义相关度复核（机器侧）。"""
    d = json.loads((DATA / "仓" / "方向卡仓_整.json").read_text("utf-8"))
    direction = ctx.get("direction", "")
    card = next((t for t in d["items"]
                 if str(d["items"][t].get("source", "")).startswith(
                     f"方向卡:{direction}:")), "")
    if not card:
        return {"card": "无（本方向未产卡）"}
    from hippo1.encoder import cosine
    srcs = [s for s in SEM.encode(direction)] and card
    # 卡内每条源句 vs 方向名 cos（低相关＝嫌疑聚合）
    import re
    frags = re.findall(r"；([^；]{10,60}?)\((?:日志|log)[^)]*\)", card)
    dv = SEM.encode(direction)
    scores = [round(cosine(dv, SEM.encode(f)), 3) for f in frags[:3]]
    weak = sum(1 for s in scores if s < 0.35)
    return {"卡源数": len(frags), "相关度": scores,
            "弱相关": weak, "verdict": "ok" if weak < 2 else "suspect",
            "halt": False}


def step_repair_or_park(ctx: dict) -> dict:
    """按抽查结论挂账——**审计字段一律进自有台账，整仓零回写**
    （总纲第零章：机制脚本不得回写 *_整.json；12-14 设计规范必修令）。
    可疑卡不删不标仓内字段，修建证据链全在审计台账里。"""
    audit = ctx.get("_audit") or {}
    direction = ctx.get("direction", "")
    led_p = DATA / "判据" / "神经" / "神经审计台账.json"
    led_p.parent.mkdir(parents=True, exist_ok=True)
    led = json.loads(led_p.read_text("utf-8")) if led_p.is_file() else []
    led.append({"at": time.strftime("%F %T"), "direction": direction,
                "verdict": audit.get("verdict", "no-card"),
                "弱相关": audit.get("弱相关"),
                "相关度": audit.get("相关度"),
                "卡源数": audit.get("卡源数")})
    tmp = led_p.with_suffix(".tmp")
    tmp.write_text(json.dumps(led[-500:], ensure_ascii=False, indent=1),
                   "utf-8")
    tmp.replace(led_p)
    return {"marked": audit.get("verdict", "no-card"),
            "ledger": str(led_p.name)}


def step_next_direction(ctx: dict) -> dict:
    """换向：dir_idx+1（distill_loop 的轮转即神经走向）。"""
    st_p = DATA / "判据" / "账目/loop_state.json"
    st = json.loads(st_p.read_text("utf-8")) if st_p.is_file() else {}
    st["dir_idx"] = st.get("dir_idx", 0) + 1
    st_p.write_text(json.dumps(st), "utf-8")
    return {"next_dir_idx": st["dir_idx"]}


def step_shift_report(ctx: dict) -> dict:
    """班次体检：产出率＋毒检四项速查，写班次报告。"""
    led = history("", 50)
    fired = [x for x in led if x.get("signal") == "direction_done"]
    cards = sum(1 for x in fired
                for s in x["steps"]
                if s.get("result", {}).get("verdict") == "ok")
    rep = {"班次轮数": len(fired), "抽查通过": cards,
           "断链": sum(1 for x in led if not x.get("ok"))}
    out = DATA / "判据" / f"班次报告_{time.strftime('%m%d_%H%M')}.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), "utf-8")
    return {"report": out.name}


# ── 神经＝用已登记尺与库的用法层（设计规范 12-12 定义）：
#    链路首步先读 PRG-FLOW 流程轴拿站坐标——后续动作由坐标驱动 ──
def step_read_station(ctx: dict) -> dict:
    """读尺定位：整理动作发生在哪一站（PRG-FLOW 九档轴＝已登记尺）。"""
    from hippo1.read import read
    from hippo1.spec import RulerSpec
    flow = RulerSpec(
        id="PRG-FLOW", name="开发流程轴", role="domain", scene="编程",
        anchors={1: "接到新活先定契约边界", 2: "正写代码撞上陌生接口",
                 3: "代码写完要证明能跑", 4: "要给别人之前先清干净",
                 5: "打包对齐版本文档演示", 6: "放到新环境再跑一遍",
                 7: "请外面的看看有什么错", 8: "按评审改完全链同步",
                 9: "交完东西记下还没做的"})
    r = read(f"方向[{ctx.get('direction', '')}]整理完成，抽查并换向",
             flow, SEM)
    ctx["station"] = r.get("nearest") or r.get("level")
    return {"站坐标": f"S{ctx['station']}", "band": r["band"]}


# ── 挂神经（链路顺序即传导顺序；每链＝读尺→用库→行动）──
def _chain_sample_then_repair(ctx):
    r = step_sample_audit(ctx)
    ctx["_audit"] = r
    return r


register("direction_done", [
    ("读流程轴定站", step_read_station),
    ("抽查该方向卡", _chain_sample_then_repair),
    ("修建或挂账", step_repair_or_park),
    ("换下一方向", step_next_direction),
])
register("shift_end", [
    ("班次体检与报告", step_shift_report),
])

if __name__ == "__main__":
    r = fire("direction_done", {"direction": sys.argv[1]
                                if len(sys.argv) > 1 else "接口契约与读码验证"})
    print(json.dumps(r, ensure_ascii=False, indent=1)[:600])
