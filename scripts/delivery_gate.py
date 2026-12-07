#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""delivery_gate —— 交付前统一验收闸：按文件类型路由到现成的验证器，只收证据。

核心：不自己重写任何验证逻辑。docx/pptx 走 skills 里的 office/validate.py，
xlsx 走 xlsx_recalc.py，py 走 py_compile + 就近测试，svg 走 XML 解析，
md 走结构检查。没找到验证器就如实报 UNVERIFIED——绝不把「没验」包装成「过了」。

用法：
  python scripts/delivery_gate.py <文件...>           # 逐个验，打印 PASS/FAIL/UNVERIFIED
  python scripts/delivery_gate.py --json <文件...>    # 机器可读，退出码：0=全过 1=有FAIL 2=有UNVERIFIED
"""
from __future__ import annotations
import argparse, json, os, subprocess, sys, glob, xml.etree.ElementTree as ET

HOME = os.environ.get("HERMES_HOME") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "hermes")
SK = os.path.join(HOME, "skills")

def _find(skill, *parts):
    hits = glob.glob(os.path.join(SK, "**", skill, *parts), recursive=True)
    return hits[0] if hits else None

def _run(cmd, cwd=None, timeout=90):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return r.returncode, (r.stdout + r.stderr).strip()[:1500]
    except Exception as e:
        return 99, f"{type(e).__name__}: {e}"

def _check(path):
    ext = os.path.splitext(path)[1].lower()
    if not os.path.exists(path):
        return "FAIL", "文件不存在", ""
    if ext in (".docx", ".pptx", ".xlsx"):
        skill = {" .docx": "docx", ".pptx": "pptx", ".xlsx": "xlsx"}.get(ext, ext.strip())
        skill = skill.strip()
        # 优先用 pptx/office 下的统一 validate.py（上游已修过 zipfile/xsd）
        val = _find("pptx", "scripts", "office", "validate.py") or _find(skill, "scripts", "office", "validate.py")
        if val:
            rc, out = _run([sys.executable, val, path])
            ok = ("error" not in out.lower() and "fail" not in out.lower())
            return ("PASS" if rc == 0 and ok else "FAIL"), out, val
        if ext == ".xlsx":
            rec = _find("xlsx", "scripts", "xlsx_recalc.py")
            if rec:
                rc, out = _run([sys.executable, rec, path])
                # 退出码不可信：必须解析 JSON，recalculated:false 或 errors_found 都算不过
                try:
                    j = json.loads(out.splitlines()[-1])
                    good = j.get("recalculated") is True and "errors_found" not in j
                    return ("PASS" if good else "FAIL"), out, rec
                except Exception:
                    return "FAIL", "recalc 输出无法解析为 JSON: " + out, rec
        return "UNVERIFIED", f"没找到 {ext} 的验证器", ""
    if ext == ".py":
        rc, out = _run([sys.executable, "-m", "py_compile", path])
        if rc != 0:
            return "FAIL", out, "py_compile"
        # 就近测试：同目录/父目录的 test_*.py
        d = os.path.dirname(path) or "."
        tests = glob.glob(os.path.join(d, "test_*.py")) + glob.glob(os.path.join(os.path.dirname(d), "test_*.py"))
        if tests:
            rc, out = _run([sys.executable, "-m", "pytest", "-q", tests[0]], cwd=d)
            return ("PASS" if rc == 0 else "FAIL"), out, tests[0]
        return "PASS", "py_compile OK；无就近测试", "py_compile"
    if ext == ".svg":
        try:
            ET.parse(path); return "PASS", "XML 合法", "ElementTree"
        except Exception as e:
            return "FAIL", str(e), "ElementTree"
    if ext in (".md", ".txt"):
        t = open(path, encoding="utf-8", errors="replace").read()
        issues = []
        if t.startswith("---"):
            if t.count("---") < 2: issues.append("frontmatter 未闭合")
        if "\x00" in t: issues.append("含 NUL")
        return ("FAIL" if issues else "PASS"), "; ".join(issues) or "结构 OK", "内置结构检查"
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
        sig = open(path, "rb").read(8)
        magic = b"\x89PNG" if ext == ".png" else b"\xff\xd8" if ext in (".jpg", ".jpeg") else b"GIF" if ext == ".gif" else b"RIFF"
        return ("PASS" if sig.startswith(magic) else "FAIL"), f"magic={sig[:4]!r}", "文件头"
    return "UNVERIFIED", f"无 {ext} 的验证器，需人工验", ""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    results = []
    for f in a.files:
        status, detail, tool = _check(f)
        results.append({"file": f, "status": status, "tool": tool, "detail": detail})
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print(f"[{r['status']:<11}] {r['file']}  ({r['tool'] or 'no-tool'})")
            if r["status"] != "PASS":
                print("          " + r["detail"].replace("\n", "\n          ")[:400])
    if any(r["status"] == "FAIL" for r in results): return 1
    if any(r["status"] == "UNVERIFIED" for r in results): return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
