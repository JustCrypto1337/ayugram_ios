import os
from datetime import datetime
from typing import Optional

from telethon import TelegramClient, events, utils
from telethon.tl.custom import Message
from telethon.tl.types import MessageMediaDocument, MessageMediaPhoto, PeerChannel

from notifier import Notifier
from storage import Storage


class Watcher:
    def __init__(
        self,
        client: TelegramClient,
        storage: Storage,
        notifier: Notifier,
    ) -> None:
        self._client = client
        self._storage = storage
        self._notifier = notifier

    def register_handlers(self) -> None:
        self._client.add_event_handler(self._on_new_message, events.NewMessage(incoming=True))
        self._client.add_event_handler(self._on_edit, events.MessageEdited(incoming=True))
        self._client.add_event_handler(self._on_delete, events.MessageDeleted())

    async def _on_new_message(self, event: events.NewMessage.Event) -> None:
        message = event.message
        chat_id = event.chat_id
        sender = await event.get_sender()
        chat = await event.get_chat()
        sender_name = _display_name(sender)
        chat_title = _display_name(chat)

        media_type = detect_media_type(message)
        media_path = None
        is_ttl = is_ttl_media(message)

        if media_type:
            media_path = await self._download_media(message, chat_id, media_type)

        await self._storage.save_message(
            chat_id=chat_id,
            message_id=message.id,
            sender_id=message.sender_id,
            sender_name=sender_name,
            chat_title=chat_title,
            date=message.date or datetime.utcnow(),
            text=message.message,
            media_type=media_type,
            media_path=media_path,
            is_ttl=is_ttl,
        )

        if is_ttl:
            caption = build_caption("Получено одноразовое сообщение", message, chat_title, sender_name)
            if media_path:
                await self._notifier.send_media(caption, media_path, media_type)
            else:
                await self._notifier.send_text(caption)

    async def _on_edit(self, event: events.MessageEdited.Event) -> None:
        message = event.message
        chat_title = _display_name(await event.get_chat())
        sender = await event.get_sender()
        sender_name = _display_name(sender)

        stored = await self._storage.get_message(event.chat_id, message.id)
        if stored:
            await self._storage.save_edit(
                chat_id=event.chat_id,
                message_id=message.id,
                old_text=stored.get("text"),
                old_media_path=stored.get("media_path"),
            )

        media_type = detect_media_type(message)
        media_path = stored.get("media_path") if stored else None
        is_ttl = is_ttl_media(message)

        if media_type and (not media_path or not os.path.exists(media_path)):
            media_path = await self._download_media(message, event.chat_id, media_type)

        await self._storage.save_message(
            chat_id=event.chat_id,
            message_id=message.id,
            sender_id=message.sender_id,
            sender_name=sender_name,
            chat_title=chat_title,
            date=message.date or datetime.utcnow(),
            text=message.message,
            media_type=media_type,
            media_path=media_path,
            is_ttl=is_ttl,
            existing=stored,
        )

        if stored:
            caption = build_edit_caption(chat_title, sender_name, stored.get("text"), message.message)
            await self._notifier.send_text(caption)

    async def _on_delete(self, event: events.MessageDeleted.Event) -> None:
        chat_id = _resolve_chat_id(event)
        for msg_id in event.deleted_ids:
            candidates = []
            if chat_id is not None:
                record = await self._storage.get_message(chat_id, msg_id)
                if record:
                    candidates.append(record)
            if not candidates:
                candidates = await self._storage.find_messages_by_message_id(msg_id)
            if not candidates:
                continue

            for record in candidates:
                caption = build_deletion_caption(
                    chat_title=record.get("chat_title"),
                    sender_name=record.get("sender_name"),
                    text=record.get("text"),
                )

                media_path = record.get("media_path")
                media_type = record.get("media_type")

                if media_path and os.path.exists(media_path):
                    await self._notifier.send_media(caption, media_path, media_type)
                else:
                    await self._notifier.send_text(caption)

                await self._storage.delete_message(record["chat_id"], msg_id)

    async def _download_media(self, message: Message, chat_id: int, media_type: str) -> Optional[str]:
        directory = os.path.join(self._storage.media_root, str(chat_id))
        os.makedirs(directory, exist_ok=True)
        file_name = f"{message.id}"
        path = await self._client.download_media(message, file=os.path.join(directory, file_name))
        return path


def detect_media_type(message: Message) -> Optional[str]:
    if isinstance(message.media, MessageMediaPhoto):
        return "photo"
    if isinstance(message.media, MessageMediaDocument):
        document = message.document
        if getattr(message, "video", None) or _has_mime(document, "video"):
            return "video"
        if getattr(message, "voice", None):
            return "voice"
        if getattr(message, "audio", None):
            return "audio"
        return "document"
    if message.sticker:
        return "sticker"
    return None


def is_ttl_media(message: Message) -> bool:
    media = message.media
    if isinstance(media, (MessageMediaPhoto, MessageMediaDocument)):
        return bool(getattr(media, "ttl_seconds", None))
    return False


def build_caption(prefix: str, message: Message, chat_title: Optional[str], sender_name: Optional[str]) -> str:
    lines = [prefix]
    if chat_title:
        lines.append(f"Чат: {chat_title}")
    if sender_name:
        lines.append(f"От: {sender_name}")
    if message.message:
        lines.append(f"Текст: {message.message}")
    return "\n".join(lines)


def build_deletion_caption(chat_title: Optional[str], sender_name: Optional[str], text: Optional[str]) -> str:
    lines = ["Сообщение удалено"]
    if chat_title:
        lines.append(f"Чат: {chat_title}")
    if sender_name:
        lines.append(f"От: {sender_name}")
    if text:
        lines.append(f"Текст: {text}")
    return "\n".join(lines)


def build_edit_caption(
    chat_title: Optional[str],
    sender_name: Optional[str],
    old_text: Optional[str],
    new_text: Optional[str],
) -> str:
    lines = ["Сообщение отредактировано"]
    if chat_title:
        lines.append(f"Чат: {chat_title}")
    if sender_name:
        lines.append(f"От: {sender_name}")
    if old_text:
        lines.append(f"Было: {old_text}")
    if new_text:
        lines.append(f"Стало: {new_text}")
    return "\n".join(lines)


def _display_name(entity: Optional[object]) -> Optional[str]:
    if not entity:
        return None
    name = getattr(entity, "title", None) or getattr(entity, "first_name", None)
    last_name = getattr(entity, "last_name", None)
    if name and last_name:
        return f"{name} {last_name}".strip()
    return name


def _has_mime(document: Optional[object], prefix: str) -> bool:
    if not document or not hasattr(document, "mime_type"):
        return False
    return str(document.mime_type).startswith(prefix)


def _resolve_chat_id(event: events.MessageDeleted.Event) -> Optional[int]:
    if event.chat_id is not None:
        return event.chat_id
    original = getattr(event, "original_update", None)
    if original:
        channel_id = getattr(original, "channel_id", None)
        if channel_id:
            try:
                return utils.get_peer_id(PeerChannel(channel_id))
            except Exception:  # noqa: BLE001
                return -channel_id
        peer = getattr(original, "peer", None)
        if peer:
            try:
                return utils.get_peer_id(peer)
            except Exception:  # noqa: BLE001
                pass
    if event._entities:
        for entity in event._entities.values():
            try:
                return utils.get_peer_id(entity)
            except ValueError:
                continue
    return None
