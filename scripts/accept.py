#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""accept.py —— 项目验收闸。只干一件事：把「我说完成了」变成「这串命令按顺序过了」。

为什么要有：编代码 agent 的自报成功率不可信（arXiv 2606.09863 里 false success 占单控域失败
的 45–48%，AppWorld 上 75.8%；2611.25760 专门统计「工作报告与轨迹不符」）。自报没法审，
外部命令回显可以。

用法：
    python scripts/accept.py <项目目录或 accept.json> [--list] [--only ID] [--json]

accept.json（写在项目根，写代码之前就写）：
    {
      "project": "视频播放器",
      "gates": [
        {"id": "骨架跑通", "layer": "e2e",  "cmd": "python app.py --selftest"},
        {"id": "解封装",   "layer": "core", "cmd": "python demux.py --selftest", "ok": "contains:PTS"},
        {"id": "界面起得来", "layer": "ui",  "cmd": "python -m ui --smoke", "timeout": 90}
      ]
    }

ok 三种写法：exit0（默认）| contains:文本 | notcontains:文本
必须有至少一条 layer=e2e（Cockburn 的 walking skeleton：先让一根线端到端通，再长肉）。
一条挂了立刻停，报出是哪一层挂的 —— 这就是「分块」的实际作用：不是文件拆得细，
是坏了能立刻指出坏在哪个区。

