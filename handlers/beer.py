import asyncio
import html
import logging

from aiogram import Router
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import Command
from aiogram.types import Message

import messages

from config import COOLDOWN_SECONDS
from handlers.formatting import format_liters
from services.beer import BeerOutcome, process_beer_command


router = Router()
REPLY_RETRY_DELAYS = (1, 2, 4, 8)


async def _reply_with_retry(message: Message, text: str) -> None:
    for attempt in range(len(REPLY_RETRY_DELAYS) + 1):
        try:
            await message.reply(text, parse_mode="HTML")
            return
        except TelegramNetworkError:
            if attempt == len(REPLY_RETRY_DELAYS):
                raise

            delay = REPLY_RETRY_DELAYS[attempt]
            logging.warning(
                "Telegram network error sending /beer reply in chat %s; "
                "retry %s/%s in %s seconds",
                message.chat.id,
                attempt + 1,
                len(REPLY_RETRY_DELAYS),
                delay,
            )
            await asyncio.sleep(delay)


@router.message(Command("beer"))
async def command_beer(message: Message):
    if not message.from_user:
        return

    if message.chat.type == "private":
        await _reply_with_retry(message, messages.PRIVATE_DISABLED)
        return

    name = message.from_user.full_name
    username = message.from_user.username
    result = process_beer_command(
        chat_id=message.chat.id,
        user_id=message.from_user.id,
        username=username,
        full_name=name,
    )

    if result.outcome is BeerOutcome.BANNED:
        if result.should_notify_ban:
            await _reply_with_retry(message, messages.DRINKING_BANNED)
        return

    if result.outcome is BeerOutcome.COOLDOWN:
        minutes, seconds = divmod(int(result.cooldown_seconds or 0), 60)
        await _reply_with_retry(
            message,
            messages.COOLDOWN_EARLY.format(
                name=html.escape(name),
                minutes=minutes,
                seconds=seconds,
                total_liters=format_liters(result.total_liters or 0),
            ),
        )
        return

    cooldown = COOLDOWN_SECONDS if result.outcome is BeerOutcome.FREE_SUCCESS else 0
    minutes, seconds = divmod(cooldown, 60)

    await _reply_with_retry(
        message,
        messages.DRINK_NEXT.format(
            name=html.escape(name),
            liters=format_liters(result.liters or 0),
            total_liters=format_liters(result.total_liters or 0),
            minutes=minutes,
            seconds=seconds,
        ),
    )
