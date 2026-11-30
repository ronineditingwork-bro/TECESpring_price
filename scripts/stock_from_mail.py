"""Остатки TECE (Ростов-на-Дону, Москва) из писем в отдельном почтовом ящике.

Запуск: python scripts/stock_from_mail.py
Настройки — переменные окружения (на GitHub это секреты репозитория, см. README):
  IMAP_HOST      сервер почты, например imap.yandex.ru или imap.gmail.com
  IMAP_USER      адрес ящика
  IMAP_PASSWORD  пароль приложения для этого ящика (не обычный пароль)

Скрипт только читает письма за последние 7 дней (ничего не удаляет и не помечает прочитанным),
берёт из них вложения Excel и по колонке остатков понимает склад:
  «Доступно»          — выгрузка Ростова-на-Дону,
  «Текущие остатки»   — прайс ОБЕРОН с остатками Москвы.
Для каждого склада берётся самое свежее письмо. Вложения, где таких колонок нет, пропускаются.
"""
import datetime
import email
import imaplib
import os
import sys
import tempfile
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import import_stock  # noqa: E402

STORE = {"Доступно": "Ростов-на-Дону", "Текущие остатки": "Москва"}
DAYS = 7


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


def main():
    newest = {}
    with tempfile.TemporaryDirectory() as tmp:
        for n, (when, name, data) in enumerate(attachments()):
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
            print(f"{store}: «{name}» из письма от {when:%d.%m.%Y %H:%M}")
            import_stock.main(store, path)
    if not newest:
        print(f"За {DAYS} дней писем с остатками нет")


if __name__ == "__main__":
    main()
