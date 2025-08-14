#!/usr/bin/env python3
"""
newlog.py — утилита для Dev Diary:
1) создаёт файл daily/YYYY-MM-DD.md по сегодняшней дате;
2) заполняет его шаблоном;
3) открывает в редакторе (VS Code, если доступен);
4) коммитит и пушит изменения в GitHub.
"""

from datetime import date
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys


# ---------- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ----------

def run(cmd, cwd=None, check=True):
    """Запустить внешнюю команду и красиво показать её в консоли."""
    print("+", " ".join(cmd))
    return subprocess.run(cmd, cwd=cwd, check=check)


def which(cmd):
    """Проверка, доступна ли команда в PATH (аналог `which`)."""
    return shutil.which(cmd) is not None


def is_git_repo(repo_dir: Path) -> bool:
    """Проверить, что мы в git-репозитории (есть .git)."""
    return (repo_dir / ".git").exists()


def current_branch(repo_dir: Path) -> str:
    """Определить текущую ветку git (например, main)."""
    try:
        out = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_dir)
        return out.decode().strip()
    except Exception:
        return "HEAD"  # запасной вариант


def has_remote_origin(repo_dir: Path) -> bool:
    """Проверить, настроен ли удалённый репозиторий 'origin'."""
    try:
        out = subprocess.check_output(["git", "remote"], cwd=repo_dir).decode().split()
        return "origin" in out
    except Exception:
        return False


def open_in_editor(file_path: Path):
    """
    Открыть файл в редакторе.
    1) Если есть VS Code (`code` в PATH) — используем его.
    2) Иначе если переменная окружения EDITOR задана — используем её.
    3) Иначе пробуем системный механизм (Notepad/xdg-open/open).
    """
    # 1) VS Code
    if which("code"):
        # -r (reuse-window), -g (перейти к строке), без -w (не ждём закрытия окна)
        run(["code", "-r", "-g", f"{file_path}:1"], check=False)
        return

    # 2) Пользовательский EDITOR
    editor = os.environ.get("EDITOR")
    if editor:
        run([editor, str(file_path)], check=False)
        return

    # 3) Системные средства
    if os.name == "nt":  # Windows
        os.startfile(str(file_path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":  # macOS
        run(["open", str(file_path)], check=False)
    else:  # Linux/*nix
        if which("xdg-open"):
            run(["xdg-open", str(file_path)], check=False)
        else:
            print(f"Открой файл вручную: {file_path}")


# ---------- ОСНОВНАЯ ЛОГИКА ----------

def main():
    parser = argparse.ArgumentParser(
        description="Создать daily/YYYY-MM-DD.md, открыть в редакторе, закоммитить и запушить")
    parser.add_argument("--repo-dir", default=".", help="Путь к корню репозитория (по умолчанию текущая папка)")
    parser.add_argument("--date", default=date.today().isoformat(),
                        help="Дата для имени файла в формате YYYY-MM-DD (по умолчанию сегодня)")
    parser.add_argument("--no-open", action="store_true",
                        help="Не открывать файл в редакторе (только создать/закоммитить)")
    parser.add_argument("--skip-git", action="store_true",
                        help="Пропустить git add/commit/push")
    parser.add_argument("--message", default=None,
                        help='Сообщение коммита (по умолчанию "daily: add YYYY-MM-DD")')
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir).resolve()
    day = args.date  # строка вида "2025-08-14"

    if not repo_dir.exists():
        print(f"Ошибка: директория {repo_dir} не существует.")
        sys.exit(1)

    # 0) Проверка git
    if not args.skip_git and not is_git_repo(repo_dir):
        print(f"⚠️  Похоже, {repo_dir} не является git-репозиторием (нет .git).")
        print("   Инициализируй репозиторий:  git init && git branch -M main && git remote add origin <URL>")
        print("   Или запусти с --skip-git, если git не нужен.")
        sys.exit(1)

    daily_dir = repo_dir / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)

    file_path = daily_dir / f"{day}.md"

    # 1) Создать файл, если его нет
    if not file_path.exists():
        template = f"""# {day}

## План на день
- [ ] 

## Что сделал
- 

## Что выучил
- 

## На завтра
- 
"""
        file_path.write_text(template, encoding="utf-8")
        print(f"✅ Создан файл: {file_path}")
    else:
        print(f"ℹ️  Файл уже существует: {file_path}")

    # 2) Открыть в редакторе (если не отключено)
    if not args.no_open:
        open_in_editor(file_path)
        # Подождём подтверждения пользователя, чтобы он успел что-то вписать
        try:
            input("Нажми Enter, когда закончишь редактировать файл...")
        except KeyboardInterrupt:
            print("\nПрервано пользователем.")
            sys.exit(1)

    # 3) Git add/commit/push (если не отключено)
    if not args.skip_git:
        # Проверим наличие origin (чтобы push не завалился загадочно)
        if not has_remote_origin(repo_dir):
            print("⚠️  У репозитория не настроен удалённый origin.")
            print("   Пример: git remote add origin git@github.com:USERNAME/dev-diary.git")
            print("   Либо запусти скрипт с флагом --skip-git.")
            sys.exit(1)

        # Добавляем только конкретный файл, чтобы случайно не запушить лишнее
        run(["git", "add", str(file_path)], cwd=repo_dir)

        commit_msg = args.message or f"daily: add {day}"
        try:
            run(["git", "commit", "-m", commit_msg], cwd=repo_dir)
        except subprocess.CalledProcessError:
            # Обычно так бывает, если изменений нет (например, файл уже был и ты ничего не правил)
            print("ℹ️  Нет изменений для коммита (возможно, файл уже был без правок). Продолжаю.")

        # Пушим в текущую ветку
        branch = current_branch(repo_dir)
        try:
            run(["git", "push", "origin", branch], cwd=repo_dir)
        except subprocess.CalledProcessError:
            # Запасной вариант — push текущей HEAD
            print("⚠️  Не удалось запушить в ветку, попробую 'git push origin HEAD'")
            run(["git", "push", "origin", "HEAD"], cwd=repo_dir)

    print("🎉 Готово. Удачного дня и продуктивных записей!")


if __name__ == "__main__":
    main()
