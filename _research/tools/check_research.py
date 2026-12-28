#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка целостности канцелярии и парности материалов RU/EN.

Запуск из любого каталога:
    python _research/tools/check_research.py
    python _research/tools/check_research.py --verbose
    python _research/tools/check_research.py --strict

Что проверяется:
- реестр P/H/Q/D: дубли ID, формат дат, заполненность обязательных колонок;
- согласованность questions.md и registry.md: наборы Q и их статусы;
- ID из decision-log.md должны быть в registry.md;
- неизвестные ID в текстах и «осиротевшие» записи без упоминаний;
- относительные ссылки в markdown-файлах;
- статьи из _research/articles/index.json: наличие 4 файлов на статью;
- отставание английской лаборатории от русской (предупреждения).

Коды возврата: 0 — ошибок нет; 1 — есть ошибки (или предупреждения при --strict).
Только стандартная библиотека Python 3.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "_research"
REG = RES / "registry.md"
QUEST = RES / "questions.md"
EN_REG = RES / "lab" / "en" / "registry.md"
EN_QUEST = RES / "lab" / "en" / "questions.md"
DLOG = RES / "decision-log.md"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def norm(s):
    return s.lower().replace("ё", "е")


def id_key(rid):
    return ("PHQD".index(rid[0]), int(rid[2:]))


