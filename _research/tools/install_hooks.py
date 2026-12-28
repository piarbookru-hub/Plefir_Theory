#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Устанавливает pre-commit-хук из _research/tools/pre-commit в .git/hooks/pre-commit.

Запуск из любого каталога:
    python _research/tools/install_hooks.py
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(__file__).resolve().parent / "pre-commit"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def main():
    if not SRC.exists():
        print(f"Нет шаблона хука: {SRC}")
        return 1
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--git-path", "hooks"],
            cwd=str(ROOT), capture_output=True, text=True, check=True,
        )
        hooks = Path(out.stdout.strip())
        if not hooks.is_absolute():
            hooks = ROOT / hooks
    except Exception:
        hooks = ROOT / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    dst = hooks / "pre-commit"
    dst.write_bytes(SRC.read_bytes().replace(b"\r\n", b"\n"))
    try:
        os.chmod(dst, 0o755)
    except OSError:
        pass
    print(f"Установлен pre-commit хук: {dst}")
    print("Проверить вручную: git hook run pre-commit (или выполнить git commit).")
    print("Обойти в крайнем случае: git commit --no-verify")
    return 0


if __name__ == "__main__":
    sys.exit(main())
