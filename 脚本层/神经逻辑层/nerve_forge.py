r"""nerve_forge.py —— 神经脚本：经验库完善＋方向自繁殖（随包脱敏版；数据根默认＝插件内 工作区/，可用 HIPPO_SCRIPT_DATA 覆盖）

用上新功能：
  ①磁铁（bge-small-zh 512d）做真语义组织——第一次告别 28d 查表；
  ②神经链路（register/fire）——forge_directions 反射弧；
  ③**跑完自己写新方向**：孤儿经验聚类→0.5B 回读判名→入方向池；
    distill_loop 从池子取方向（方向可生长，不再固定 16）。

链路：读磁铁定位孤儿 → 互邻聚类 → 0.5B 语义回读判名 → 入池＋记档
"""
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parents[1]
sys.path.insert(0, str(PKG))
from hippo1.embed_engine import OnnxEmbedEncoder  # noqa: E402
from hippo1.encoder import cosine  # noqa: E402
from hippo1.nerve_signals import fire, register  # noqa: E402

DATA = Path(os.environ.get("HIPPO_SCRIPT_DATA") or (PKG / "工作区"))
POOL = DATA / "判据" / "账目" / "direction_pool.json"
EXP = Path(os.environ.get("HIPPO_FORGE_STORE") or (DATA / "仓" / "示例经验仓_整.json"))
MAG = None


def magnet():
    global MAG
    if MAG is None:
        MAG = OnnxEmbedEncoder("bge-small-zh")
    return MAG


def ollama_chat(prompt: str, model: str = "qwen2.5:0.5b") -> str:
    body = json.dumps({"model": model, "prompt": prompt, "stream": False,
                       "options": {"temperature": 0.1, "num_predict": 24}}
                      ).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                 body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode())["response"].strip()


# ── 步骤①：磁铁定位孤儿（不被现有方向池覆盖的经验）──
def step_find_orphans(ctx):
    pool = json.loads(POOL.read_text("utf-8")) if POOL.is_file() else {}
    # 两态 schema 适配（12-12 修：池升 2.0 后 directions 键没了——
    # 繁殖只和**正牌**比覆盖；蓝图牌不算覆盖源，否则自产自验）
    dirs = pool.get("official") or pool.get("directions") or [
        "接口契约与读码验证", "异体验证与对账", "环境与依赖疑点",
        "版本与文档对齐", "数据与配置治理", "测试与复现方法",
        "流程与状态机设计", "知识整理与分发纪律", "工具链与自动化"]
    items = json.loads(EXP.read_text("utf-8"))["items"]
    m = magnet()
    dvs = {d: m.encode(d) for d in dirs}
    orphans = []
    weak = []
    for t, it in items.items():
        sims = [cosine(m.encode(t[:150]), v) for v in dvs.values()]
        best = max(sims)
        if best < 0.40:            # 磁铁空间里离所有方向都远＝真孤儿
            orphans.append(t)
        elif best < 0.50:          # 弱覆盖带：方向在但贴得不紧
            weak.append(t)
    ctx["orphans"] = orphans
    ctx["pool"] = pool
    # 繁殖对象＝弱覆盖带（孤儿为零是好消息：方向池覆盖完整，
    # 12-12 磁铁实测 318/318 全在 0.40 内——查表空间的孤儿假象破除）
    ctx["targets"] = orphans or weak
    return {"孤儿数": len(orphans), "弱覆盖带": len(weak),
            "总经验": len(items),
            "判定": "方向池覆盖完整" if not orphans and not weak
            else "有繁殖料"}


# ── 步骤②：孤儿互邻聚类（mutual-kNN，磁铁版）──
def step_cluster(ctx):
    targets = ctx.get("targets", [])
    if len(targets) < 6:
        return {"簇数": 0, "note": "繁殖料不足（覆盖完整），正常收链",
                "halt": True}
    m = magnet()
    vs = {t: m.encode(t[:150]) for t in targets}
    sc = {a: sorted((cosine(va, vs[b]), b) for b, va in vs.items()
                    if b != a) for a, va in vs.items()}
    nbrs = {a: {b for s, b in sc[a][-3:] if s >= 0.55} for a in vs}
    parent = {a: a for a in vs}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, ns in nbrs.items():
        for b in ns:
            if a in nbrs.get(b, ()):
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[ra] = rb
    groups = {}
    for a in vs:
        groups.setdefault(find(a), []).append(a)
    big = [g for g in groups.values() if len(g) >= 3]
    ctx["clusters"] = big
    return {"簇数": len(big), "簇大小": sorted(map(len, big), reverse=True)[:6]}