退出码：0 全过 / 1 有闸挂 / 2 配置或用法错
"""
import json
import os
import subprocess
import sys
import time

SKELETON_LAYER = "e2e"
TAIL_LINES = 12


def die(msg, code=2):
    print(f"CONFIG ERROR: {msg}")
    sys.exit(code)


def load(path):
    if os.path.isdir(path):
        path = os.path.join(path, "accept.json")
    if not os.path.isfile(path):
        die(f"找不到 {path}")
    try:
        with open(path, encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except json.JSONDecodeError as e:
        die(f"accept.json 不是合法 JSON：{e}")
    gates = cfg.get("gates")
    if not isinstance(gates, list) or not gates:
        die("gates 为空，没有可跑的闸")
    for i, g in enumerate(gates):
        if not g.get("id") or not g.get("cmd"):
            die(f"第 {i + 1} 个 gate 缺 id 或 cmd")
    if not any(g.get("layer") == SKELETON_LAYER for g in gates):
        die("缺端到端闸（layer=e2e）：先写一条「一根线端到端跑通」的闸，再写别的", 2)
    return os.path.dirname(os.path.abspath(path)), cfg


def judge(gate, code, out):
    ok = gate.get("ok", "exit0")
    if ok == "exit0":
        return code == 0, "退出码 %d" % code
    if ok.startswith("contains:"):
        want = ok[len("contains:"):]
        hit = want in out
        return hit, "要出现「%s」%s" % (want, "，找到了" if hit else "，没找到")
    if ok.startswith("notcontains:"):
        want = ok[len("notcontains:"):]
        hit = want not in out
        return hit, "不许出现「%s」%s" % (want, "" if hit else "，出现了")
    die(f"{gate['id']} 的 ok 写法不认识：{ok}")


def run_gate(root, gate):
    timeout = gate.get("timeout", 120)
    started = time.time()
    try:
        p = subprocess.run(
            gate["cmd"], cwd=root, shell=True, capture_output=True,
            timeout=timeout, text=True, encoding="utf-8", errors="replace",
        )
        out = (p.stdout or "") + (p.stderr or "")
        code = p.returncode
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or "") + (e.stderr or "")) if e.stdout or e.stderr else ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        code = -9
        out += f"\n[超时 {timeout}s]"
    return code, out, time.time() - started


def scaffold(target, name):
    """新建项目：accept.json 先落地，而且里面的闸默认是红的。
    目的不是省事，是把「忘了写验收」变成「跑不过」。"""
    os.makedirs(target, exist_ok=True)
    path = os.path.join(target, "accept.json")
    if os.path.exists(path):
        die(f"{path} 已存在，不覆盖")
    cfg = {
        "project": name,
        "gates": [
            {"id": "骨架跑通", "layer": "e2e",
             "cmd": "exit 1", "ok": "exit0",
             "_note": "改成真命令：能不能一条线端到端跑完，退出码 0 才算通"},
            {"id": "模块自检", "layer": "core",
             "cmd": "exit 1", "ok": "exit0",
             "_note": "每个模块自带 --selftest，坏了能指认到区"},
        ],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print(f"建好了 {path}")
    print("两条闸现在都是 exit 1，也就是红的。写代码之前先把它们改成真命令。")
    return 0


def install_hook(target):
    """把闸挂到 git 提交上：触发点是「提交」这个动作，不是谁记得跑。"""
    root = os.path.abspath(target)
    gitdir = os.path.join(root, ".git")
    if not os.path.isdir(gitdir):
        die(f"{root} 不是 git 仓库（没有 .git）")
    hooks = os.path.join(gitdir, "hooks")
    os.makedirs(hooks, exist_ok=True)
    hook = os.path.join(hooks, "pre-commit")
    me = os.path.abspath(__file__).replace("\\", "/")
    body = (
        "#!/bin/sh\n"
        "# 由 accept.py --install-hook 生成：提交前跑项目验收闸，红的不许提交\n"
        'PY=python3; command -v python3 >/dev/null 2>&1 || PY=python\n'
        f'exec "$PY" "{me}" "$(git rev-parse --show-toplevel)" --all\n'
    )
    with open(hook, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    try:
        os.chmod(hook, 0o755)
    except OSError:
        pass
    print(f"已挂 {hook}")
    print("接下来：git commit 时闸会自动跑，挂了就提交不了。")
    return 0


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = [a for a in argv[1:] if a.startswith("--")]
    if not args:
        die("用法：accept.py <项目目录或 accept.json> [--list] [--only ID] [--json] [--all]\n"
            "      accept.py --new <目录> --name 项目名\n"
            "      accept.py --install-hook <目录>")

    if "--new" in flags:
        target = args[0]
        name = "未命名"
        for f in flags:
            if f.startswith("--name="):
                name = f.split("=", 1)[1]
        return scaffold(target, name)

    if "--install-hook" in flags:
        return install_hook(args[0])

    root, cfg = load(args[0])
    gates = cfg["gates"]
    if "--list" in flags:
        for g in gates:
            print(f"{g.get('layer', '?'):8s} {g['id']:16s} {g['cmd']}")
        return 0

    only = None
    for f in flags:
        if f.startswith("--only="):
            only = f.split("=", 1)[1]
    if only:
        gates = [g for g in gates if g["id"] == only]
        if not gates:
            die(f"没有叫 {only} 的闸")

    results = []
    failed = None
    run_all = "--all" in flags
    for g in gates:
        code, out, secs = run_gate(root, g)
        ok, why = judge(g, code, out)
        results.append({"id": g["id"], "layer": g.get("layer"), "ok": ok,
                        "why": why, "secs": round(secs, 1), "tail": out.strip().splitlines()[-TAIL_LINES:]})
        if not ok and failed is None:
            failed = (g, out)
        if not ok and not run_all:
            break

    if "--json" in flags:
        print(json.dumps({"project": cfg.get("project"), "results": results,
                          "stopped_at": failed[0]["id"] if failed else None},
                         ensure_ascii=False, indent=2))
    else:
        print(f"== {cfg.get('project', os.path.basename(root))}  ({len(results)}/{len(gates)} 条闸)")
        for r in results:
            print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['layer']:8s} {r['id']:16s} {r['secs']:6.1f}s  {r['why']}")
        bad = [r["id"] for r in results if not r["ok"]]
        if bad:
            print(f"\n挂的闸：{', '.join(bad)}")
            g, out = failed
            tail = out.strip().splitlines()[-TAIL_LINES:]
            print(f"--- 第一个挂在「{g['id']}」（{g.get('layer')}）---")
            print("\n".join(tail) if tail else "(这条闸没有任何输出)")
    return 0 if failed is None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
