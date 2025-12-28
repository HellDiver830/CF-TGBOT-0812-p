# CF-TGBOT-0812-p

Телеграм-бот для сотрудников торговых точек (регистрация, отчеты, уведомления, таблицы).

## Быстрый старт (Windows)
1) Установите Python 3.10+  
2) В папке проекта:
```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
3) Заполните `.env` (BOT_TOKEN и др.)  
4) Настройте `data/points.yaml` и (при необходимости) `data/qa.yaml`, `data/weekly.yaml`  
5) Запуск:
```bat
python -m app.main
```

## Быстрый старт (Linux/macOS)
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.main
```

## Настройка торговых точек
Список городов и точек задается в `data/points.yaml`.  
Бот использует только варианты из списка (чтобы не было "Питер/Санкт-Петербург" и т.п.).

Каждая точка может иметь:
- `group`: 1 или 2 (для таблиц 1/2 и архивов 3/4)
- `timezone`: IANA timezone (например `Europe/Moscow`, `Asia/Almaty`)
- `open_deadline` / `close_deadline` (HH:MM)

## Таблицы
По умолчанию бот ведет Excel-файл `data/cf_reports.xlsx` с 4 листами:
- `Points_Group1` (таблица 1)
- `Points_Group2` (таблица 2)
- `Archive_Group1` (таблица 3)
- `Archive_Group2` (таблица 4)

Опционально можно дублировать запись в Google Sheets (см. `.env`).

## Привязка чата для отчетов
Админ в нужном групповом чате выполняет команду:
- `/set_report_chat` → выбирает город и точку → бот запоминает `chat_id` для этой точки

После этого отчеты по точке будут отправляться в привязанный чат.

## Админ-рассылка сотрудникам
- `/broadcast` (только ADMIN_IDS из `.env`) — отправка информационных сообщений всем зарегистрированным сотрудникам.

## Команды
- `/start` — старт/меню
- `/help` — подсказка
- `/set_report_chat` — привязка чата к точке (админ)
- `/broadcast` — рассылка (админ)
