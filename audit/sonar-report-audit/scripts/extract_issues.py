#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析 ReflectSonar 导出的 SonarQube 报告 PDF 提取文本。

用法: python -X utf8 extract_issues.py <报告提取.txt> <源码包名关键词>
输出: 章节小计 / 文件聚合 / 规则聚合 / 去重后独立 issue 数, 明细落 issues.csv

前置: PDF 文本提取按 image-pdf-reading 第 1 步完成(文本型才走本流程)。
"""
import csv
import re
import sys
import collections


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    src, pkg = sys.argv[1], sys.argv[2]

    text = open(src, encoding="utf-8").read()
    # 1) 剥 HTML 标签 2) 压平: 版面折行把路径/行号/规则切碎, 必须压平才能匹配
    clean = re.sub(r"<[^>]+>", "", text)
    flat = clean.replace("\n", "").replace(" ", "")

    def locate(kw, start):
        m = re.search(kw, flat[start:])
        if not m:
            raise ValueError(f"章节未找到: {kw}")
        return start + m.start()

    # 章节定位: 在压平文本上重新 search(清洗后偏移漂移); 跳过开头看板
    sec_sec = locate(r"SecurityIssues", 500)
    sec_rel = locate(r"ReliabilityIssues", sec_sec + 100)
    sec_main = locate(r"MaintainabilityIssues", sec_rel + 100)
    sec_hs = locate(r"SecurityHotspots", sec_main + 100)
    sections = {
        "Security": flat[sec_sec:sec_rel],
        "Reliability": flat[sec_rel:sec_main],
        "Maintainability": flat[sec_main:sec_hs],
    }

    # issue 锚点; 归属路径取锚点前 500 字符内最近一个 <pkg>.../*.java 片段
    anchor = re.compile(r"\(Line(\d+)\)java:(S\d+)")
    path_frag = re.compile(
        rf"([\w/.\[\]-]*?{re.escape(pkg)}/([\w/.\[\]-]+?)\.java)"
    )

    rows = []
    for name, body in sections.items():
        for m in anchor.finditer(body):
            line_no, rule = m.group(1), m.group(2)
            back = body[max(0, m.start() - 500): m.start()]
            fm = None
            for pm in path_frag.finditer(back):
                fm = pm
            path = fm.group(2) + ".java" if fm else "<未知>"
            rows.append((name, path, line_no, rule))

    print(f"锚点总数: {len(rows)}")
    for name in sections:
        n = sum(1 for r in rows if r[0] == name)
        print(f"  {name}: {n}")

    uniq = sorted(set((p, l, r) for _, p, l, r in rows))
    print(f"去重后独立 issue: {len(uniq)}")

    files = collections.Counter(p for p, l, r in uniq)
    print("\n=== 按文件(去重后) ===")
    for f, c in files.most_common():
        print(f"{c:4d}  {f}")

    rules = collections.Counter(r for p, l, r in uniq)
    print("\n=== 按规则(去重后) ===")
    for r, c in rules.most_common():
        print(f"{c:4d}  S{r[1:] if r.startswith('S') else r}")

    out = src.rsplit(".", 1)[0] + "-issues.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["chapter", "file", "line", "rule", "dedup_key"])
        for name, path, line_no, rule in rows:
            w.writerow([name, path, line_no, rule, f"{path}:{line_no}:{rule}"])
    print(f"\n明细已落盘: {out}")


if __name__ == "__main__":
    main()
