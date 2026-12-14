# Умное напоминание об осанке — серверная часть

## Участники
- Жилина Анастасия Александровна — `@NastyaZhilinaRis2`

## Тема проекта
Серверная часть системы контроля осанки.

## Задачи
- Разработка REST API на FastAPI: приём данных от датчика, логика определения неправильной осанки (калибровка, пороги, учёт времени), хранение статистики в PostgreSQL, журнал тревог и заглушка push-уведомлений;
- Покрытие сервера тестами (pytest);
- Настройка CI через GitHub Actions: автоматическая проверка линтером (ruff) и запуск тестов при каждом пуше в любую ветку и при каждом pull request в main;
- Настройка CD через Railway: автоматический деплой при каждом пуше в main.

## Ожидаемый результат к декабрю 2026 года
Работающий сервер на FastAPI с REST API, покрытый тестами, с настроенным CI/CD через GitHub Actions и Railway, документация (README, описание API).

## Живой сервер
https://smart-posture-production.up.railway.app/

Интерактивная документация API (Swagger UI) открывается по адресу `/docs`, схема OpenAPI — `/openapi.json`.

## Как работает определение осанки
Датчик расстояния присылает замеры на `POST /measure`. Сервер сравнивает расстояние с эталонным (`calibrated`):

- отклонение не больше `threshold` см — статус `ok`;
- отклонение больше `threshold`, но держится меньше `duration` секунд — статус `warning`;
- отклонение держится `duration` секунд и дольше — статус `bad`. В момент перехода в `bad` отправляется push-уведомление (сейчас заглушка — запись в лог) и в журнал тревог добавляется запись.

Эталон задаётся через `POST /calibrate`: текущее расстояние сохраняется как правильное положение.
Значения по умолчанию: `threshold` = 10 см, `duration` = 300 с, `calibrated` = 40 см.

## Описание API

| Метод | Путь | Описание |
|---|---|---|
| GET | `/` | Проверка, что сервер работает |
| POST | `/measure` | Приём замера от датчика |
| GET | `/status` | Текущее состояние устройства |
| GET | `/stats` | Статистика за сегодня |
| GET | `/alerts?limit=10` | Журнал тревог (последние `limit` записей, от 1 до 100) |
| GET | `/settings` | Текущие настройки |
| POST | `/settings` | Изменение настроек |
| POST | `/calibrate` | Калибровка: текущее расстояние становится эталоном |

При неверных входных данных сервер отвечает `422 Unprocessable Entity`.

### `POST /measure`
Запрос (`distance` — расстояние в см, от 0 до 500):
```json
{"distance": 42.5}
```
Ответ (`current` — `ok`, `warning` или `bad`):
```json
{"status": "ok", "current": "ok"}
```

### `GET /status`
```json
{
  "distance": 42.5,
  "status": "warning",
  "bad_since": "2026-12-14T10:15:02.123456",
  "last_update": "2026-12-14T10:15:20.654321"
}
```
`bad_since` — с какого момента осанка неправильная (`null`, если всё хорошо).

### `GET /stats`
```json
{
  "date": "2026-12-14",
  "total_samples": 1250,
  "good_seconds": 2310,
  "bad_seconds": 190,
  "good_minutes": 38.5,
  "bad_minutes": 3.2
}
```
Каждому замеру засчитывается время до следующего замера, но не больше 10 секунд (более длинные паузы считаются выключенным датчиком). Статус `warning` считается хорошей осанкой.

### `GET /alerts`
```json
{
  "count": 1,
  "alerts": [
    {
      "id": 1,
      "distance": 25.0,
      "bad_seconds": 301,
      "message": "Плохая осанка! Пора выпрямиться.",
      "timestamp": "2026-12-14T10:20:03.000000"
    }
  ]
}
```
Тревога записывается один раз при переходе в статус `bad`, а не на каждый плохой замер.

### `GET /settings`, `POST /settings`
Можно передать одно или оба поля: `threshold` (0–100 см) и `duration` (1–3600 с).
```json
{"threshold": 15, "duration": 120}
```
Ответ — все настройки после изменения:
```json
{"threshold": 15.0, "duration": 120, "calibrated": 40.0}
```

### `POST /calibrate`
```json
{"status": "calibrated", "distance": 42.5}
```

## Запуск

### Локально
Нужен Python 3.12.
```bash
pip install -r requirements-dev.txt
uvicorn main:app --reload
```
Без переменной `DATABASE_URL` используется SQLite (файл `posture.db`). Для PostgreSQL:
```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/posture
```

### Через Docker Compose (сервер + PostgreSQL)
```bash
docker compose up --build
```
Сервер будет доступен на http://localhost:8001, PostgreSQL — на порту 5433.

## Тесты и линтер
```bash
pytest
ruff check .
```
Тесты используют отдельную базу SQLite `test.db`, которая очищается перед каждым тестом.
