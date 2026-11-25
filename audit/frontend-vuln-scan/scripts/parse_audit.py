# -*- coding: utf-8 -*-
"""解析 pnpm audit --json 输出（utf-8-sig 容错，兼容 advisories/findings 两种结构）。

用法: python -X utf8 parse_audit.py <audit.json>
输出: 严重级别分布 + critical 明细 + high 按包名去重（含依赖路径）。
"""
import json
import re
import sys
import collections


def load_advisories(path):
    data = json.load(open(path, encoding="utf-8-sig"))
    adv = data.get("advisories") or {}
    if not adv and "findings" in data:
        for f in data["findings"]:
            for a in f.get("advisories", []):
                key = str(a.get("id") or a.get("url") or id(a))
                adv[key] = a
    return adv


def paths_of(a):
    paths = []
    for f in a.get("findings") or []:
        paths.extend(f.get("paths") or [])
    return paths or a.get("paths") or ["?"]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    adv = load_advisories(sys.argv[1])
    print("advisories 数:", len(adv))
    sev = collections.Counter(a.get("severity") for a in adv.values())
    print("严重级别分布:", dict(sev))
    print()

    order = {"critical": 0, "high": 1, "moderate": 2, "low": 3}
    print("=== CRITICAL ===")
    for a in sorted(adv.values(), key=lambda x: order.get(x.get("severity"), 9)):
        if a.get("severity") != "critical":
            continue
        print("[%s] %s" % (a.get("module_name"), str(a.get("title", ""))[:70]))
        print("  范围: %s  修复: %s" % (a.get("vulnerable_versions"), a.get("patched_versions")))
        print("  路径: %s" % "; ".join(paths_of(a)[:3]))
    print()

    print("=== HIGH（按包名去重）===")
    seen = {}
    for a in adv.values():
        if a.get("severity") == "high":
            name = a.get("module_name")
            if name not in seen:
                seen[name] = a
    for name, a in sorted(seen.items()):
        print("[%s] %s | %s" % (name, str(a.get("title", ""))[:55], paths_of(a)[0]))


if __name__ == "__main__":
    main()
