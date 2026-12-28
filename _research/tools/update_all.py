#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Единая пересборка и проверка проекта: лаборатория → индекс → канцелярия → сайт.

Запуск из любого каталога:
    python _research/tools/update_all.py
    python _research/tools/update_all.py --strict    # предупреждения check_research — ошибка
    python _research/tools/update_all.py --library   # также пересобрать библиотеку

Шаги по порядку:
1. build_lab.py       — русские страницы лаборатории
2. build_lab_en.py    — английские страницы лаборатории
3. build_index.py     — _research/INDEX.md
4. check_research.py  — целостность канцелярии и парность RU/EN
5. check_site.py      — техническая проверка сайта

Остановка на первом шаге с ненулевым кодом.
Код возврата: 0 — всё успешно, 1 — ошибка.
Только стандартная библиотека Python 3.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "_research" / "tools"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def run_step(index, total, title, script, extra_args=None):
    path = TOOLS / script
    if not path.exists():
        print(f"[{index}/{total}] {title}: НЕТ ФАЙЛА {path}")
        return False
    cmd = [sys.executable, str(path)] + (extra_args or [])
    print(f"\n[{index}/{total}] {title}: {script}")
    print("-" * 64)
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(ROOT))
    dt = time.time() - t0
    if proc.returncode != 0:
        print(f"\nОСТАНОВ: шаг «{title}» завершился с кодом {proc.returncode} ({dt:.1f} с).")
        print("Исправьте причину и запустите update_all.py снова.")
        return False
    print(f"OK: {title} ({dt:.1f} с)")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="Пересборка и проверка проекта одной командой.")
    ap.add_argument("--strict", action="store_true", help="предупреждения check_research.py считать ошибкой")
    ap.add_argument("--library", action="store_true", help="также пересобрать библиотеку (build_library.py)")
    args = ap.parse_args(argv)

    steps = []
    if args.library:
        steps.append(("Библиотека", "build_library.py", []))
    steps.extend([
        ("Лаборатория RU", "build_lab.py", []),
        ("Лаборатория EN", "build_lab_en.py", []),
        ("Мастер-индекс", "build_index.py", []),
        ("Проверка канцелярии", "check_research.py", ["--strict"] if args.strict else []),
        ("Проверка сайта", "check_site.py", []),
    ])

    total = len(steps)
    for i, (title, script, extra) in enumerate(steps, 1):
        if not run_step(i, total, title, script, extra):
            return 1
    print("\nВСЁ ГОТОВО: пересборка и проверки прошли успешно.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
