r"""T1 单发后台任务模板（佳佳写法骨架，出处 bg_run.py 真件 12-11）

用法：复制本文件改名 → 填 TASK 段 → python 新件.py → 跑完自退。
纪律自动带上：心跳原子写/无管道/固定临时名/独立对账/台账/单发。
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PROG = Path(r"<本机路径>")


def beat(name, doc):                      # 纪律 heartbeat＋atomic_write
    PROG.mkdir(parents=True, exist_ok=True)
    doc["heartbeat"] = time.strftime("%F %T")
    p = PROG / f"{name}.json"
    with open(str(p) + ".tmp", "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    os.replace(str(p) + ".tmp", p)       # 半截文件防线


def run(name, argv, expects=()):          # expects=[("文件","标记"),...]
    out = PROG / f"{name}.out.log"
    out.unlink(missing_ok=True)           # 纪律 fixed_tmp：清残留
    t0 = time.time()
    fh = open(out, "w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(argv, stdout=fh, stderr=subprocess.STDOUT)
    # ↑ 纪律 no_pipe_capture：输出直落文件句柄，不经管道（沙箱已知墙）
    rec = {"name": name, "pid": proc.pid, "status": "running"}
    beat(name, rec)
    while proc.poll() is None:
        time.sleep(5)
        rec["elapsed"] = round(time.time() - t0, 1)
        beat(name, rec)
    fh.close()
    verify = [{"expect": f"{f}={m}", "ok": Path(f).is_file()
               and m in Path(f).read_text("utf-8", errors="replace")}
              for f, m in expects]        # 纪律 no_self_trust：独立对账
    rec.update(status="done" if proc.returncode == 0 and
               all(v["ok"] for v in verify) else
               ("verify_fail" if proc.returncode == 0 else "failed"),
               exit=proc.returncode, seconds=round(time.time() - t0, 1),
               verify=verify)
    beat(name, rec)
    with open(PROG / "bg_run台账.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")   # 纪律 ledger
    print(rec["status"])
    return 0 if rec["status"] == "done" else 1
    # ↑ 纪律 one_shot：到此进程自退，绝不留守护循环


if __name__ == "__main__":                # ── TASK 段：填这里 ──
    sys.exit(run("示例任务",
                 [sys.executable, "要跑的脚本.py"],
                 expects=[("产物路径.json", "关键标记")]))
