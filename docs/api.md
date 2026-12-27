# API локального продукта

Все ответы — JSON. Ошибки валидации — HTTP 400, отсутствие токена — 401, чужое действие — 403. Имена и суммы показываются в интерфейсе. Денежные суммы в API передаются десятичными строками.

| Метод | Путь | Назначение |
|---|---|---|
| GET | /api/health/ | Проверка доступности |
| POST | /api/register/ | Логин, пароль, имя |
| POST | /api/login/ | Токен |
| POST | /api/logout/ | Отзыв токена |
| GET | /api/state/ | Снимок состояния по роли |
| POST | /api/action/ | Команда, data и уникальный Idempotency-Key |
| POST | /api/photos/ | Multipart с file, item, kind, optional rental |
| GET | /api/photos/id/thumbnail/ | Миниатюра с проверкой прав |
| GET | /api/photos/id/preview/ | Превью |
| GET | /api/photos/id/original/ | Исходные байты |

Формат команды

```json
{"kind":"book","data":{"item":1,"days":1,"rules_accepted":true}}
```

Передавайте заголовки Authorization со значением Token и выданным токеном, Idempotency-Key с новым UUID. Повтор той же команды должен сохранить UUID. Интерфейс генерирует один UUID на нажатие и блокирует повторный клик до завершения. После сетевой ошибки состояние можно получить GET state. Для автоматического повторения запроса клиенту нужно сохранить его первоначальный UUID.

Действия владельца — new_item, initialize, publish, charge, withdraw, relist.
Действия арендатора — book, cancel, arrive, open, take, close_door, accept, reject, report, power, return.
Действия разбора — claim_decide, claim_agree, claim_pay, claim_appeal, rate, rating_appeal, rating_review, refund.
Оператор симулятора — advance, locker, cell, diagnose.

Виды снимков — catalog, baseline, issue, return, damage. Изображения до 10 МБ и 24 мегапикселей, JPEG / PNG / WebP. Для снимка выдачи, возврата и повреждения нужен rental. При выборе существующего имени файл не перезаписывается, имя на диске случайное.

Состояние опрашивается раз в 3 секунды. Размер списка событий ограничен 200 записями. Пагинация историй и оптимизация больших каталогов относятся к следующему этапу.
