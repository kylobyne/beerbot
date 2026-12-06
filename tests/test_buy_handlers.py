import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from handlers.buy import buy_callback, process_pre_checkout


class BuyCallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_purchase_without_source_message_is_rejected(self):
        callback = SimpleNamespace(
            data="buy:5",
            message=None,
            from_user=SimpleNamespace(id=42),
            answer=AsyncMock(),
        )

        await buy_callback(callback)

        callback.answer.assert_awaited_once_with(
            "Не удалось открыть покупку.",
            show_alert=True,
        )


class PreCheckoutTests(unittest.IsolatedAsyncioTestCase):
    async def test_malformed_payload_is_rejected(self):
        query = SimpleNamespace(
            invoice_payload="{",
            from_user=SimpleNamespace(id=42),
            answer=AsyncMock(),
        )

        await process_pre_checkout(query)

        query.answer.assert_awaited_once_with(
            ok=False,
            error_message="Ошибка валидации структуры платежа.",
        )

    async def test_database_errors_are_not_hidden_as_invalid_payloads(self):
        query = SimpleNamespace(
            invoice_payload='{"invoice_id": "invoice", "created_at": 100}',
            from_user=SimpleNamespace(id=42),
            answer=AsyncMock(),
        )

        with (
            patch("handlers.buy.time.time", return_value=100),
            patch("handlers.buy.get_invoice_status", side_effect=RuntimeError("database unavailable")),
            self.assertRaisesRegex(RuntimeError, "database unavailable"),
        ):
            await process_pre_checkout(query)

        query.answer.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
