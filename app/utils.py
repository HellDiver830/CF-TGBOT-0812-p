from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

DATE_RE = re.compile(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})$")

def parse_date(text: str, tz: str) -> dt.date:
    t = text.strip().lower()
    now = dt.datetime.now(ZoneInfo(tz)).date()
    if t in {"сегодня", "today"}:
        return now
    if t in {"вчера", "yesterday"}:
        return now - dt.timedelta(days=1)
    m = DATE_RE.match(t)
    if not m:
        raise ValueError("bad date")
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 100:
        y += 2000
    return dt.date(y, mo, d)

def fmt_date(d: dt.date) -> str:
    return d.strftime("%d.%m.%Y")

def parse_float(text: str) -> float:
    t = text.strip().replace(" ", "").replace(",", ".")
    return float(t)

def parse_int(text: str) -> int:
    t = text.strip().replace(" ", "")
    return int(t)

def now_iso_utc() -> str:
    return dt.datetime.utcnow().replace(microsecond=0).isoformat()

def now_local_iso(tz: str) -> str:
    return dt.datetime.now(ZoneInfo(tz)).replace(microsecond=0).isoformat()

def make_caption_open(city: str, point: str, report_date: str, sent_at_local: str, employee: str, cash_morning: float) -> str:
    return (
        f"<b>Отчет об открытии</b>\n"
        f"<b>Город:</b> {city}\n"
        f"<b>Точка:</b> {point}\n"
        f"<b>Дата:</b> {report_date}\n"
        f"<b>Время отправки:</b> {sent_at_local}\n"
        f"<b>Сотрудник:</b> {employee}\n"
        f"<b>Наличные (утро):</b> {cash_morning}"
    )

def make_caption_close(city: str, point: str, report_date: str, sent_at_local: str, employee: str, cash_close: float, revenue: float, conversion: float, yds_clients: int, yds_sales: int) -> str:
    return (
        f"<b>Отчет о закрытии</b>\n"
        f"<b>Город:</b> {city}\n"
        f"<b>Точка:</b> {point}\n"
        f"<b>Дата:</b> {report_date}\n"
        f"<b>Время отправки:</b> {sent_at_local}\n"
        f"<b>Сотрудник:</b> {employee}\n"
        f"<b>Наличные (закрытие):</b> {cash_close}\n"
        f"<b>Выручка (день):</b> {revenue}\n"
        f"<b>Конверсия:</b> {conversion}\n"
        f"<b>Клиенты ЮДС:</b> {yds_clients}\n"
        f"<b>Продажи ЮДС:</b> {yds_sales}"
    )
