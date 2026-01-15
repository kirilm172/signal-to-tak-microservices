import asyncio
import logging
import os
from configparser import ConfigParser

import pytak
from pytak.classes import SimpleCOTEvent
from redis.asyncio import Redis


class RedisQueueConsumer(pytak.QueueWorker):
    def __init__(self, *args, **kwargs) -> None:
        redis_host = os.getenv('REDIS_HOST', 'localhost')
        redis_port = int(os.getenv('REDIS_PORT', 5555))
        self.redis_client = Redis(
            host=redis_host, port=redis_port, decode_responses=True
        )
        super().__init__(*args, **kwargs)

    async def handle_data(self, data: str):
        # Handle pre-CoT data, serialize to CoT Event, then puts on queue.
        try:
            lat, lon, uid = data.split('|', 2)
            cot_message = SimpleCOTEvent(
                lat=float(lat),
                lon=float(lon),
                uid=uid,
                stale=60,  # seconds until stale
                cot_type='a-h-G-E-V-A-T',
            )
            await self.put_queue(cot_message.to_bytes())
        except ValueError as e:
            logging.error(f"Error handling data '{data}': {e}")

    async def run(self):
        """Run the loop for processing or generating pre-CoT data."""
        while True:
            # Wait for data from Redis queue
            _, event_data = await self.redis_client.brpop('q:cot_events')
            await self.handle_data(event_data)


async def main():
    config = ConfigParser()
    config['mycottool'] = {'COT_URL': os.environ['TAK_COT_URL']}
    config = config['mycottool']
    clitool = pytak.CLITool(config)
    await clitool.setup()
    clitool.add_task(RedisQueueConsumer(clitool.tx_queue, config))
    await clitool.run()


if __name__ == '__main__':
    asyncio.run(main())
