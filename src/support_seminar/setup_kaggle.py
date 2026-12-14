"""Configure the Kaggle API token for local notebooks."""
from getpass import GetPassWarning, getpass
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import warnings


def main() -> int:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            token = getpass("Токен Kaggle: ").strip()
    except GetPassWarning:
        print("Запусти seminar-setup в терминале для скрытого ввода.", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("Ввод токена прерван.", file=sys.stderr)
        return 1

    if not token:
        print("Вставь токен Kaggle и нажми Enter.", file=sys.stderr)
        return 1

    token_path = Path.home() / ".kaggle" / "access_token"
    try:
        token_path.parent.mkdir(mode=0o700, exist_ok=True)
        temporary_file = NamedTemporaryFile(mode="w", encoding="utf-8", dir=token_path.parent, delete=False)
        temporary_path = Path(temporary_file.name)
        try:
            with temporary_file:
                temporary_file.write(token + "\n")
            temporary_path.replace(token_path)
        finally:
            temporary_path.unlink(missing_ok=True)
    except OSError:
        print(f"Не удалось сохранить токен в {token_path}. Проверь права доступа.", file=sys.stderr)
        return 1

    print("Токен сохранён. Открой ноутбук в VS Code или JupyterLab.")
    return 0
