#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""bulk_edit —— 批量多文件改写：默认 dry-run，diff 预览，--apply 才落盘并自动备份。

碰用户文件是高风险操作，所以三道保险：
1. 默认只预览不写；必须显式 --apply。
2. apply 前整目录备份到 <root>/.bulk_backup/<时间戳>/，只备份会被改的文件。
3. 每次写前核对原文仍等于预览时的内容（防中途有人改过）；不一致就跳过并报。

用法：
  python scripts/bulk_edit.py <目录> --glob '*.py' --old 'foo' --new 'bar'
  python scripts/bulk_edit.py <目录> --glob '*.py' --old 'foo' --new 'bar' --apply
  python scripts/bulk_edit.py <目录> --restore .bulk_backup/20261124-195800
  --regex 把 --old 当正则（默认字面）
  --exclude 可重复，排除 glob
"""
from __future__ import annotations
import argparse, glob as g, os, re, shutil, sys, time

def collect(root, pattern, excludes, old, new, is_regex):
    hits = []
    rx = re.compile(old) if is_regex else None
    for p in g.glob(os.path.join(root, pattern), recursive=True):
        if not os.path.isfile(p): continue
        if any(g.fnmatch.fnmatch(p, os.path.join(root, e)) or g.fnmatch.fnmatch(os.path.basename(p), e) for e in excludes):
            continue
        try:
            t = open(p, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        nt = rx.sub(new, t) if is_regex else t.replace(old, new)
        if nt != t:
            hits.append((p, t, nt))
    return hits

def preview(hits):
    print(f"命中 {len(hits)} 个文件（预览，未写入）：")
    for p, t, nt in hits[:40]:
        n = sum(1 for a, b in zip(t.splitlines(), nt.splitlines()) if a != b)
        print(f"  {p}  改动行≈{n}")
    if len(hits) > 40: print(f"  ...还有 {len(hits)-40} 个")
    print("加 --apply 才会写入。")

def apply(root, hits):
    if not hits:
        print("无命中，不写。"); return 0
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bak = os.path.join(root, ".bulk_backup", stamp)
    os.makedirs(bak, exist_ok=True)
    done = skipped = 0
    for p, t, nt in hits:
        cur = open(p, encoding="utf-8").read()
        if cur != t:
            print(f"  跳过（内容已变）: {p}"); skipped += 1; continue
        shutil.copy2(p, os.path.join(bak, os.path.basename(p)))
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(nt)
        done += 1
    print(f"写入 {done} 个，跳过 {skipped} 个。备份：{bak}")
    print(f"回滚：python scripts/bulk_edit.py {root} --restore .bulk_backup/{stamp}")
    return 0 if skipped == 0 else 2

def restore(root, rel):
    bak = rel if os.path.isabs(rel) else os.path.join(root, rel)
    if not os.path.isdir(bak):
        print("备份目录不存在:", bak); return 2
    n = 0
    for f in os.listdir(bak):
        s = os.path.join(bak, f)
        # 只还原到同名文件存在的位置：扫描 root 下同名
        for p in g.glob(os.path.join(root, "**", f), recursive=True):
            if ".bulk_backup" in p: continue
            shutil.copy2(s, p); n += 1
    print(f"从 {bak} 还原 {n} 个文件"); return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--glob", default="**/*")
    ap.add_argument("--old", required=False); ap.add_argument("--new", default="")
    ap.add_argument("--regex", action="store_true")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--restore")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    if not os.path.isdir(root):
        print("目录不存在:", root); return 2
    if a.restore:
        return restore(root, a.restore)
    if a.old is None:
        print("需要 --old（或 --restore）"); return 2
    hits = collect(root, a.glob, a.exclude, a.old, a.new, a.regex)
    if a.apply:
        return apply(root, hits)
    preview(hits)
    return 0

if __name__ == "__main__":
    sys.exit(main())
