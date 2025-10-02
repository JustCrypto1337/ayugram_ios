import asyncio
from typing import Optional

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import Message
from telethon import TelegramClient
from uvicorn import Config as UvicornConfig, Server as UvicornServer

from config import (
    DATABASE_PATH,
    DASHBOARD_HOST,
    DASHBOARD_PORT,
    DASHBOARD_TOKEN,
    GOOGLE_AUTH_METHOD,
    GOOGLE_DRIVE_FOLDER_ID,
    GOOGLE_OAUTH_CLIENT_SECRETS,
    GOOGLE_OAUTH_TOKEN_FILE,
    GOOGLE_SERVICE_ACCOUNT_FILE,
    GOOGLE_UPLOAD_INTERVAL,
    MEDIA_ROOT,
    OWNER_TELEGRAM_ID,
    SESSION_NAME,
    TELEGRAM_API_HASH,
    TELEGRAM_API_ID,
    TELEGRAM_BOT_TOKEN,
    validate_config,
)
from dashboard import create_dashboard_app
from drive_uploader import DriveUploader
from notifier import Notifier
from storage import Storage
from watcher import Watcher


async def main() -> None:
    validate_config()
    storage = Storage(DATABASE_PATH, MEDIA_ROOT)
    await storage.init()

    bot = Bot(
        token=TELEGRAM_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    notifier = Notifier(bot, OWNER_TELEGRAM_ID)

    client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
    watcher = Watcher(client, storage, notifier)
    watcher.register_handlers()

    dashboard_app = create_dashboard_app(storage, MEDIA_ROOT, DASHBOARD_TOKEN)
    dashboard_config = UvicornConfig(
        app=dashboard_app,
        host=DASHBOARD_HOST,
        port=DASHBOARD_PORT,
        log_level="info",
        loop="asyncio",
    )
    dashboard_server = UvicornServer(dashboard_config)
    dashboard_server.install_signal_handlers = False

    uploader = DriveUploader(
        storage,
        GOOGLE_SERVICE_ACCOUNT_FILE,
        GOOGLE_DRIVE_FOLDER_ID,
        GOOGLE_AUTH_METHOD,
        GOOGLE_OAUTH_CLIENT_SECRETS,
        GOOGLE_OAUTH_TOKEN_FILE,
    )

    dp = Dispatcher()

    @dp.message(Command("history"))
    async def history(message: Message) -> None:
        if message.from_user and message.from_user.id != OWNER_TELEGRAM_ID:
            return
        parts = message.text.split()
        if len(parts) != 3:
            await message.answer("Использование: /history <chat_id> <message_id>")
            return
        try:
            chat_id = int(parts[1])
            msg_id = int(parts[2])
        except ValueError:
            await message.answer("chat_id и message_id должны быть числами")
            return

        record = await storage.get_message(chat_id, msg_id)
        edits = await storage.get_edits(chat_id, msg_id)
        if not record:
            await message.answer("Запись не найдена")
            return

        lines = ["История сообщения"]
        if record.get("chat_title"):
            lines.append(f"Чат: {record['chat_title']}")
        if record.get("sender_name"):
            lines.append(f"От: {record['sender_name']}")
        if record.get("text"):
            lines.append(f"Текущий текст: {record['text']}")
        lines.append(f"Всего изменений: {len(edits)}")
        for idx, edit in enumerate(edits, start=1):
            lines.append(f"#{idx} {edit['edit_date']}: {edit['old_text'] or 'без текста'}")
        await message.answer("\n".join(lines))

        media_path = record.get("media_path")
        media_type = record.get("media_type")
        if media_path:
            await notifier.send_media(
                caption=f"История: chat={chat_id}, message={msg_id}",
                file_path=media_path,
                media_type=media_type,
            )

    @dp.message(Command("dashboard"))
    async def dashboard_link(message: Message) -> None:
        if message.from_user and message.from_user.id != OWNER_TELEGRAM_ID:
            return
        url = f"http://{DASHBOARD_HOST}:{DASHBOARD_PORT}/?token={DASHBOARD_TOKEN}"
        await message.answer(f"Дашборд: {url}")

    @dp.message(Command("cloud"))
    async def cloud_link(message: Message) -> None:
        if message.from_user and message.from_user.id != OWNER_TELEGRAM_ID:
            return
        parts = message.text.split()
        if len(parts) != 3:
            await message.answer("Использование: /cloud <chat_id> <message_id>")
            return
        try:
            chat_id = int(parts[1])
            msg_id = int(parts[2])
        except ValueError:
            await message.answer("chat_id и message_id должны быть числами")
            return
        record = await storage.get_message(chat_id, msg_id)
        if not record:
            await message.answer("Запись не найдена")
            return
        link = record.get("drive_file_link")
        if link:
            await message.answer(f"Google Drive: {link}")
        elif uploader.is_enabled():
            await message.answer("Файл ещё не загружен в облако, попробуйте позже.")
        else:
            await message.answer("Загрузка в Google Drive не настроена.")

    await client.start()
    await notifier.send_text("Мониторинг запущен")

    tasks: set[asyncio.Task[object]] = set()
    tasks.add(asyncio.create_task(client.run_until_disconnected()))
    tasks.add(asyncio.create_task(dp.start_polling(bot)))
    tasks.add(asyncio.create_task(dashboard_server.serve()))

    if uploader.is_enabled():
        tasks.add(asyncio.create_task(uploader.start(GOOGLE_UPLOAD_INTERVAL)))

    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)

    await bot.session.close()
    await client.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
