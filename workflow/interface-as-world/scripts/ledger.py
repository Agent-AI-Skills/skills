# -*- coding: utf-8 -*-
"""
interface-as-world · 外观账本与品味记忆（零依赖）
用法:
  python ledger.py add <交付文件.html或目录> --project <项目名> [--note "来源：设计师/作品/风格"]
  python ledger.py preference "用户的品味原话" --scope "只用于小红书图文"   # 逐字记录，写明适用范围
  python ledger.py list                                     # 最近交付的外观家族与教训
  python ledger.py check <文件.html...>                      # 与最近 N 条交付的外观撞车提示
数据: ~/.interface-as-world/ledger.json（只存本机，不上传）
用途: 开工前 `ledger.py list`——最近反复出现的样子这次主动避开；交付后 `add` 记一笔。
"""
import argparse, json, re, sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HOME = Path.home() / ".interface-as-world"
DB = HOME / "ledger.json"

# 外观家族签名：粗粒度聚类，够判断「三版挤同一家族 / 和最近项目撞了」即可
FAMILIES = [
    ("warm-paper-serif", r"#F[0-4][0-9F]{2}(E|F)[0-9A-F]|serif|宋|明朝|Noto Serif"),
    ("dark-single-accent", r"#0[B0-9A-F]{2}|#111|#0d1b|dark|酸性|酸绿"),
    ("newspaper", r"column|报纸|细线分栏"),
    ("saas-cards", r"border-radius:\s*\d+px.*shadow|card"),
    ("purple-gradient", r"gradient.*#[89ab]|purple|紫"),
]


def load():
    if DB.exists():
        try:
            return json.loads(DB.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"deliveries": [], "preferences": []}


def save(db):
    HOME.mkdir(parents=True, exist_ok=True)
    DB.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")


def sniff_family(html_text):
    hits = []
    low = html_text.lower()
    for name, pat in FAMILIES:
        if re.search(pat, low, re.I):
            hits.append(name)
    return hits or ["unclassified"]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    a_add = sub.add_parser("add")
    a_add.add_argument("path")
    a_add.add_argument("--project", required=True)
    a_add.add_argument("--note", default="")

    a_pref = sub.add_parser("preference")
    a_pref.add_argument("quote")
    a_pref.add_argument("--scope", default="通用")

    a_list = sub.add_parser("list")
    a_list.add_argument("--limit", type=int, default=8)

    a_check = sub.add_parser("check")
    a_check.add_argument("paths", nargs="+")

    a = ap.parse_args()
    db = load()

    if a.cmd == "add":
        p = Path(a.path)
        texts = []
        if p.is_dir():
            texts = [f.read_text(encoding="utf-8", errors="ignore")
                     for f in p.glob("*.html")]
        elif p.exists():
            texts = [p.read_text(encoding="utf-8", errors="ignore")]
        fams = sorted({f for t in texts for f in sniff_family(t)}) or ["unclassified"]
        db["deliveries"].append({"date": str(date.today()), "project": a.project,
                                 "families": fams, "note": a.note,
                                 "source": str(p.resolve())})
        save(db)
        print(f"已记账：{a.project} → 家族 {fams}" + (f"（{a.note}）" if a.note else ""))
        recent = [d for d in db["deliveries"][-6:-1] if set(d["families"]) & set(fams)]
        for d in recent:
            print(f"[提示] 与最近项目「{d['project']}」({d['date']}) 撞家族："
                  f"{sorted(set(d['families']) & set(fams))}——考虑换骨架，不是换颜色")

    elif a.cmd == "preference":
        db["preferences"].append({"date": str(date.today()),
                                  "quote": a.quote, "scope": a.scope})
        save(db)
        print(f"品味已记（仅存本机 {DB}）：「{a.quote}」 适用范围：{a.scope}")

    elif a.cmd == "list":
        print("== 最近交付（开工前看，主动避开）==")
        for d in db["deliveries"][-a.limit:]:
            print(f"  {d['date']}  {d['project']}  {d['families']}"
                  + (f"  {d['note']}" if d.get("note") else ""))
        print("== 品味偏好（带适用范围，别外溢）==")
        for pf in db["preferences"][-a.limit:]:
            print(f"  {pf['date']}  「{pf['quote']}」  [{pf['scope']}]")

    elif a.cmd == "check":
        recent_fams = [f for d in db["deliveries"][-3:] for f in d["families"]]
        for path in a.paths:
            p = Path(path)
            t = p.read_text(encoding="utf-8", errors="ignore") if p.exists() else ""
            clash = set(sniff_family(t)) & set(recent_fams)
            print(f"{p.name}: {'[撞车] ' + str(sorted(clash)) if clash else 'OK'}")


if __name__ == "__main__":
    main()
