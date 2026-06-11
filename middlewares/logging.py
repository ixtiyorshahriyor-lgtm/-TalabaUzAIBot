import logging
from typing import Any, Awaitable, Callable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

logger = logging.getLogger("bot")


class LoggingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user:
            logger.debug("Update from user_id=%s @%s", user.id, user.username)
        try:
            return await handler(event, data)
        except Exception as exc:
            logger.exception("Unhandled exception in handler: %s", exc)
            raise
