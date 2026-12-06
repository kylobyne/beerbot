import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery

from config import COOLDOWN_TIME, PAGINATION_COOLDOWN_SECONDS
import messages


class CooldownMiddleware(BaseMiddleware):
    def __init__(self) -> None:
        super().__init__()
        self.cooldown_durations = {
            "purchase": COOLDOWN_TIME,
            "pagination": PAGINATION_COOLDOWN_SECONDS,
        }
        self.user_cooldowns: dict[tuple[str, int], float] = {}

    async def __call__(
        self,
        handler: Callable[[CallbackQuery, dict[str, Any]], Awaitable[Any]],
        event: CallbackQuery,
        data: dict[str, Any],
    ) -> Any:
        if not event.data or not event.message:
            return await handler(event, data)

        current_time = time.monotonic()
        alert_text = ""

        if event.data.startswith("buy:"):
            cooldown_key = ("purchase", event.from_user.id)
            alert_text = getattr(
                messages,
                "BUY_COOLDOWN",
                "Пожалуйста, подождите {remaining} сек. перед следующей покупкой.",
            )
        elif event.data.startswith("beer_top:"):
            if event.data.endswith(":current"):
                return await handler(event, data)

            cooldown_key = ("pagination", event.message.chat.id)
            alert_text = messages.TOO_FAST
        else:
            return await handler(event, data)

        self.user_cooldowns = {
            key: timestamp
            for key, timestamp in self.user_cooldowns.items()
            if current_time - timestamp < self.cooldown_durations[key[0]]
        }

        cooldown_duration = self.cooldown_durations[cooldown_key[0]]
        last_click = self.user_cooldowns.get(cooldown_key, 0)

        if current_time - last_click < cooldown_duration:
            remaining = int(cooldown_duration - (current_time - last_click))

            if "{remaining}" in alert_text:
                text_to_show = alert_text.format(remaining=remaining)
            else:
                text_to_show = f"{alert_text} ({remaining} сек.)"

            await event.answer(text_to_show, show_alert=True)
            return

        self.user_cooldowns[cooldown_key] = current_time
        return await handler(event, data)
