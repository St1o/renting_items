# PostgreSQL и необязательный Docker-запуск

Основной путь первого запуска — [нативный запуск с SQLite](../README.md). Здесь сохранён отдельный вариант окружения для разработки и проверки PostgreSQL.

## Docker

Установите Docker Desktop или Docker Engine с Compose. Из корня проекта создайте локальные параметры и запустите

```bash
python scripts/setup.py
docker compose up --build
```

В Windows прежний `start.ps1` выполняет эту настройку. Это именно контейнерный скрипт. Для нативного запуска выбирайте `start-local.cmd`.

Интерфейс контейнерной версии — http://localhost:8080. Пароль демо-аккаунтов находится в `.env` в поле POLKA_DEMO_PASSWORD. Контейнерная база и файлы живут в томах postgres_data и media_data. Они независимы от `.local-data` нативной версии. Данные между режимами автоматически не копируются.

Команда `docker compose down` сохраняет тома. Команда с флагом `-v` удаляет их, поэтому не используйте её для обычной остановки.

Копия при остановленных изменениях

```bash
docker compose stop clock
docker compose exec backend python manage.py backup_local /tmp/polka-backup.zip
docker compose cp backend:/tmp/polka-backup.zip ./polka-backup.zip
docker compose start clock
```

Пока идёт экспорт, не изменяйте данные в интерфейсе. Копия содержит приватные снимки и данные доступа.

## PostgreSQL непосредственно в ОС

Нужны Python 3.12, Node.js 24 и PostgreSQL 16+. Создайте базу и пользователя, задайте DATABASE_URL, установите backend/requirements-dev.txt и frontend через npm ci. Подготовьте `.env` через scripts/setup.py, затем выполните `python scripts/dev.py` из своего виртуального окружения.

Пример DATABASE_URL — postgresql://polka:polka@127.0.0.1:5432/polka. Не задавайте POLKA_DATABASE=sqlite для этого режима. UI работает на 5173, backend на 8000. PostgreSQL нужен для испытаний масштаба и её собственных механизмов блокировки.

## Браузерные проверки

```bash
npm --prefix frontend exec -- playwright install chromium
npm --prefix frontend run test:e2e
```

Тестам нужны работающие frontend/backend и созданные seed_demo аккаунты. В окружении задайте POLKA_DEMO_PASSWORD. Используйте отдельную тестовую базу, поскольку сценарии меняют заказы и часы симулятора.
