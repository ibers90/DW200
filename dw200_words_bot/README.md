# DW200 СЛОВА

Telegram-бот на Python, который каждый день в 09:00 по Москве отправляет подписчикам следующее слово из `words.txt`.

## Создание бота

1. Откройте Telegram и найдите `@BotFather`.
2. Выполните команду `/newbot`.
3. Укажите название: `DW200 СЛОВА`.
4. Укажите username бота, например `dw200_words_bot`.
5. BotFather выдаст `BOT_TOKEN`. Его нужно записать в `.env`.

## Настройка `.env`

Скопируйте пример:

```bash
cp .env.example .env
```

Заполните переменные:

```env
BOT_TOKEN=your_bot_token
ALLOWED_USERNAMES=Evlampiya_kazimirovna,ibers90,dimabarbanel,dreaminside_inbox
ADMIN_USERNAMES=ibers90
WORDS_FILE=words.txt
TIMEZONE=Europe/Moscow
SEND_HOUR=9
SEND_MINUTE=0
DATABASE_PATH=bot.db
```

Usernames указываются без `@`. Пользователи и администраторы должны хотя бы один раз написать боту, чтобы бот узнал их Telegram ID.

## Установка и локальный запуск

Нужен Python 3.11+.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python bot.py
```

Бот работает через long polling, веб-сервер не нужен.

## Файл слов

`words.txt` должен быть в UTF-8. Одно слово на строку:

```txt
слово
форма
тишина
```

Пустые строки игнорируются, порядок сохраняется. Чтобы обновить список без перезапуска, замените файл и выполните в Telegram админ-команду `/reload_words`.

## Команды

- `/start` — подписаться на ежедневные слова.
- `/stop` — отписаться.
- `/status` — проверить подписку, номер текущего слова и остаток.
- `/today` — получить текущее слово без увеличения индекса.
- `/help` — список команд.
- `/send_now` — админ-команда, отправляет следующее слово всем подписчикам.
- `/reload_words` — админ-команда, перечитывает `words.txt`.
- `/progress` — админ-команда, показывает индекс, остаток и число активных подписчиков.

## Systemd на VPS

Пример установки в `/opt/dw200_words_bot`:

```bash
sudo mkdir -p /opt/dw200_words_bot
sudo rsync -a ./ /opt/dw200_words_bot/
cd /opt/dw200_words_bot
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
sudo nano .env
```

Создайте сервис:

```bash
sudo nano /etc/systemd/system/dw200-words-bot.service
```

Содержимое:

```ini
[Unit]
Description=DW200 words Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/dw200_words_bot
EnvironmentFile=/opt/dw200_words_bot/.env
ExecStart=/opt/dw200_words_bot/.venv/bin/python /opt/dw200_words_bot/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Запуск:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now dw200-words-bot
sudo systemctl status dw200-words-bot
```

Логи:

```bash
journalctl -u dw200-words-bot -f
```

## Обновление списка слов на VPS

1. Отредактируйте `/opt/dw200_words_bot/words.txt`.
2. В Telegram выполните `/reload_words`.

Если бот был выключен и пропустил 09:00 по Москве, при следующем запуске он отправит одно следующее слово сразу и продолжит расписание.
