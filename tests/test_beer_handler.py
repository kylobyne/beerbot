import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import GetMe

from handlers.beer import command_beer
from services.beer import BeerCommandResult, BeerOutcome


class BeerHandlerTests(unittest.IsolatedAsyncioTestCase):
    def make_message(self):
        return SimpleNamespace(
            from_user=SimpleNamespace(
                id=42,
                username="test_user",
                full_name="Test User",
            ),
            chat=SimpleNamespace(id=-100, type="supergroup"),
            reply=AsyncMock(),
        )

    @patch("handlers.beer.process_beer_command")
    async def test_success_reply_retries_without_reprocessing_drink(self, process_beer):
        message = self.make_message()
        network_error = TelegramNetworkError(method=GetMe(), message="offline")
        message.reply.side_effect = [network_error, None]
        process_beer.return_value = BeerCommandResult(
            outcome=BeerOutcome.FREE_SUCCESS,
            liters=1.5,
            total_liters=3.5,
        )

        with patch("handlers.beer.asyncio.sleep", new_callable=AsyncMock) as sleep:
            await command_beer(message)

        process_beer.assert_called_once_with(
            chat_id=-100,
            user_id=42,
            username="test_user",
            full_name="Test User",
        )
        self.assertEqual(message.reply.await_count, 2)
        sleep.assert_awaited_once_with(1)

    @patch("handlers.beer.process_beer_command")
    async def test_network_failure_is_raised_after_bounded_retries(self, process_beer):
        message = self.make_message()
        network_error = TelegramNetworkError(method=GetMe(), message="offline")
        message.reply.side_effect = network_error
        process_beer.return_value = BeerCommandResult(
            outcome=BeerOutcome.FREE_SUCCESS,
            liters=1.5,
            total_liters=3.5,
        )

        with (
            patch("handlers.beer.asyncio.sleep", new_callable=AsyncMock) as sleep,
            self.assertRaises(TelegramNetworkError),
        ):
            await command_beer(message)

        self.assertEqual(message.reply.await_count, 5)
        self.assertEqual(sleep.await_args_list, [
            unittest.mock.call(1),
            unittest.mock.call(2),
            unittest.mock.call(4),
            unittest.mock.call(8),
        ])
        process_beer.assert_called_once()


if __name__ == "__main__":
    unittest.main()
