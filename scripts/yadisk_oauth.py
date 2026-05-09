"""Одноразовое получение OAuth-токена Яндекс.Диска.

Использует Implicit Grant: токен возвращается во fragment URL'а сразу после
авторизации, без обмена code → token. Подходит для personal-use admin-токена,
который потом кладётся в .env.

Перед запуском нужно зарегистрировать приложение:
    https://oauth.yandex.ru/client/new

    - Платформа: «Веб-сервисы»
    - Redirect URI: https://oauth.yandex.ru/verification_code
    - Доступы: «Яндекс.Диск REST API» — все галочки (cloud_api:disk.*)

Полученный Client ID передать через переменную окружения или аргумент:

    YADISK_CLIENT_ID=xxxxxxxx python scripts/yadisk_oauth.py
    python scripts/yadisk_oauth.py <client_id>
"""

from __future__ import annotations

import os
import pathlib
import sys
import webbrowser

ENV_PATH = pathlib.Path(__file__).resolve().parent.parent / ".env"
VERIFICATION_URL = "https://oauth.yandex.ru/verification_code"


def main() -> int:
    client_id = os.environ.get("YADISK_CLIENT_ID")
    if not client_id and len(sys.argv) > 1:
        client_id = sys.argv[1]
    if not client_id:
        print(__doc__)
        return 2

    auth_url = (
        "https://oauth.yandex.ru/authorize"
        f"?response_type=token&client_id={client_id}&force_confirm=yes"
    )

    print("Открываю браузер для авторизации в Яндекс...")
    print(f"Если не открылось — перейди по ссылке вручную:\n  {auth_url}\n")
    webbrowser.open(auth_url)

    print(
        "После подтверждения Яндекс покажет страницу с кодом подтверждения\n"
        f"({VERIFICATION_URL}). На ней будет токен — скопируй его сюда."
    )
    token = input("\nAccess token: ").strip()
    if not token:
        print("Пустой токен — отмена.", file=sys.stderr)
        return 1

    write_token(token)
    print(f"\n✓ Токен записан в {ENV_PATH}")
    print(
        "  Проверь подключение: "
        "python -c 'import yadisk; print(yadisk.YaDisk(token=...).check_token())'"
    )
    return 0


def write_token(token: str) -> None:
    """Атомарно обновляет YADISK_TOKEN в .env, не трогая остальные строки."""
    line = f"YADISK_TOKEN={token}\n"
    if not ENV_PATH.exists():
        ENV_PATH.write_text(line, encoding="utf-8")
        return

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
    replaced = False
    for i, ln in enumerate(lines):
        if ln.startswith("YADISK_TOKEN="):
            lines[i] = line
            replaced = True
            break
    if not replaced:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(line)
    ENV_PATH.write_text("".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
