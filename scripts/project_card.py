#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""project_card —— 任意项目目录的跨会话交接卡（handoff.py 的通用版）。

handoff.py 写死在 persona/ 下，服务 Hermes 自己；这个跟着项目走：在任意目录
生成/读取 PROJECT_CARD.md，新会话不管从哪进来，先读这一张卡就知道：
目标、现状、验过的、没验的、下一步、续接点、回退点。

零网络零模型，纯本地文件。不自动扫描代码（扫描会猜错），只如实记录你喂进去的字段。

用法：
  python scripts/project_card.py write <项目目录> --goal "..." --status "..." \
      --verified "命令→证据" [--unverified "..."] --next "..." --resume "文件:行 改这里" \
      [--rollback "备份路径"]
  python scripts/project_card.py boot  <项目目录>     # 打印卡片（带过期提示）
  python scripts/project_card.py log   <项目目录>     # 看历史
落点：<项目目录>/PROJECT_CARD.md + .project_card_history.jsonl
"""
from __future__ import annotations
import argparse, json, os, sys, time, datetime

CARD = "PROJECT_CARD.md"
HIST = ".project_card_history.jsonl"

def _paths(d):
    return os.path.join(d, CARD), os.path.join(d, HIST)

def write(a):
    d = os.path.abspath(a.dir)
    if not os.path.isdir(d):
        print("目录不存在:", d); return 2
    card, hist = _paths(d)
    rec = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "goal": a.goal, "status": a.status,
        "verified": a.verified, "unverified": a.unverified or "",
        "next": a.next, "resume": a.resume,
        "rollback": a.rollback or "",
    }
    body = (
        "# 项目交接卡\n\n"
        f"- 更新：{rec['ts']}\n"
        f"- 目标：{rec['goal']}\n"
        f"- 现状：{rec['status']}\n\n"
        "## 验过（命令→证据）\n" + (rec["verified"] or "（无）") + "\n\n"
        "## 没验 / 已知坑\n" + (rec["unverified"] or "（无，若真无就写「无」——空白是不确定）") + "\n\n"
        "## 下一步\n" + rec["next"] + "\n\n"
        "## 续接点\n" + rec["resume"] + "\n\n"
        "## 回退点\n" + (rec["rollback"] or "（无）") + "\n"
    )
    with open(card, "w", encoding="utf-8") as f:
        f.write(body)
    with open(hist, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"卡片写好：{card}")
    print(f"  目标：{rec['goal']}")
    print(f"  下一步：{rec['next']}")
    return 0

def boot(a):
    d = os.path.abspath(a.dir)
    card, _ = _paths(d)
    if not os.path.exists(card):
        print("无 PROJECT_CARD.md——新项目，或上次没写就退了（正是要防的病）。")
        return 1
    t = open(card, encoding="utf-8").read()
    import re
    m = re.search(r"更新：([\dT:\-]+)", t)
    fresh = ""
    if m:
        try:
            age = (datetime.datetime.now() - datetime.datetime.fromisoformat(m.group(1))).total_seconds() / 3600
            fresh = "（刚写）" if age < 6 else f"（{age:.0f}小时前，可能过时）"
        except Exception:
            pass
    print(f"== 项目交接卡 {fresh} ==")
    print(t)
    return 0

def log(a):
    d = os.path.abspath(a.dir)
    _, hist = _paths(d)
    if not os.path.exists(hist):
        print("无交接历史"); return 0
    lines = open(hist, encoding="utf-8").read().splitlines()
    print(f"交接历史 {len(lines)} 条：")
    for l in lines[-8:]:
        r = json.loads(l)
        print(f"  {r['ts'][:16]} {r.get('status','')[:60]}")
    return 0

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("write"); p.add_argument("dir")
    for k in ("goal", "status", "verified", "next", "resume"):
        p.add_argument("--" + k, required=True)
    p.add_argument("--unverified", default=""); p.add_argument("--rollback", default="")
    p2 = sub.add_parser("boot"); p2.add_argument("dir")
    p3 = sub.add_parser("log"); p3.add_argument("dir")
    a = ap.parse_args()
    return {"write": write, "boot": boot, "log": log}[a.cmd](a)

if __name__ == "__main__":
    sys.exit(main())