def parse_records(path):
    rows = []
    if not path.exists():
        return rows
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if re.match(r"^\|\s*[PHQD]-\d{3}\s*\|", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append({"line": lineno, "raw": line, "cells": cells})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Проверка целостности канцелярии и парности RU/EN.")
    ap.add_argument("--strict", action="store_true", help="предупреждения считать ошибками (код возврата 1)")
    ap.add_argument("--verbose", action="store_true", help="показывать полные списки")
    ap.add_argument("--quiet", action="store_true", help="краткий вывод: только итог и ошибки")
    args = ap.parse_args(argv)

    errors, warnings, infos = [], [], []

    def err(m):
        errors.append(m)

    def warn(m):
        warnings.append(m)

    def info(m):
        infos.append(m)

    # --- Реестр ---
    if not REG.exists():
        err("нет файла _research/registry.md")
    reg_rows = parse_records(REG)
    if REG.exists() and not reg_rows:
        err("в registry.md не найдено ни одной записи P/H/Q/D")

    seen = {}
    for r in reg_rows:
        c = r["cells"]
        rid = c[0]
        loc = f"registry.md:{r['line']}"
        if len(c) != 7:
            err(f"{loc}: {rid}: ожидается 7 колонок, найдено {len(c)}")
        if rid in seen:
            err(f"{loc}: дубль ID {rid} (первая строка — {seen[rid]['line']})")
        seen[rid] = r
        if len(c) != 7:
            continue
        typ, summary, status, author, date_s, where = c[1:7]
        if not typ:
            err(f"{loc}: {rid}: пустой тип")
        if not summary:
            err(f"{loc}: {rid}: пустая суть")
        if not status:
            err(f"{loc}: {rid}: пустой статус")
        if not re.match(r"^\d{2}\.\d{2}\.\d{4}", date_s):
            err(f"{loc}: {rid}: дата «{date_s[:60]}» не в формате ДД.ММ.ГГГГ — похоже на сдвиг колонок")

    # --- Вопросы ---
    q_rows = parse_records(QUEST)
    if not QUEST.exists():
        err("нет файла _research/questions.md")
    q_seen = {}
    for r in q_rows:
        c = r["cells"]
        if len(c) < 6:
            err(f"questions.md:{r['line']}: {c[0]}: ожидается 6 колонок, найдено {len(c)}")
        if c[0] in q_seen:
            err(f"questions.md:{r['line']}: дубль ID {c[0]}")
        q_seen[c[0]] = r

    reg_q_ids = {rid for rid in seen if rid.startswith("Q-")}
    q_ids = set(q_seen)
    for rid in sorted(reg_q_ids - q_ids, key=id_key):
        err(f"{rid}: есть в registry.md, но отсутствует в questions.md")
    for rid in sorted(q_ids - reg_q_ids, key=id_key):
        err(f"{rid}: есть в questions.md, но отсутствует в registry.md")
    for rid in sorted(reg_q_ids & q_ids, key=id_key):
        rr, qr = seen[rid], q_seen[rid]
        if len(rr["cells"]) == 7 and len(qr["cells"]) >= 6:
            s_reg, s_q = rr["cells"][3], qr["cells"][5]
            if norm(s_reg) != norm(s_q):
                err(f"{rid}: статус расходится: registry.md «{s_reg}» ≠ questions.md «{s_q}»")

    # --- Журнал решений ---
    dl_ids = set()
    if DLOG.exists():
        dl_ids = set(re.findall(r"\bD-\d{3}\b", DLOG.read_text(encoding="utf-8")))
        for rid in sorted(dl_ids - set(seen), key=id_key):
            err(f"decision-log.md: упоминается {rid}, которого нет в registry.md")
    else:
        err("нет файла _research/decision-log.md")
    reg_d_ids = {rid for rid in seen if rid.startswith("D-")}
    dl_missing = sorted(reg_d_ids - dl_ids, key=id_key)
    if dl_missing:
        info("D-записи реестра, не упомянутые в decision-log.md: " + ", ".join(dl_missing))

    # --- Файлы для поиска ID и ссылок ---
    md_files = []
    for base in [RES, ROOT / "content", ROOT / "_corpus"]:
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.md")):
            rel = p.relative_to(ROOT)
            if "tools" in rel.parts or p == RES / "INDEX.md":
                continue
            md_files.append(p)
    for name in ["AGENTS.md", "WORKFLOW.md", "glossary.md", "README.md", "PROJECT-STATE.md"]:
        p = ROOT / name
        if p.exists():
            md_files.append(p)

    # --- ID: неизвестные и осиротевшие ---
    id_rx = re.compile(r"(?<![\w-])([PHQD]-\d{3})(?![\w-])")
    known = set(seen)
    unknown = {}
    mentions = Counter()
    for p in md_files:
        text = p.read_text(encoding="utf-8", errors="ignore")
        rel = p.relative_to(ROOT).as_posix()
        for m in id_rx.finditer(text):
            rid = m.group(1)
            if rid not in known:
                unknown.setdefault(rid, set()).add(rel)
            if p != REG:
                mentions[rid] += 1
    for rid in sorted(unknown, key=lambda x: (x[0], x)):
        files = sorted(unknown[rid])
        err(f"неизвестный ID {rid} (нет в registry.md): {', '.join(files[:3])}")
    orphans = sorted((rid for rid in known if mentions.get(rid, 0) == 0), key=id_key)
    if orphans:
        shown = orphans if args.verbose else orphans[:10]
        tail = "" if args.verbose or len(orphans) <= 10 else f"… и ещё {len(orphans) - 10}"
        warn(f"записи без упоминаний вне registry.md ({len(orphans)}): {', '.join(shown)}{tail}")

    # --- Ссылки в markdown ---
    link_rx = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+[^)]*)?\)")
    links_checked = 0
    bad_links = []
    for p in md_files:
        text = p.read_text(encoding="utf-8", errors="ignore")
        relf = p.relative_to(ROOT).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            for m in link_rx.finditer(line):
                target = m.group(1).strip().strip("<>")
                if not target or target.startswith("#"):
                    continue
                low = target.lower()
                if low.startswith(("http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
                    continue
                path_part = unquote(target.split("#", 1)[0].split("?", 1)[0])
                if not path_part:
                    continue
                if "." not in path_part and "/" not in path_part:
                    continue  # шаблонные заглушки вроде [URL](URL)
                links_checked += 1
                if path_part.startswith("/"):
                    if (ROOT / path_part.lstrip("/")).exists():
                        continue
                else:
                    if (p.parent / path_part).exists():
                        continue
                    # Черновики в _research/articles могут ссылаться на имена из content/ru|en
                    cands = [
                        ROOT / "content" / "ru" / path_part,
                        ROOT / "content" / "en" / path_part,
                        ROOT / "content" / "ru" / Path(path_part).name,
                        ROOT / "content" / "en" / Path(path_part).name,
                        RES / path_part,
                    ]
                    if any(c.exists() for c in cands):
                        continue
                bad_links.append(f"{relf}:{lineno}: {target}")
    for b in (bad_links if args.verbose else bad_links[:12]):
        warn("битая ссылка: " + b)
    if len(bad_links) > 12 and not args.verbose:
        warn(f"… ещё {len(bad_links) - 12} битых ссылок (см. --verbose)")

    # --- Статьи ---
    articles = []
    idxp = RES / "articles" / "index.json"
    if not idxp.exists():
        err("нет файла _research/articles/index.json")
    else:
        try:
            articles = json.loads(idxp.read_text(encoding="utf-8"))
        except Exception as e:
            err(f"articles/index.json: ошибка JSON: {e}")
    orders = []
    for a in articles:
        aid = a.get("id", "?")
        orders.append(a.get("order"))
        for key in ("title_ru", "title_en", "url_ru", "url_en", "date", "version"):
            if not a.get(key):
                err(f"articles/index.json: запись {aid}: пустое поле {key}")
        checks = [
            ROOT / "content" / "ru" / (Path(a.get("url_ru", "")).stem + ".md"),
            ROOT / "content" / "en" / (Path(a.get("url_en", "")).stem + ".md"),
            ROOT / "ru" / a.get("url_ru", ""),
            ROOT / "en" / a.get("url_en", ""),
        ]
        for f in checks:
            if not f.exists():
                err(f"статья {aid} (order {a.get('order')}): нет файла {f.relative_to(ROOT).as_posix()}")
    if len(orders) != len(set(orders)):
        warn("articles/index.json: дублируются номера order")
    if sorted(o for o in orders if isinstance(o, int)) != list(range(1, len(articles) + 1)):
        warn("articles/index.json: номера order не образуют 1..N")
    indexed_ru = {Path(a.get("url_ru", "")).stem for a in articles}
    for p in sorted((ROOT / "content" / "ru").glob("*.md")):
        if p.name.lower() != "readme.md" and p.stem not in indexed_ru:
            info(f"content/ru/{p.name}: не входит в articles/index.json (заметка или материал вне реестра статей)")

    # --- Парность EN / RU ---
    en_reg_rows = parse_records(EN_REG)
    en_reg_ids = {r["cells"][0] for r in en_reg_rows if r["cells"]}
    missing_reg = sorted(set(seen) - en_reg_ids, key=id_key)
    if missing_reg:
        shown = missing_reg if args.verbose else missing_reg[:5]
        tail = "" if args.verbose or len(missing_reg) <= 5 else f"… и ещё {len(missing_reg) - 5}"
        warn(f"EN-лаборатория: в en/lab/registry.md отсутствует {len(missing_reg)} из {len(seen)} записей RU "
             f"({', '.join(shown)}{tail})")
    extra_reg = sorted(en_reg_ids - set(seen), key=id_key)
    if extra_reg:
        warn("EN-лаборатория: в en/lab/registry.md есть ID, которых нет в RU: " + ", ".join(extra_reg))
    en_q_rows = parse_records(EN_QUEST)
    en_q_ids = {r["cells"][0] for r in en_q_rows if r["cells"]}
    missing_q = sorted(q_ids - en_q_ids, key=id_key)
    if missing_q:
        shown = missing_q if args.verbose else missing_q[:5]
        tail = "" if args.verbose or len(missing_q) <= 5 else f"… и ещё {len(missing_q) - 5}"
        warn(f"EN-лаборатория: в en/lab/questions.md отсутствует {len(missing_q)} из {len(q_ids)} вопросов RU "
             f"({', '.join(shown)}{tail})")

    # --- Вывод ---
    pref_counts = {p: sum(1 for rid in seen if rid.startswith(p + "-")) for p in "PHQD"}
    if args.quiet:
        if errors:
            print(f"Канцелярия: ОШИБКИ ({len(errors)}):")
            for m in errors:
                print("  - " + m)
            print(f"Канцелярия: ошибок — {len(errors)}, предупреждений — {len(warnings)}.")
            return 1
        print(f"Канцелярия: OK (записей {len(seen)}, предупреждений — {len(warnings)}).")
        return 1 if (args.strict and warnings) else 0

    print("Проверка канцелярии: " + str(ROOT))
    print(f"Реестр (RU): {len(seen)} записей (" + ", ".join(f"{p}: {pref_counts[p]}" for p in "PHQD") + "); "
          f"вопросы (RU): {len(q_ids)}; EN-реестр: {len(en_reg_ids)}; EN-вопросы: {len(en_q_ids)}; "
          f"статей: {len(articles)}; ссылок проверено: {links_checked}")
    blocks = []
    if errors:
        blocks.append(("ОШИБКИ", errors))
    if warnings:
        blocks.append(("ПРЕДУПРЕЖДЕНИЯ", warnings))
    if args.verbose and infos:
        blocks.append(("ИНФОРМАЦИЯ", infos))
    for title, arr in blocks:
        print()
        print(f"{title} ({len(arr)}):")
        for m in arr:
            print("  - " + m)
    print()
    if errors:
        print(f"ИТОГ: ошибок — {len(errors)}, предупреждений — {len(warnings)}.")
    elif warnings:
        print(f"ИТОГ: ошибок нет, предупреждений — {len(warnings)}.")
    else:
        print("ИТОГ: ошибок и предупреждений нет.")
    if errors or (args.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
