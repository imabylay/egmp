import asyncio
from telegram import Bot


async def send_photo_async(bot_token: str, chat_id: str, image_path: str, caption: str):
    bot = Bot(token=bot_token)
    with open(image_path, "rb") as photo:
        await bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=caption
        )


def send_photo(bot_token: str, chat_id: str, image_path: str, caption: str):
    asyncio.run(send_photo_async(bot_token, chat_id, image_path, caption))