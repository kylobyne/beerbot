import html
import json
import logging
import time
import uuid

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import BUY_OPTIONS, INVOICE_LIFETIME
from database import (
    create_invoice,
    get_invoice_status,
    settle_paid_invoice,
)
import messages
from handlers.middleware import CooldownMiddleware


router = Router()
router.callback_query.middleware(CooldownMiddleware())


@router.message(Command("buy"))
async def command_buy(message: Message):
    builder = InlineKeyboardBuilder()

    for key, item in BUY_OPTIONS.items():
        button_text = f"{item['attempts']} попыток - ⭐{item['stars']}"

        if item["attempts"] == 10:
            builder.add(
                InlineKeyboardButton(
                    text=button_text,
                    callback_data=f"buy:{key}",
                    icon_custom_emoji_id="5440539497383087970",
                )
            )
        else:
            builder.button(text=button_text, callback_data=f"buy:{key}")

    name = message.from_user.full_name if message.from_user else "Игрок"
    builder.adjust(1)

    await message.answer(
        messages.BUY_MENU.format(name=html.escape(name)),
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("buy:"))
async def buy_callback(callback: CallbackQuery):
    value = (callback.data or "").removeprefix("buy:")
    if value not in BUY_OPTIONS:
        await callback.answer("Ошибка покупки", show_alert=True)
        return

    if not isinstance(callback.message, Message):
        await callback.answer("Не удалось открыть покупку.", show_alert=True)
        return

    item = BUY_OPTIONS[value]
    invoice_id = str(uuid.uuid4())
    now = int(time.time())

    create_invoice(invoice_id=invoice_id, user_id=callback.from_user.id, created_at=now)

    payload_data = {
        "invoice_id": invoice_id,
        "attempts": item["attempts"],
        "chat_id": callback.message.chat.id,
        "created_at": now,
    }

    await callback.message.answer_invoice(
        title="Активации",
        description=f"Оплата {item['attempts']} активаций",
        payload=json.dumps(payload_data),
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label="Telegram Stars", amount=item["stars"])],
    )

    await callback.answer()


@router.pre_checkout_query()
async def process_pre_checkout(query: PreCheckoutQuery):
    try:
        payload = json.loads(query.invoice_payload)
    except (json.JSONDecodeError, TypeError) as error:
        logging.warning(
            "Rejected malformed pre-checkout payload from user %s: %s",
            query.from_user.id,
            error,
        )
        await query.answer(ok=False, error_message="Ошибка валидации структуры платежа.")
        return

    if not isinstance(payload, dict):
        await query.answer(ok=False, error_message="Ошибка валидации структуры платежа.")
        return

    invoice_id = payload.get("invoice_id")
    created_at = payload.get("created_at")
    if not isinstance(invoice_id, str) or not invoice_id or not isinstance(created_at, int):
        await query.answer(ok=False, error_message="Критическая ошибка данных платежа.")
        return

    if int(time.time()) - created_at > INVOICE_LIFETIME:
        await query.answer(
            ok=False,
            error_message="Срок действия счета истек (10 мин). Создайте новый инвойс.",
        )
        return

    status = get_invoice_status(invoice_id, user_id=query.from_user.id)
    if status == "paid":
        await query.answer(ok=False, error_message="Этот счет уже был успешно оплачен.")
        return
    if status is None:
        await query.answer(ok=False, error_message="Счет не найден в системе бота.")
        return

    await query.answer(ok=True)


@router.message(F.successful_payment)
async def successful_payment(message: Message):
    if not message.from_user:
        return

    try:
        payload = json.loads(message.successful_payment.invoice_payload)
        if not isinstance(payload, dict):
            raise ValueError("payment payload must be a JSON object")
        invoice_id = payload.get("invoice_id")
        attempts = int(payload.get("attempts"))
        target_chat_id = int(payload.get("chat_id"))
    except (json.JSONDecodeError, ValueError, TypeError) as error:
        logging.warning(
            "Ignoring malformed successful-payment payload from user %s: %s",
            message.from_user.id,
            error,
        )
        return

    if not isinstance(invoice_id, str) or not invoice_id:
        logging.warning(
            "Ignoring successful payment without an invoice ID from user %s",
            message.from_user.id,
        )
        return

    total_attempts = settle_paid_invoice(
        invoice_id,
        user_id=message.from_user.id,
        amount=attempts,
    )
    if total_attempts is None:
        return

    name = message.from_user.full_name

    try:
        await message.bot.send_message(
            chat_id=target_chat_id,
            text=messages.BUY_SUCCESS.format(
                name=html.escape(name),
                attempts=attempts,
                total_attempts=total_attempts,
            ),
            parse_mode="HTML",
        )
    except TelegramAPIError:
        logging.exception(
            "Could not send purchase confirmation to chat %s; falling back to private chat",
            target_chat_id,
        )
        await message.answer(
            text=messages.BUY_SUCCESS.format(
                name=html.escape(name),
                attempts=attempts,
                total_attempts=total_attempts,
            ),
            parse_mode="HTML",
        )
