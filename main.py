import json
import argparse
from pathlib import Path

from config import (
    BASE_DIR,
    OPENWEATHER_API_KEY,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    DRY_RUN,
    validate_base_config
)
from weather_service import get_current_weather
from gemini_editor import edit_billboard_with_gemini
from telegram_service import send_photo


def load_billboards():
    file_path = BASE_DIR / "billboards.json"
    if not file_path.exists():
        raise FileNotFoundError("billboards.json not found")

    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def compose_caption(board: dict, weather: dict) -> str:
    return (
        f"📸 Photo report\n"
        f"🏢 Client: {board['client_name']}\n"
        f"🪧 Billboard: {board['board_name']}\n"
        f"📍 Address: {board['address']}\n"
        f"🌦 Weather: {weather['weather_description']}\n"
        f"🌡 Temperature: {weather['temperature']} °C\n"
        f"🕒 Local time: {weather['local_time']}\n"
        f"🌆 Time of day: {weather['time_of_day']}"
    )


def process_board(board: dict, skip_telegram: bool = False):
    if not board.get("active", True):
        print(f"Skipping inactive board: {board['board_name']}")
        return None

    print(f"\n--- Processing: {board['board_name']} ---")

    template_path = BASE_DIR / board["template_path"]
    banner_path = BASE_DIR / board["banner_path"]

    weather = get_current_weather(board["city"], OPENWEATHER_API_KEY)

    print("Weather loaded:")
    print(weather)

    output_path, model_text = edit_billboard_with_gemini(
        template_path=template_path,
        banner_path=banner_path,
        board_name=board["board_name"],
        client_name=board["client_name"],
        city=board["city"],
        address=board["address"],
        weather=weather
    )

    print(f"Image saved: {output_path}")

    if model_text:
        print("Gemini text response:")
        print(model_text)

    caption = compose_caption(board, weather)

    should_send = not DRY_RUN and not skip_telegram

    if should_send:
        if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
            raise ValueError("Telegram credentials are missing in .env")

        send_photo(
            bot_token=TELEGRAM_BOT_TOKEN,
            chat_id=TELEGRAM_CHAT_ID,
            image_path=str(output_path),
            caption=caption
        )
        print("Sent to Telegram")
    else:
        print("Telegram sending skipped (DRY_RUN=true or --skip-telegram used)")

    return output_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--board", help="Process only one board by exact board_name")
    parser.add_argument("--skip-telegram", action="store_true", help="Do not send to Telegram")
    args = parser.parse_args()

    validate_base_config()
    boards = load_billboards()

    if args.board:
        boards = [b for b in boards if b["board_name"] == args.board]
        if not boards:
            raise ValueError(f"No board found with name: {args.board}")

    results = []
    for board in boards:
        try:
            result = process_board(board, skip_telegram=args.skip_telegram)
            if result:
                results.append(result)
        except Exception as e:
            print(f"Error while processing {board.get('board_name', 'UNKNOWN')}: {e}")

    print("\n=== DONE ===")
    for item in results:
        print(item)


if __name__ == "__main__":
    main()