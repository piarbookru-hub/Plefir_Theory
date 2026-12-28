#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Поиск по канцелярии и контенту проекта «Теория Плэфира».

Примеры:
    python _research/tools/search.py "тёмная материя"
    python _research/tools/search.py "планета звезда" --any
    python _research/tools/search.py "скопления" --lang en
    python _research/tools/search.py --id H-038
    python _research/tools/search.py --status "открыт"
    python _research/tools/search.py "Q-050" --json

Коды возврата: 0 — найдено; 1 — ничего не найдено; 2 — ошибка аргументов.
Только стандартная библиотека Python 3.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "_research"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def norm(text):
    return text.lower().replace("ё", "е")


def parse_records(path):
    rows = []
    if not path.exists():
        return rows
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if re.match(r"^\|\s*[PHQD]-\d{3}\s*\|", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append({"line": lineno, "raw": line, "cells": cells})
    return rows


def iter_files(args):
    roots = []
    if args.where in ("all", "research"):
        roots.append(RES)
    if args.where in ("all", "content"):
        roots.append(ROOT / "content")
    if args.where in ("all", "corpus"):
        roots.append(ROOT / "_corpus")
    if args.html:
        roots.extend([ROOT / "ru", ROOT / "en"])
    exts = {".md", ".txt"}
    if args.html:
        exts.add(".html")
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in exts:
                continue
            try:
                rel = p.relative_to(ROOT)
            except ValueError:
                continue
            parts = rel.parts
            if "__pycache__" in parts or ".git" in parts:
                continue
            if root == RES and ("tools" in parts or (p == RES / "INDEX.md" and not args.include_index)):
                continue
            en = "en" in parts
            if args.lang == "en" and not en:
                continue
            if args.lang == "ru" and en:
                continue
            yield p, rel.as_posix()


def excerpt(line, terms, width=110):
    s = line.strip()
    if not s:
        return ""
    nl = norm(s)
    pos = -1
    for t in terms:
        k = nl.find(t)
        if k >= 0 and (pos < 0 or k < pos):
            pos = k
    limit = width * 2
    if pos < 0 or len(s) <= limit + 20:
        return s[:limit + 20] + ("…" if len(s) > limit + 20 else "")
    start = max(0, pos - width)
    end = min(len(s), pos + width + max(len(t) for t in terms))
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(s) else ""
    return prefix + s[start:end].strip() + suffix


def do_text_search(args):
    raw_query = (args.query or "").strip()
    if not raw_query:
        print("Укажите поисковый запрос (или используйте --id / --status).", file=sys.stderr)
        return 2
    if args.exact:
        phrase = norm(raw_query)
        terms = [phrase]
    else:
        phrase = None
        terms = [norm(w) for w in re.split(r"\s+", raw_query) if w.strip()]
    if not terms:
        print("Пустой запрос.", file=sys.stderr)
        return 2

    matches = []
    files_scanned = 0
    for p, rel in iter_files(args):
        files_scanned += 1
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            nl = norm(line)
            if phrase is not None:
                hit = phrase in nl
            elif args.any:
                hit = any(t in nl for t in terms)
            else:
                hit = all(t in nl for t in terms)
            if not hit:
                continue
            score = 0
            for t in terms:
                score += nl.count(t) * 2
            if phrase is not None:
                score += 60
            if re.match(r"^\s*#", line):
                score += 25
            if re.match(r"^\s*\|\s*[PHQD]-\d{3}\s*\|", line):
                score += 25
            matches.append({
                "file": rel,
                "line": lineno,
                "text": excerpt(line, terms, args.width),
                "score": score,
            })

    total = len(matches)
    files_hit = len(set(m["file"] for m in matches))
    mode = "точная фраза" if phrase is not None else ("любое слово" if args.any else "все слова")

    if args.json:
        payload = {
            "query": raw_query,
            "mode": mode,
            "files_scanned": files_scanned,
            "total": total,
            "files": files_hit,
            "matches": matches,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if total else 1

    if not matches:
        print(f"Ничего не найдено: «{raw_query}» ({mode}). Проверено файлов: {files_scanned}.")
        return 1

    if args.files_only:
        by_file = Counter(m["file"] for m in matches)
        print(f"Запрос: «{raw_query}» ({mode}) · совпадений: {total} в {files_hit} файлах")
        for f, c in sorted(by_file.items(), key=lambda kv: (-kv[1], kv[0]))[:args.limit]:
            print(f"  {c:4d}  {f}")
        return 0

    matches.sort(key=lambda m: (-m["score"], m["file"], m["line"]))
    shown = matches[:args.limit]
    head = f"Запрос: «{raw_query}» ({mode}) · найдено: {total} в {files_hit} файлах"
    if len(shown) < total:
        head += f" · показано {len(shown)}"
    print(head)

    grouped = {}
    order = []
    for m in shown:
        if m["file"] not in grouped:
            grouped[m["file"]] = []
            order.append(m["file"])
        grouped[m["file"]].append(m)
    for f in order:
        print()
        print(f)
        for m in grouped[f]:
            print(f"  {m['line']:>5}: {m['text']}")
    return 0


def cmd_id(args):
    rid = (args.id or "").strip().upper()
    if not re.fullmatch(r"[PHQD]-\d{3}", rid):
        print(f"Неверный ID: {args.id!r}. Ожидается вид P-001, H-038, Q-050, D-063.", file=sys.stderr)
        return 2

    reg = parse_records(RES / "registry.md")
    rec = next((r for r in reg if r["cells"] and r["cells"][0] == rid), None)
    en_reg = parse_records(RES / "lab" / "en" / "registry.md")
    en_rec = next((r for r in en_reg if r["cells"] and r["cells"][0] == rid), None)
    qrec = next((r for r in parse_records(RES / "questions.md") if r["cells"] and r["cells"][0] == rid), None)

    if not rec and not en_rec:
        print(f"Запись {rid} не найдена в реестре.")
        return 1

    if rec:
        c = rec["cells"] + [""] * (7 - len(rec["cells"]))
        print(f"{c[0]} — {c[1]}")
        print(f"Кратко: {c[2]}")
        print(f"Статус: {c[3]}")
        print(f"Автор / источник: {c[4]}")
        print(f"Дата: {c[5]}")
        print(f"Где смотреть: {c[6]}")
        print(f"Источник: _research/registry.md:{rec['line']}")
    if en_rec:
        ec = en_rec["cells"] + [""] * (7 - len(en_rec["cells"]))
        print(f"EN: {ec[2]} · {ec[3]} · {ec[5]}")
    else:
        print("EN: записи в _research/lab/en/registry.md нет.")
    if qrec and len(qrec["cells"]) >= 6:
        print(f"Вопрос (questions.md, строка {qrec['line']}): {qrec['cells'][1]}")
        print(f"Статус в questions.md: {qrec['cells'][5]}")

    rx = re.compile(r"(?<![\w-])" + re.escape(rid) + r"(?![\w-])")
    refs = []
    for p, rel in iter_files(args):
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            m = rx.search(line)
            if not m:
                continue
            if rel == "_research/registry.md" and rec and lineno == rec["line"]:
                continue
            if rel == "_research/questions.md" and qrec and lineno == qrec["line"]:
                continue
            s = line.strip()
            if len(s) > 220:
                pos = m.start()
                start = max(0, pos - 110)
                end = min(len(s), pos + 110 + len(rid))
                ref_text = ("…" if start > 0 else "") + s[start:end].strip() + ("…" if end < len(s) else "")
            else:
                ref_text = s
            refs.append({"file": rel, "line": lineno, "text": ref_text})

    total_refs = len(refs)
    files_ref = len(set(r["file"] for r in refs))
    if args.json:
        payload = {
            "id": rid,
            "record": rec["cells"] if rec else None,
            "en_record": en_rec["cells"] if en_rec else None,
            "references_total": total_refs,
            "references": refs[:args.limit],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print()
    head = f"Упоминания {rid}: {total_refs} в {files_ref} файлах"
    if total_refs > args.limit:
        head += f" (показаны первые {args.limit})"
    print(head)
    shown = refs[:args.limit]
    grouped = {}
    order = []
    for r in shown:
        if r["file"] not in grouped:
            grouped[r["file"]] = []
            order.append(r["file"])
        grouped[r["file"]].append(r)
    for f in order:
        print()
        print(f)
        for r in grouped[f]:
            print(f"  {r['line']:>5}: {r['text']}")
    return 0


def cmd_status(args):
    status_q = norm((args.status or "").strip())
    if not status_q:
        print('Укажите подстроку статуса, например --status "открыт".', file=sys.stderr)
        return 2
    if args.lang == "en":
        srcs = [RES / "lab" / "en" / "registry.md", RES / "lab" / "en" / "questions.md"]
    else:
        srcs = [RES / "registry.md", RES / "questions.md"]
    recs = {}
    for src in srcs:
        for r in parse_records(src):
            c = r["cells"]
            rid = c[0]
            if len(c) == 7:
                status = c[3]
                summary = c[2]
            elif len(c) >= 6:
                status = c[5]
                summary = c[1]
            else:
                status = ""
                summary = " | ".join(c[1:])
            if rid not in recs or src.name == "registry.md":
                recs[rid] = {
                    "id": rid, "status": status, "summary": summary,
                    "src": src.name, "line": r["line"], "raw": r["raw"],
                }
    terms = [norm(w) for w in (args.query or "").split() if w.strip()]
    out = []
    for rec in recs.values():
        if status_q not in norm(rec["status"]):
            continue
        if terms and not all(t in norm(rec["raw"]) for t in terms):
            continue
        out.append(rec)
    out.sort(key=lambda r: ("PHQD".index(r["id"][0]), int(r["id"].split("-")[1])))

    if args.json:
        print(json.dumps({"status_contains": args.status, "query": args.query,
                          "total": len(out), "records": out}, ensure_ascii=False, indent=2))
        return 0 if out else 1

    head = f"Записей со статусом, содержащим «{args.status}»: {len(out)}"
    if args.query:
        head += f" · фильтр: «{args.query}»"
    print(head)
    for r in out[:args.limit]:
        s = r["summary"].strip().replace("\n", " ")
        if len(s) > 150:
            s = s[:150].rsplit(" ", 1)[0] + "…"
        print(f"{r['id']} · {r['status']} · {s}  [{r['src']}:{r['line']}]")
    if len(out) > args.limit:
        print(f"… показано {args.limit} из {len(out)}")
    return 0 if out else 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Поиск по канцелярии и контенту «Теории Плэфира» (по умолчанию — все слова в одной строке, без учёта ё/е и регистра)."
    )
    ap.add_argument("query", nargs="?", default=None, help="поисковый запрос (слова через пробел)")
    ap.add_argument("--id", dest="id", help="показать запись по ID и все ссылки на неё")
    ap.add_argument("--status", help="записи, статус которых содержит подстроку (с --lang en — английская лаборатория)")
    ap.add_argument("-n", "--limit", type=int, default=40, help="максимум строк/записей в выводе (по умолчанию 40)")
    ap.add_argument("--exact", action="store_true", help="искать точную фразу")
    ap.add_argument("--any", action="store_true", help="достаточно любого из слов (по умолчанию — все слова)")
    ap.add_argument("--lang", choices=["all", "ru", "en"], default="all", help="язык/каталог: ru, en или все (all)")
    ap.add_argument("--where", choices=["all", "research", "content", "corpus"], default="all",
                    help="где искать: all, research, content, corpus")
    ap.add_argument("--html", action="store_true", help="дополнительно искать в готовых HTML-страницах ru/ и en/")
    ap.add_argument("--include-index", action="store_true", help="искать также в _research/INDEX.md")
    ap.add_argument("--files", dest="files_only", action="store_true", help="показать только файлы с числом совпадений")
    ap.add_argument("--width", type=int, default=110, help="ширина фрагмента вокруг совпадения (по умолчанию 110)")
    ap.add_argument("--json", action="store_true", help="вывести результат в JSON")
    args = ap.parse_args(argv)
    if args.id:
        return cmd_id(args)
    if args.status:
        return cmd_status(args)
    if args.query:
        return do_text_search(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
