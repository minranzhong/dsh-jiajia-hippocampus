r"""changelog.py —— 第十六层·变更台账（文件版本演变轨迹）

查证起点（2026-12-09）：本工作区无 git——文件演变此前只有三块碎片
（数据文件里的当前 fp 字段／受管文档 rev 链／日志文字叙述），
没有"哪个文件在何时被谁改成了什么指纹"的结构化账。

本层补的就是这本账：**append-only 台账**（与每日日志同族纪律，
只追加不覆盖），每条＝(时间, 文件, 操作, 指纹, 作者, 摘要, 任务线程)。

  op：create 出生 / update 修改 / rebuild 重建（脚本产物）/
      freeze 冻结（定稿字节锁）/ backfill 追记（历史回填，fp 不可得）
  actor：作者 / 佳佳 / script:<名字>（机器改的必须署机器名——
      发言者≠通道，改文件同理：写者≠调用的人）
  thread：接概念层的任务线程字段——"这次改动属于哪件事"可查。

下游：history(file) 看一个文件的演变链；history(thread=...) 看
一件事动过哪些文件；台账本身＝哨兵 C 系列的候选料（rebuild 频率、
无记录更新都是可体检的异常）。
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

PKG = Path(__file__).resolve().parent
PROJECT_ROOT = PKG.parent.parent          # 海马体V1_坐标系统_…/
DEFAULT_LOG = PROJECT_ROOT / "change_log.json"


def _fp(path: Path) -> Optional[str]:
    if not path.is_file():
        return None
    return hashlib.md5(path.read_bytes()).hexdigest()[:8]


def log(file: str, op: str, summary: str, actor: str = "佳佳",
        thread: str = "", log_path: Optional[Path] = None) -> dict:
    """追加一条。file 相对项目根；不存在的文件 fp_after＝None（如实）。"""
    lp = Path(log_path) if log_path else DEFAULT_LOG
    entries = json.loads(lp.read_text(encoding="utf-8")) if lp.is_file() else []
    p = (PROJECT_ROOT / file) if not Path(file).is_absolute() else Path(file)
    rec = {"time": datetime.now().strftime("%Y-%m-%d %H:%M"),
           "file": file, "op": op, "actor": actor,
           "fp_after": _fp(p) if p.is_file() else None,
           "summary": summary, "thread": thread}
    entries.append(rec)
    lp.write_text(json.dumps(entries, ensure_ascii=False, indent=1),
                  encoding="utf-8")
    return rec


def safe_log(file: str, op: str, summary: str, actor: str,
             thread: str = "", log_path: Optional[Path] = None):
    """机器写者留痕专用：旁路不阻断主管线（写账失败只 stderr 一行提示）。
    actor 规范：script:<脚本名> / script:cli.<cmd>——写者≠调用者。"""
    try:
        try:
            rel = str(Path(file).resolve().relative_to(PROJECT_ROOT))
        except Exception:
            rel = file
        return log(rel, op, summary, actor=actor, thread=thread,
                   log_path=log_path)
    except Exception as e:
        print(f"[台账旁路失败] {type(e).__name__}: {e}", file=sys.stderr)
        return None


def history(file: str = "", thread: str = "", actor: str = "",
            log_path: Optional[Path] = None) -> List[dict]:
    lp = Path(log_path) if log_path else DEFAULT_LOG
    if not lp.is_file():
        return []
    out = json.loads(lp.read_text(encoding="utf-8"))
    if file:
        out = [e for e in out if file in e["file"]]
    if thread:
        out = [e for e in out if e.get("thread") == thread]
    if actor:
        out = [e for e in out if e["actor"].startswith(actor)]
    return out