# ── 步骤③：0.5B 判名（每簇取代表句；闸收紧：方向名必须是
#    ≥5字中文短语——"Qwen"式单词/短英文名一律拒，12-12 实锤漏网案）──
def step_name(ctx):
    named = []
    for g in ctx.get("clusters", [])[:5]:
        rep = max(g, key=len)[:120]
        try:
            name = ollama_chat(
                "给这批开发者经验起一个6到12个字的中文方向名，"
                "格式如「场景分区与标志系统」，必须是中文短语，"
                "不许用英文单词或模型名，只答名字不要解释。经验样例："
                + rep)
        except Exception:
            name = ""
        name = re.sub(r"[^\u4e00-\u9fff与和及]", "", name)[:14]
        if not (5 <= len(name) <= 14):
            continue                        # 纯英文/短名直接拒
        if "与" not in name and len(name) < 7:
            continue                        # 短且无结构词＝不像方向名
        try:
            verdict = ollama_chat(
                f"经验：{rep[:80]}\n方向：{name}\n"
                "这条经验属于这个方向吗？只答 是 或 否")
        except Exception:
            verdict = "否"
        if "是" in verdict[:4]:
            named.append({"name": name, "n": len(g), "rep": rep[:60]})
    ctx["named"] = named
    return {"新方向数": len(named), "名单": [x["name"] for x in named]}


# ── 步骤④：入池（方向繁殖落地，distill_loop 下次重开即吃到）──
def step_inject(ctx):
    """两态纪律（设计规范 12-12）：自生方向一律落**蓝图区**标"猜想"——
    不进正式路由、不写冻仓；转正唯一通道＝影子命中攒够＋深度推理。
    路牌身份＝坐标不是文字：出生即带孤儿簇质心锚＋成员出处。"""
    pool_f = DATA / "判据" / "账目" / "direction_pool.json"
    pool_f.parent.mkdir(parents=True, exist_ok=True)
    pool = json.loads(pool_f.read_text("utf-8")) if pool_f.is_file() else \
        {"official": [], "blueprint": []}
    pool["blueprint"] = [b for b in pool["blueprint"]
                         if b["name"] != "Qwen"]   # 历史漏网短名清掉
    m = magnet()
    added = []
    for x in ctx.get("named", []):
        if any(b["name"] == x["name"] for b in pool["blueprint"]) \
                or x["name"] in pool["official"]:
            continue
        # 质心锚：簇成员磁铁向量均值（坐标即身份，名字只是速记符）
        members = [t for t in ctx.get("targets", [])][:0] or []
        centroid = None
        try:
            vs = [m.encode(t[:150]) for t in
                  [g for g in (ctx.get("clusters") or [])
                   if x["name"] in json.dumps(g, ensure_ascii=False)
                   ][0][:4]]
            centroid = [round(sum(v[i] for v in vs) / len(vs), 5)
                        for i in range(0, len(vs[0]), 32)]  # 降采样存锚
        except Exception:
            pass
        pool["blueprint"].append({
            "name": x["name"], "status": "猜想",
            "born": time.strftime("%F"), "shadow_hits": 0,
            "source": f"nerve_forge 孤儿簇 {x['n']} 条",
            "centroid": centroid})
        added.append(x["name"])
    pool["updated"] = time.strftime("%F %T")
    pool_f.write_text(json.dumps(pool, ensure_ascii=False, indent=1),
                      "utf-8")
    return {"入蓝图区": added, "蓝图总数": len(pool["blueprint"]),
            "正牌不动": len(pool["official"])}


register("forge_directions", [
    ("磁铁定位孤儿经验", step_find_orphans),
    ("互邻聚类", step_cluster),
    ("0.5B判名回读", step_name),
    ("新方向入池", step_inject),
])

if __name__ == "__main__":
    r = fire("forge_directions", {})
    print(json.dumps(r, ensure_ascii=False, indent=1)[:900])
