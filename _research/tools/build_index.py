#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает мастер-индекс канцелярии _research/INDEX.md.

Запуск из любого каталога:
    python _research/tools/build_index.py

Индекс генерируется из исходных файлов; вручную его править не нужно.
Только стандартная библиотека Python 3.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "_research"
OUT = RES / "INDEX.md"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def read(path):
    return path.read_text(encoding="utf-8")


def md_cell(text, limit=None):
    s = str(text).replace("|", "\\|").replace("\n", " ").strip()
    if limit is not None and len(s) > limit:
        cut = s[:limit].rsplit(" ", 1)[0]
        s = cut + "…"
    return s


def doc_title(path):
    try:
        for line in read(path).splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return path.stem


def doc_meta(path):
    """Поля из шапки вида «> **Тип:** … · **Статус:** … · **Дата:** …»."""
    meta = {}
    try:
        lines = read(path).splitlines()[:10]
    except OSError:
        return meta
    for line in lines:
        for key, val in re.findall(r"\*\*([^*]+?):\*\*\s*([^·\n]+)", line):
            meta.setdefault(key.strip().lower(), val.strip())
    return meta


def parse_records(path):
    """Строки-записи P/H/Q/D из markdown-таблицы."""
    rows = []
    if not path.exists():
        return rows
    for lineno, line in enumerate(read(path).splitlines(), 1):
        if re.match(r"^\|\s*[PHQD]-\d{3}\s*\|", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append({"line": lineno, "cells": cells})
    return rows


def count_rows(path):
    return len(parse_records(path))


def rel(path, start=RES):
    return path.relative_to(start).as_posix()


def main():
    lines = []
    add = lines.append

    registr = RES / "registry.md"
    questions = RES / "questions.md"
    reg_rows = parse_records(registr)
    q_rows = parse_records(questions)
    en_reg_rows = parse_records(RES / "lab" / "en" / "registry.md")
    en_q_rows = parse_records(RES / "lab" / "en" / "questions.md")

    by_prefix = {}
    for p in "PHQD":
        by_prefix[p] = sorted(
            [r for r in reg_rows if r["cells"][0].startswith(p + "-")],
            key=lambda r: int(r["cells"][0].split("-")[1]),
        )

    # --- Статьи ---
    articles = []
    art_index = RES / "articles" / "index.json"
    if art_index.exists():
        articles = json.loads(read(art_index))

    # --- Библиотека ---
    lib_index = RES / "library" / "index.json"
    lib_count = 0
    if lib_index.exists():
        try:
            lib_count = len(json.loads(read(lib_index)))
        except ValueError:
            lib_count = 0
    lib_ru = RES / "library" / "ru"
    lib_en = RES / "library" / "en"
    lib_ru_cards = len(list(lib_ru.glob("lj-*.md"))) if lib_ru.exists() else 0
    lib_en_cards = len(list(lib_en.glob("lj-*.md"))) if lib_en.exists() else 0

    # --- Сессии, темы, заметки, корпус ---
    sessions = sorted((RES / "sessions").glob("*.md"), reverse=True)
    topics = sorted((RES / "topics").glob("*.md"))
    notes = sorted((RES / "notes").glob("*.md")) if (RES / "notes").exists() else []
    corpus_dir = ROOT / "_corpus"
    corpus = sorted(corpus_dir.glob("*")) if corpus_dir.exists() else []
    corpus = [p for p in corpus if p.is_file()]

    add("# Индекс канцелярии")
    add("")
    add("> Сгенерирован скриптом `_research/tools/build_index.py`. Вручную не редактировать: "
        "правьте исходные файлы и пересоберите индекс.")
    add(f"> Обновлён: {date.today().strftime('%d.%m.%Y')}. "
        'Поиск: `python _research/tools/search.py "запрос"`. '
        "Проверка: `python _research/tools/check_research.py`.")
    add("")

    # Состояние
    add("## Состояние")
    add("")
    add(f"- Реестр записей (RU): **{len(reg_rows)}** — " +
        ", ".join(f"{p}: {len(by_prefix[p])}" for p in "PHQD") +
        f"; английская лаборатория: **{len(en_reg_rows)}** записей.")
    add(f"- Вопросы: **{len(q_rows)}** (RU), **{len(en_q_rows)}** (EN).")
    add(f"- Сессии: **{len(sessions)}**; темы: **{len(topics)}**; статьи в индексе: **{len(articles)}**; "
        f"заметки: **{len(notes)}**; библиотека LiveJournal: **{lib_count}** записей "
        f"(RU-карточек: {lib_ru_cards}, EN-карточек: {lib_en_cards}).")
    add("")

    # Точки входа
    add("## Точки входа")
    add("")
    entry = [
        ("current-model.md", "снимок рабочей версии"),
        ("questions.md", "открытые вопросы"),
        ("registry.md", "реестр записей P/H/Q/D"),
        ("decision-log.md", "журнал решений"),
        ("README.md", "состав канцелярии"),
        ("../WORKFLOW.md", "регламент ведения исследования"),
        ("../AGENTS.md", "правила проекта"),
        ("../glossary.md", "терминология"),
    ]
    for href, title in entry:
        add(f"- [{href}]({href}) — {title}")
    if sessions:
        add(f"- [sessions/{sessions[0].name}](sessions/{sessions[0].name}) — последний протокол сессии")
    add("")

    # Статьи
    add("## Научные статьи")
    add("")
    add("Источник: [_research/articles/index.json](articles/index.json). "
        "Исходники — в `content/ru` и `content/en`, страницы — в `ru/` и `en/`.")
    add("")
    for a in sorted(articles, key=lambda x: x.get("order", 0)):
        title = md_cell(a.get("title_ru", a.get("id", "")))
        d = a.get("date", "")
        if len(d) == 10 and d[4] == "-":
            d = f"{d[8:10]}.{d[5:7]}.{d[0:4]}"
        add(f"{a.get('order', '')}. **{title}** — {d} · {a.get('version', '')} · {a.get('status_ru', '')}  ")
        links = []
        if a.get("url_ru"):
            links.append(f"[RU-страница](../ru/{a['url_ru']})")
            src = RES.parent / "content" / "ru" / (Path(a["url_ru"]).stem + ".md")
            if src.exists():
                links.append(f"[RU-исходник](../content/ru/{src.name})")
        if a.get("url_en"):
            links.append(f"[EN-страница](../en/{a['url_en']})")
            src = RES.parent / "content" / "en" / (Path(a["url_en"]).stem + ".md")
            if src.exists():
                links.append(f"[EN-исходник](../content/en/{src.name})")
        if links:
            add("   " + " · ".join(links))
        if a.get("title_en"):
            add(f"   *{md_cell(a['title_en'])}*")
    add("")

    if notes:
        add("### Заметки")
        add("")
        for p in notes:
            add(f"- [{p.stem}](notes/{p.name}) — {md_cell(doc_title(p))}")
        add("")

    # Реестр
    add("## Реестр записей")
    add("")
    add("Источник: [registry.md](registry.md). Полные формулировки и ссылки — в реестре; "
        "на сайте: [RU](../ru/laboratoriya/reestr.html) · [EN](../en/lab/registry.html).")
    add("")
    sections = [
        ("P", "Понятия и принципы (P)"),
        ("H", "Гипотезы (H)"),
        ("Q", "Вопросы (Q)"),
        ("D", "Решения (D)"),
    ]
    for pref, name in sections:
        rows = by_prefix[pref]
        add(f"### {name} — {len(rows)}")
        add("")
        add("| ID | Кратко | Статус | Дата |")
        add("|---|---|---|---|")
        for r in rows:
            c = r["cells"]
            c += [""] * (7 - len(c))
            add(f"| {md_cell(c[0])} | {md_cell(c[2], 150)} | {md_cell(c[3], 60)} | {md_cell(c[5], 40)} |")
        add("")

    # Темы
    add("## Темы")
    add("")
    add("| Карточка | Тема | Статус | Дата |")
    add("|---|---|---|---|")
    for p in topics:
        m = doc_meta(p)
        add(f"| [{p.name}](topics/{p.name}) | {md_cell(doc_title(p))} | {md_cell(m.get('статус', ''))} | {md_cell(m.get('дата', ''))} |")
    add("")

    # Сессии
    add("## Протоколы сессий")
    add("")
    add("| Протокол | Заголовок | Дата |")
    add("|---|---|---|")
    for p in sessions:
        m = doc_meta(p)
        d = m.get("дата", "")
        if not d:
            mm = re.match(r"(\d{4})-(\d{2})-(\d{2})", p.name)
            d = f"{mm.group(3)}.{mm.group(2)}.{mm.group(1)}" if mm else ""
        add(f"| [{p.name}](sessions/{p.name}) | {md_cell(doc_title(p))} | {md_cell(d)} |")
    add("")

    # Библиотека
    add("## Библиотека LiveJournal")
    add("")
    add(f"- Записей в индексе: **{lib_count}** (RU-карточек: {lib_ru_cards}, EN-карточек: {lib_en_cards}).")
    for href, title in [
        ("library/ru/index.md", "Указатель RU"),
        ("library/en/index.md", "Указатель EN"),
        ("library/index.json", "index.json"),
    ]:
        if (RES / href).exists():
            add(f"- [{title}]({href})")
    add("- Карточки записей лежат в `library/ru/` и `library/en/` (`lj-<ID>.md`).")
    add("")

    # Записная книжка
    nb = [RES / "notebook.md"] + sorted(RES.glob("notebook[0-9]*.md"))
    if any(p.exists() for p in nb):
        add("## Записная книжка")
        add("")
        for p in nb:
            if p.exists():
                add(f"- [{p.name}]({p.name}) — {md_cell(doc_title(p))}")
        add("")

    # Корпус
    add("## Корпус первоисточников")
    add("")
    for p in corpus:
        add(f"- [{p.name}](../_corpus/{p.name}) — {p.stat().st_size // 1024} КБ")
    add("")

    # Инструменты
    add("## Инструменты")
    add("")
    add('```powershell')
    add('python _research/tools/search.py "запрос"        # поиск по канцелярии и контенту')
    add('python _research/tools/search.py --id H-038       # запись и все ссылки на неё')
    add('python _research/tools/search.py --status "открыт"')
    add("python _research/tools/check_research.py          # целостность и парность")
    add("python _research/tools/build_index.py             # пересобрать этот индекс")
    add("python _research/tools/check_site.py              # проверка сайта")
    add("python _research/tools/build_lab.py               # лаборатория RU")
    add("python _research/tools/build_lab_en.py            # лаборатория EN")
    add("```")
    add("")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"INDEX записан: {OUT} ({len(lines)} строк, {OUT.stat().st_size // 1024} КБ)")
    print(f"Записей: {len(reg_rows)} ({', '.join(f'{p}:{len(by_prefix[p])}' for p in 'PHQD')}); "
          f"сессий: {len(sessions)}; тем: {len(topics)}; статей: {len(articles)}.")


if __name__ == "__main__":
    main()
