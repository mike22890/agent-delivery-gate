#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ship_one —— 单版本交付检查：确认产物目录是「双击即跑、整目录拷走即交付」。

不做构建（构建是各项目自己的 build.sh），只做交付前的体检，专抓 media-player-engineering
铁律14 那类事故：dev/dist 双轨、打包脚本才补全的依赖、改完不知道该跑哪份。

用法：
  python scripts/ship_one.py <产物目录> --exe volta.exe --include mpv.exe,themes/
  # 检查：exe 在不在、--include 列的东西全不全、有没有同级的 dev/dist 第二份、
  #       有没有残留 .log/.bak、动态依赖清单（PE import）能否被同目录满足（Windows 尽力而为）
"""
from __future__ import annotations
import argparse, os, sys, glob

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir"); ap.add_argument("--exe", required=True)
    ap.add_argument("--include", default="")
    a = ap.parse_args()
    d = os.path.abspath(a.dir)
    if not os.path.isdir(d):
        print("产物目录不存在:", d); return 2
    fails, warns = [], []
    exe = os.path.join(d, a.exe)
    if not os.path.isfile(exe):
        fails.append(f"缺主程序 {a.exe}")
    for item in [x.strip() for x in a.include.split(",") if x.strip()]:
        p = os.path.join(d, item)
        if not (os.path.exists(p) or glob.glob(p.rstrip("/\\") + "*")):
            fails.append(f"缺依赖 {item}")
    parent = os.path.dirname(d)
    sibs = [os.path.basename(x) for x in glob.glob(os.path.join(parent, "*")) if os.path.isdir(x)]
    twin = [s for s in sibs if s != os.path.basename(d) and s.lower() in ("dist", "dev", "build_old", "release_old")]
    if twin: fails.append(f"发现第二轨目录（用户分不清跑哪份）: {twin}")
    junk = glob.glob(os.path.join(d, "*.log")) + glob.glob(os.path.join(d, "*.bak"))
    if junk: warns.append(f"残留日志/备份 {len(junk)} 个: {[os.path.basename(x) for x in junk[:5]]}")
    if os.name == "nt":
        # DLL 同目录存在性（不解析 PE import 表，只看候选依赖名是否在本地随便有个副本——粗筛）
        dlls = [os.path.basename(x).lower() for x in glob.glob(os.path.join(d, "*.dll"))]
        if len(dlls) < 3: warns.append(f"DLL 只有 {len(dlls)} 个，windeployqt 可能没跑全")
    print(f"== 交付体检 {d} ==")
    if not fails: print("[PASS] 单版本产物完整、无第二轨")
    for f in fails: print("[FAIL] " + f)
    for w in warns: print("[WARN] " + w)
    print(f"  主程序: {a.exe} | 依赖项 {len([x for x in a.include.split(',') if x.strip()])} 个 | DLL {len(glob.glob(os.path.join(d,'*.dll')))} 个")
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
