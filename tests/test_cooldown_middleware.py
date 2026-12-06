import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from handlers.middleware import CooldownMiddleware


class CooldownMiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_pagination_does_not_expire_purchase_cooldown(self):
        middleware = CooldownMiddleware()
        handler = AsyncMock(return_value="handled")
        data = {}

        def make_event(callback_data):
            return SimpleNamespace(
                data=callback_data,
                message=SimpleNamespace(chat=SimpleNamespace(id=-100)),
                from_user=SimpleNamespace(id=42),
                answer=AsyncMock(),
            )

        purchase_event = make_event("buy:5")
        pagination_event = make_event("beer_top:-100:1")
        with patch(
            "handlers.middleware.time.monotonic",
            side_effect=(100.0, 104.0, 104.0),
        ):
            await middleware(handler, purchase_event, data)
            await middleware(handler, pagination_event, data)
            await middleware(handler, purchase_event, data)

        self.assertEqual(handler.await_count, 2)
        purchase_event.answer.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
