from typing import Optional

from aiogram import Bot
from aiogram.types import FSInputFile


class Notifier:
    def __init__(self, bot: Bot, owner_id: int) -> None:
        self._bot = bot
        self._owner_id = owner_id

    async def send_text(self, text: str) -> None:
        await self._bot.send_message(chat_id=self._owner_id, text=text)

    async def send_media(
        self,
        caption: str,
        file_path: str,
        media_type: Optional[str],
    ) -> None:
        file = FSInputFile(file_path)
        if media_type == "photo":
            await self._bot.send_photo(self._owner_id, photo=file, caption=caption)
        elif media_type == "video":
            await self._bot.send_video(self._owner_id, video=file, caption=caption)
        elif media_type == "voice":
            await self._bot.send_voice(self._owner_id, voice=file, caption=caption)
        elif media_type == "audio":
            await self._bot.send_audio(self._owner_id, audio=file, caption=caption)
        elif media_type == "sticker":
            await self._bot.send_sticker(self._owner_id, sticker=file)
        else:
            await self._bot.send_document(self._owner_id, document=file, caption=caption)
