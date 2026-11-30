"""Остатки TECE (Ростов-на-Дону, Москва) из папки на Яндекс Диске и/или из писем в отдельном почтовом ящике.

Запуск: python scripts/stock_inbox.py
Настройки — переменные окружения (на GitHub это секреты репозитория, см. README); источник без настроек пропускается:
  YADISK_URL     публичная ссылка на папку (или файл) на Яндекс Диске
  IMAP_HOST      сервер почты, например imap.yandex.ru или imap.gmail.com
  IMAP_USER      адрес ящика
  IMAP_PASSWORD  пароль приложения для этого ящика (не обычный пароль)

Из папки берутся все файлы Excel, из почты — вложения писем за последние 7 дней (письма только читаются:
ничего не удаляется и не помечается прочитанным). Склад скрипт понимает по колонке остатков:
  «Доступно»          — выгрузка Ростова-на-Дону,
  «Текущие остатки»   — прайс ОБЕРОН с остатками Москвы.
Для каждого склада берётся самое свежее письмо. Вложения, где таких колонок нет, пропускаются.
"""
import datetime
import email
import imaplib
import json
import os
import sys
import tempfile
import urllib.parse
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import import_stock  # noqa: E402
from scrape_tilda import get  # noqa: E402

STORE = {"Доступно": "Ростов-на-Дону", "Текущие остатки": "Москва"}
DAYS = 7


def yadisk(url):
    """Файлы Excel из папки по публичной ссылке Яндекс Диска (без токена: API для публичных ресурсов)."""
    api = "https://cloud-api.yandex.net/v1/disk/public/resources?limit=200&public_key=" + urllib.parse.quote(url, safe="")
    res = json.loads(get(api))
    for f in res.get("_embedded", {}).get("items", []) if res.get("type") == "dir" else [res]:
        if f.get("type") == "file" and f["name"].lower().endswith((".xlsx", ".xlsm")):
            yield datetime.datetime.fromisoformat(f["modified"]), f["name"], get(f["file"], binary=True)


def attachments():
    box = imaplib.IMAP4_SSL(os.environ.get("IMAP_HOST") or "imap.yandex.ru")
    box.login(os.environ["IMAP_USER"], os.environ["IMAP_PASSWORD"])
    box.select("INBOX", readonly=True)
    since = (datetime.date.today() - datetime.timedelta(DAYS)).strftime("%d-%b-%Y")
    _, ids = box.search(None, "SINCE", since)
    for i in ids[0].split():
        _, data = box.fetch(i, "(BODY.PEEK[])")
        msg = email.message_from_bytes(data[0][1])
        when = parsedate_to_datetime(msg["Date"])
        for part in msg.walk():
            name = part.get_filename()
            name = str(make_header(decode_header(name))) if name else ""
            if name.lower().endswith((".xlsx", ".xlsm")):
                yield when, name, part.get_payload(decode=True)
    box.logout()


def sources():
    if os.environ.get("YADISK_URL"):
        yield from yadisk(os.environ["YADISK_URL"])
    if os.environ.get("IMAP_USER"):
        yield from attachments()


def main(found=None):
    newest = {}
    with tempfile.TemporaryDirectory() as tmp:
        for n, (when, name, data) in enumerate(found if found is not None else sources()):
            path = Path(tmp) / f"{n}.xlsx"
            path.write_bytes(data)
            os.utime(path, (when.timestamp(), when.timestamp()))  # дата остатков, если в самом файле её нет
            try:
                _, _, kind = import_stock.read(path)
            except Exception:  # noqa: BLE001 — не выгрузка остатков (другой Excel в письме)
                continue
            store = STORE[kind]
            if store not in newest or when > newest[store][0]:
                newest[store] = (when, name, path)
        for store, (when, name, path) in newest.items():
            print(f"{store}: «{name}» от {when:%d.%m.%Y %H:%M}")
            import_stock.main(store, path)
    if not newest:
        print("Файлов с остатками не найдено")


if __name__ == "__main__":
    main()
