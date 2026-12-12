r"""organize.py —— 第十三层·整理管线（会话档案 → 对话记忆，六段正交）

十轮补丁的净化定稿。每段一个关注点、纯函数、可单测；
段序即纪律（结构先于内容＝v4.1 事故的正交化免疫——顺序由管线强制，
不再靠 if 排列手速）：

  S1 events(raw)      jsonl → [(turn, who, seg)]
                      （assistant/message 实测空壳，正文在 chunk block-end）
  S2 shells(events)   壳栈状态机 → rows{shell|echo|body} + chain + 共激活表
                      只管结构：开标/闭标/栈内回显，不碰内容语义
  S3 classify(rows)   body 段 → {shell|block|exec|directive|core}
                      内容规则全在这：规则表/块延续/转印/指令/正文
  S4 blocks(rows)     相邻 core/directive 段 → 话语块（一次发言＝一块）
  S5 memory(...)      块 → 去重/计数/覆盖/落位/kind/审查状态保留
  S6 organize(raw)    组装全管线 → {rows, cores, assoc}

下游（哥哥定档）：对话库收人话与回应，轨迹库收手法（tool/call 另提），
转印/回显/壳一律不入库；联系（共激活）单独入册。
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import List, Tuple

# ── 结构表（S2）：壳＝容器，与内容无关 ──
SHELL_OPEN = [
    ("memory_file", r'<runtime-memory-file name="([^"]+)"', 2),
    ("checkpoint", r"This is an automatically generated checkpoint", 2),
    ("memory_sys", r"^<memory_system>", 2),
    ("skills_list", r"^<available_skills>", 2),
    ("sys_reminder", r"<system-reminder>", 2),
    # 酒馆壳族（tidy_tavern 修正）：状态栏/系统提示条＝结构壳
    ("status_bar", r"^<Status>", 2),
    ("sys_tavern", r"^<sys>", 2),
]
SHELL_CLOSE = {
    "memory_file": r"</runtime-memory-file>",
    "memory_sys": r"</memory_system>",
    "skills_list": r"</available_skills>",
    "sys_reminder": r"</system-reminder>",
    "status_bar": r"</Status>",
    "sys_tavern": r"</sys>",
}

# ── 内容规则表（S3）：命中即壳行；blocky 开块延续 ──
CONTENT_RULES = [
    ("runtime_ctx", r"^Current runtime context\.|^Current DSH file policy"
                    r"|^Approval (prompts|policy)|^You are operating with compact"
                    r"|^SEMANTICS AND PRIORITY|^WRITE PROTOCOL"
                    r"|^MNEMON RUNTIME MEMORY PROTOCOL"
                    # 总账决策修正#1（crossmerge 权重榜暴露 ×17 会话的系统声明行）：
                    r"|^The approval policy changed|^The DSH file policy changed",
                    "shell", True),
    ("trunc_ph", r"[…\.]{1,3}\(截断[^)]*完整内容", "shell", False),
    # 决策修正第四轮（总账权重榜残留）：1.0 记忆戳线与技能清单行
    ("mem_stamp_10", r"^自动记忆已启用。工作区", "shell", False),
    ("skill_list_line", r"^-\s*`[\w.\-]+`[:：]", "shell", False),
    ("seal_stamp", r"\[铭文\s*·\s*每轮提醒\s*\d{4}-\d\d-\d\d\]", "shell", False),
    ("mnemon_dir", r"^\[MNEMON\]", "shell", True),
    ("job_notice", r"^background job \S+ .*\[status:", "shell", True),
    ("splitter", r"^§$", "shell", False),
    ("close_tag", r"^</?\w[\w-]*>?$", "shell", False),
    # 行内 HTML（酒馆前端导出：同行开闭多标签，close_tag 不认）
    ("html_inline", r"^<\w+[^>]*>.+</\w+>\s*(<\w+.*</\w+>\s*)*$",
     "shell", False),
    # 1.0 记忆注入块（总账权重榜暴露 ×40 冒充记忆）：八月批无
    # runtime-memory-file 壳，用「[记忆定位 — 读法]」头＋列表体——
    # memcn 块吸收后续列表/§行为回显，中文模板不再入正账。
    ("mem_head_10", r"^\[记忆定位\s*[—-]\s*读法\]", "shell", "memcn"),
    ("media_trace", r"^\[\[media:", "shell", False),  # S1 多模态占位留痕＝壳
]


# ── 路1 外部规则（E 闭环：suspects 判 format → decide 追加此文件 →
#    import 时并入 CONTENT_RULES。冻结字面表零触碰，ablate 天然旁路）──
def head_pat(head: str) -> str:
    """族键→行首正则：N 通配数字串，其余字面转义。"""
    parts = re.split(r"(N+)", head)
    pat = "".join(r"\d+" if p.startswith("N") else re.escape(p)
                  for p in parts if p)
    return "^" + pat


EXT_RULES = Path(__file__).resolve().parent / "shell_rules_ext.json"


def _load_ext_rules():
    try:
        data = json.loads(EXT_RULES.read_text(encoding="utf-8"))
        return [(r["name"], r["pat"], r.get("disp", "shell"),
                 r.get("blocky", False)) for r in data]
    except Exception:
        return []


CONTENT_RULES += _load_ext_rules()
EXEC_PAT = re.compile(r'^\$ |^> |Usage: |Options: |--[\w-]+ <')
DIRECTIVE_PAT = re.compile(r"(要我|帮我|改成|改为|读取|分析|总结|吸取|你能|"
                           r"去看|先.*再|记住|蒸简|精简|试一下|试试|看看)")
CJK_PAT = re.compile(r"[\u4e00-\u9fff]")
# 现实层（哥哥定纲：reality 不看谁说的，看**有没有被应用**——
# 通道只是声明，应用才是事实；一个直接判断不行，要证据链）
HYPOTHETICAL_PAT = re.compile(r"如果|要是|假如|万一|或许|要不要|是否|"
                              r"会不会|可能|打算|应该可以")
# 路0 档案级虚构自声明（酒馆 sys 条/设定声明——自声明大于形态猜测）
FICTION_PAT = re.compile(r"虚构剧情|勿作现实记录|本场景为虚构")
# 星号动作壳＝叙事形态特征（路2）：*动作* 开头
ACTION_SHELL_PAT = re.compile(r"^\*[^*]+\*")


def judge_reality(who: str, text: str, has_action: bool,
                  fiction_mode: bool = False) -> str:
    """已应用＝该发言同轮/次轮有动作事件（tool/call 落地）——
    应用优先于一切身份判定（说了并且做了才是事实）；
    虚构＝档案有路0 虚构自声明时的 model 台词，或星号动作叙事形态；
    假设＝假设壳特征且无动作；陈述＝model 纯汇报无动作；
    发言＝user 纯观点（OOC 行也在此——用户真发言）。"""
    if has_action:
        return "已应用"
    if who == "model":
        if fiction_mode or ACTION_SHELL_PAT.match(text):
            return "虚构"
        return "陈述"
    if HYPOTHETICAL_PAT.search(text):
        return "假设"
    return "发言"


# ══ S1 ══
def events(raw: bytes):
    """格式自动探测后分发——S1 是全管线唯一认识档案格式的地方。
    v1（.dsh-soul/history）：message 空壳，正文在 chunk block-end。
    v4（.dsh/sessions）：message 带正文 parts；source.kind 直宣发言者
    （user＝真人、tool/system＝注入——exec 判定从猜测升级为声明）。"""
    txt = raw.decode("utf-8", errors="replace")
    if '"workspace/changes"' in txt or '"session-log-' in txt:
        return _events_v4(txt)
    return _events_v1(txt)


def _events_v4(txt: str):
    out, cur = [], 0
    action_turns = set()
    for line in txt.splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        t = o.get("type")
        dd = o.get("data") or {}
        if t == "turn/start":
            cur += 1
        elif t == "tool/call":
            action_turns.add(dd.get("turn", cur))
        elif t == "user/message":
            # 只收真人口述：source.kind=="user"（tool/system 注入不进对话）
            src = (dd.get("source") or {}).get("kind")
            if src != "user":
                continue
            c = dd.get("content")
            # 多模态 part 留痕（哥哥实证：对话日志真有图片输入）——
            # 非文本 part 不静默吞，生成占位事件让"这里有过一个图/音/文件"
            # 成为可整理的事实；载荷本体不进文字账（G6 模态闸守仓）
            MEDIA = {"image": "图", "audio": "音", "video": "视",
                     "document": "文件"}
            for p in c if isinstance(c, list) else []:
                if not isinstance(p, dict) or p.get("type") not in MEDIA:
                    continue
                nm = (p.get("name") or p.get("filename")
                      or (p.get("source") or {}).get("media_type") or "")
                out.append((cur, "user",
                            f"[[media:{MEDIA[p['type']]}]] {str(nm)[:60]}"))
            segs = ([p.get("text", "") for p in c if isinstance(p, dict)
                     and p.get("type") == "text"] if isinstance(c, list)
                    else [c] if isinstance(c, str) else [])
            for s in segs:
                if isinstance(s, str) and s.strip():
                    out.append((cur, "user", s))
        elif t == "assistant/message":
            msg = dd.get("message") or {}
            c = msg.get("content")
            MEDIA = {"image": "图", "audio": "音", "video": "视",
                     "document": "文件"}
            for p in c if isinstance(c, list) else []:
                if not isinstance(p, dict) or p.get("type") not in MEDIA:
                    continue
                nm = (p.get("name") or p.get("filename")
                      or (p.get("source") or {}).get("media_type") or "")
                out.append((dd.get("turn", cur), "model",
                            f"[[media:{MEDIA[p['type']]}]] {str(nm)[:60]}"))
            segs = ([p.get("text", "") for p in c if isinstance(p, dict)
                     and p.get("type") == "text"] if isinstance(c, list)
                    else [c] if isinstance(c, str) else [])
            for s in segs:
                if isinstance(s, str) and s.strip():
                    out.append((dd.get("turn", cur), "model", s))
    return out, action_turns


def _events_v1(txt: str):
    out, cur = [], 0
    action_turns = set()
    for line in txt.splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        t = o.get("type")
        if t == "turn/start":
            cur += 1
        elif t == "tool/call":
            dd = o.get("data") or {}
            action_turns.add(dd.get("turn", cur))
        elif t == "assistant/chunk":
            dd = o.get("data") or {}
            ch = dd.get("chunk") or {}
            if ch.get("type") == "block-end":
                blk = ch.get("block") or {}
                # text＝说出口的话；reasoning＝内省，不进口语库
                if blk.get("type") == "text" and blk.get("text"):
                    out.append((dd.get("turn", cur), "model", blk["text"]))
        elif t in ("user/message", "assistant/message"):
            c = (o.get("data") or {}).get("content")
            segs = ([c] if isinstance(c, str) else
                    [p.get("text", "") for p in c if isinstance(p, dict)]
                    if isinstance(c, list) else [])
            for s in segs:
                if isinstance(s, str) and s.strip():
                    out.append((cur, "user" if t == "user/message"
                                else "model", s))
    return out, action_turns


# ══ S2 ══
# 消融模式（哥哥实验令）：关掉一切教过的方言，只留先天结构能力——
# 通用尖括号容器（任何 <tag> 开、</tag> 闭）＋路0 自声明＋词形指令。
GENERIC_OPEN = [("html_tag", r"^<\w[\w-]*[^>]*>", 2)]


def shells(evs, ablate=False):
    """只管结构：壳栈开闭、栈内回显、链、共激活。其余一律 body。"""
    rows, stack, assoc = [], [], {}
    for turn, who, seg in evs:
        memcn = False   # 1.0 记忆注入块模式（[记忆定位] 头触发，消息内有效）
        for para in re.split(r"\n+", seg):
            p = para.strip()
            if len(p) < 4:
                continue
            chain = "-".join(str(s[1]) for s in reversed(stack)) or "0"
            # P7/P8 补装：链串即族键（链相等即同族，零成本聚类）；
            # 链≥4 或连续 2-2-2 → chain_heavy 进慢路（并入 C7 清单）。
            heavy = (len(stack) >= 4
                     or re.search(r"(^|-)2-2-2(-|$)", chain) is not None)
            row = {"turn": turn, "who": who, "text": p[:180],
                   "chain": chain, "family_key": chain,
                   "chain_heavy": heavy}
            opened = None
            for name, pat, lv in (GENERIC_OPEN if ablate else SHELL_OPEN):
                if re.search(pat, p):
                    am = re.search(r'name="([^"]+)"', p)
                    stack.append((name, lv, am.group(1) if am else name))
                    assoc.setdefault(turn, set()).add(stack[-1][2])
                    opened = name
                    break
            if opened:
                rows.append({**row, "disp": "shell"})
                # 自包含壳修正（酒馆测试决策修正第一轮）：同行含闭合符
                # ＝即开即闭，不留栈——否则单行壳（Status/sys）泄漏，
                # 后续一切正文全被压进栈内误判 task。
                cp = r"</\w+>" if ablate else SHELL_CLOSE.get(opened)
                if cp and re.search(cp, p):
                    stack.pop()
                continue
            closed = False
            if ablate:
                if re.search(r"</\w+>", p) and stack:
                    stack.pop()
                    closed = True
            else:
                for name, cp in SHELL_CLOSE.items():
                    if re.search(cp, p) and any(s[0] == name for s in stack):
                        while stack and stack[-1][0] != name:
                            stack.pop()
                        if stack:
                            stack.pop()
                        closed = True
                        break
            if closed:
                rows.append({**row, "disp": "shell"})
                continue
            if stack:
                # 壳栈内四分（损失审计二轮修正：1.0 记忆注入藏在
                # system-reminder 里，无 memory_file 壳可凭——靠
                # [记忆定位] 头触发 memcn 模式，列表条目归回显）：
                top_name = stack[-1][0]
                cjk_here = len(CJK_PAT.findall(p)) / max(1, len(p))
                if not ablate and p.startswith(
                        ("[记忆定位", "[铭文", "以下记忆文本",
                         "The available skill", "The following")) \
                        or not ablate and re.match(
                            r"^\[(用户级记忆|项目长期笔记|最近"
                            r"|近期反思|工作日志)", p) \
                        or not ablate and re.match(
                            r"^\[\d{4}-\d{2}-\d{2}\]\s*-", p):
                    memcn = True      # 1.0 记忆面板全族头（含日志条目行）
                    disp3 = "echo"
                elif memcn and (p.startswith(("- ", "§", "🌸", "*", "`"))
                                or cjk_here < 0.15):
                    disp3 = "echo"
                elif top_name == "memory_file" or cjk_here < 0.15:
                    disp3 = "echo"
                elif not ablate and any(
                        re.search(pt, p)
                        for _n, pt, _d, _b in CONTENT_RULES):
                    disp3 = "echo"   # 栈内模板行（戳线/清单/占位）先过规则尺
                else:
                    disp3 = "task"   # 系统壳内的中文正身＝注入任务
                rows.append({**row, "disp": disp3})
                continue
            rows.append({**row, "disp": "body"})
    return rows, assoc


# ── 节律/隔离/同族 阈值（一把尺一个家：organize 与 suspects 共读）──
RHYTHM_ROUND_RATIO = 0.5    # 轮数比下限（发动机一主判据）
RHYTHM_MIN_TURNS = 3        # 成族最低轮数
RHYTHM_MAX_VARIANTS = 2     # 逐字稳定变体上限
SUSPECT_BUNDLE_TURNS = 5    # 成束共现轮数
SEM_FAMILY_COS = 0.80       # 发动机二：同族 cos 阈（隔离区宽容带）


def _head_key(t: str) -> str:
    """节律普查键：数字归一的 12 字段头前缀。"""
    return re.sub(r"\d+", "N", t.strip()[:12])


def _rhythm_families(rows):
    """第十课发动机一·高频结构识别（路2 兜底位）。双判据：
    ①节律——段头族出现轮数/总轮数 ≥0.5 且 ≥3 轮；
    ②逐字稳定——同段头的全文变体 ≤2（格式逐字重复，内容头同文异）。
    零内容知识，纯算术。"""
    turns_all = {r["turn"] for r in rows}
    ht, seen = Counter(), set()
    variants = {}
    for r in rows:
        hh = _head_key(r["text"])
        key = (r["turn"], hh)
        if key not in seen:
            seen.add(key)
            ht[hh] += 1
        v = variants.setdefault(hh, set())
        if len(v) < 4:
            v.add(r["text"][:60])
    return {h for h, c in ht.items()
            if c >= RHYTHM_MIN_TURNS
            and c / max(1, len(turns_all)) >= RHYTHM_ROUND_RATIO
            and len(variants[h]) <= RHYTHM_MAX_VARIANTS}


# ══ S3 ══
# 优先级链（互斥、自上而下首个命中即定身份，不可调换）：
#   路0 自声明壳 S2 SHELL_OPEN ＞ 规则表 CONTENT_RULES ＞ memcn 块
#   ＞ 块延续 ＞ exec ＞ directive ＞ 节律壳（带 unconfirmed）＞ core
# 覆盖率闸不在本段：它在 S5 memory()，条件含 disp=="core"——故
# ①节律判 shell 的行永不进闸；②节律普查扫 S2 后全量 rows，
# lowcov 行在普查时仍以 body 身份计频（节律＞覆盖率的机械根据）。
# 一句话：结构(S2)＞内容规则(S3)＞频率(S3末)＞覆盖(S5闸)；闸只管 core。
def classify(rows, ablate=False):
    """body 段的内容五态。块延续状态机在本段（内容级，与壳栈无关）。"""
    RHYTHM = _rhythm_families(rows)
    block_kind = None
    for r in rows:
        if r["disp"] != "body":
            continue
        p = r["text"]
        cjk = len(CJK_PAT.findall(p)) / max(1, len(p))
        if block_kind == "memcn" and (p.startswith(("-", "§", "🌸", "*"))
                                      or cjk < 0.15):
            r["disp"] = "echo"
            continue
        if block_kind and block_kind != "memcn" and cjk < 0.15:
            r["disp"] = block_kind
            continue
        block_kind = None
        hit = None
        for name, pat, disp, blocky in ([] if ablate else CONTENT_RULES):
            if re.search(pat, p):
                hit = (name, disp, blocky)
                break
        if hit:
            r["disp"] = hit[1]
            if hit[2]:
                block_kind = hit[2] if isinstance(hit[2], str) else "block"
            continue
        if EXEC_PAT.search(p):
            r["disp"] = "exec"
            block_kind = "exec"
            continue
        if r["who"] == "user" and DIRECTIVE_PAT.search(p):
            r["disp"] = "directive"
            continue
        # 节律壳兜底（路2）：规则表/memcn/块延续/exec/指令全跑完仍漏网，
        # 且每轮必现的段头族 → 结构壳。规则优先于节律，节律只接漏网。
        # 立教纪律补装（P9）：路2 输出一律 unconfirmed——判宽无妨，
        # 错判不许无声沉淀；sentinel C7 把标记行报进慢路复核清单。
        if _head_key(p) in RHYTHM:
            r["disp"] = "shell"
            r["unconfirmed"] = True
            continue
        r["disp"] = "core"
    return rows


# ══ S4 ══
def blocks(rows):
    out, cur = [], None
    for i, r in enumerate(rows):
        if r["disp"] in ("core", "directive", "task"):
            if cur and rows[cur[0]]["turn"] == r["turn"] \
                    and rows[cur[0]]["who"] == r["who"]:
                cur.append(i)
            else:
                cur = [i]
                out.append(cur)
        else:
            cur = None
    return out


# ══ S5 ══
def memory(rows, blks, sem, specs, read_fn, old_status=None,
           action_turns=None, fiction_mode=False):
    action_turns = action_turns or set()
    seen, cores = {}, []
    for b in blks:
        joined = " ".join(rows[i]["text"] for i in b)
        k = hashlib.md5(joined.encode("utf-8")).hexdigest()[:12]
        cov = sem.coverage(joined)
        if k in seen:
            cores[seen[k]]["count"] += 1
            for i in b:
                rows[i]["disp"] = "dup"
                rows[i]["rid"] = seen[k]
            continue
        land = None
        for sp in specs:
            rr = read_fn(joined, sp, sem)
            if rr["level"] is not None:
                land = f"{sp.id}{rr['level']}"
                break
        rid = len(cores)
        seen[k] = rid
        who0 = rows[b[0]]["who"]
        kind = ("指令" if who0 == "user" and any(
                    rows[i]["disp"] == "directive" for i in b)
                else "任务" if any(rows[i]["disp"] == "task" for i in b)
                else "回应" if who0 == "model" else "对话")
        t0 = rows[b[0]]["turn"]
        # 应用证据：同轮或次轮有动作事件（说了并且做了）
        has_action = (t0 in action_turns or (t0 + 1) in action_turns)
        cores.append({"rid": rid, "turn": t0,
                      "who": who0, "paras": len(b), "kind": kind,
                      "reality": judge_reality(who0, joined, has_action,
                                               fiction_mode),
                      "text": joined[:300], "chain": rows[b[0]]["chain"],
                      "count": 1, "cov": round(cov, 2), "land": land,
                      "status": (old_status or {}).get(joined[:60], "未审")})
        for i in b:
            rows[i]["rid"] = rid
            if cov < sem.MIN_COVERAGE and land is None \
                    and rows[i]["disp"] == "core":
                rows[i]["disp"] = "lowcov"
    for i, r in enumerate(rows):
        r["idx"] = i
    return cores


# ══ S6 ══
def organize(raw, sem, specs, read_fn, old_status=None, ablate=False):
    evs, action_turns = events(raw)
    fiction_mode = bool(FICTION_PAT.search(
        raw.decode("utf-8", errors="replace")))
    rows, assoc = shells(evs, ablate)
    classify(rows, ablate)
    blks = blocks(rows)
    cores = memory(rows, blks, sem, specs, read_fn, old_status,
                   action_turns, fiction_mode)
    return {"rows": rows, "cores": cores, "assoc": assoc,
            "action_turns": sorted(action_turns),
            "fiction_mode": fiction_mode}
