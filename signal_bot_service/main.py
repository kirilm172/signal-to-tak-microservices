import asyncio
import logging
import os
import re

from redis.asyncio import Redis, RedisError
from signalbot import Command, Context, SignalBot


class SendCOTCommand(Command):
    """Command to send a COT event based on a message containing
    lat, lon, and uid."""

    def __init__(self) -> None:
        redis_host = os.getenv('REDIS_HOST', 'redis')
        redis_port = int(os.getenv('REDIS_PORT', 6379))
        self.redis_client = Redis(host=redis_host, port=redis_port)
        # Regex to match messages like: "-34.056 117.195 My Unit"
        self.regex = re.compile(
            r'^\s*([-]?\d{1,2}\.\d+)\s+([-]?\d{1,3}\.\d+)\s+(.+?)\s*$'
        )

    async def handle(self, c: Context) -> None:
        # Parse the message for lat, lon, and uid
        match = self.regex.match(c.message.text)
        if not match:
            # If the message doesn't match the expected format, ignore it
            return

        # Extract lat, lon, and uid from the message
        lat = float(match.group(1))
        lon = float(match.group(2))
        uid = match.group(3).strip()

        try:
            # Put the COT event into the pytak transmission queue
            event_data = f'{lat}|{lon}|{uid}'
            await self.redis_client.rpush('q:cot_events', event_data)
            # Notify the user that the COT event was accepted
            await c.react('👍')
        except RedisError:
            # Handle the case where the transmission queue is full and
            # notify the user
            await c.react('❌')


def main() -> None:
    signal_bot = SignalBot(
        {
            'signal_service': 'signal-cli:8080',
            'phone_number': os.environ['SIGNAL_PHONE_NUMBER'],
            'storage': {'type': 'in-memory'},
        }
    )
    signal_bot.register(SendCOTCommand())
    signal_bot.start()


if __name__ == '__main__':
    main()
