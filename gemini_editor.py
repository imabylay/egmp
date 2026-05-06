import mimetypes
import re
from pathlib import Path
from datetime import datetime

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, OUTPUT_DIR


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9а-яё]+", "_", text, flags=re.IGNORECASE)
    text = re.sub(r"_+", "_", text)
    return text.strip("_")


def guess_mime_type(file_path: Path) -> str:
    mime_type, _ = mimetypes.guess_type(str(file_path))
    return mime_type or "image/jpeg"


def build_prompt(board_name: str, client_name: str, city: str, address: str, weather: dict) -> str:
    return f"""
You are editing a PHOTOREALISTIC street photo.

Reference images:
- Image A: a real street photo with a billboard covered by a GREEN SCREEN.
- Image B: the client advertisement banner that must be inserted into the billboard.

TASK:
1. Detect the green screen area on the billboard in Image A.
2. Replace that green screen area with the advertisement from Image B.
3. Preserve the correct perspective, scale, angle, and geometry of the billboard.
4. Make the inserted ad look like a real printed billboard surface.
5. Update the surrounding environment so the whole image looks like it was photographed today.

BILLBOARD INFO:
- Billboard: {board_name}
- Client: {client_name}
- City: {city}
- Address: {address}

TODAY CONDITIONS:
- Weather: {weather['weather_main']} ({weather['weather_description']})
- Temperature: {weather['temperature']} °C
- Local time: {weather['local_time']}
- Time of day: {weather['time_of_day']}
- Cloud cover: {weather['clouds']}%
- Wind speed: {weather['wind_speed']} m/s

ENVIRONMENT EDIT RULES:
- Change sky, lighting, and atmosphere to match today's weather and time.
- If rainy: make the road and surfaces slightly wet and reflective.
- If cloudy: use softer, cooler, more diffused light.
- If sunny: use brighter light and realistic shadows.
- If evening or night: darken the scene and add realistic street lighting.
- Replace visible cars with random realistic vehicles so the scene feels current and varied.
- Preserve the original street, buildings, billboard position, and camera angle.
- Do not distort the billboard or the banner content.
- Do not add watermarks or extra text overlays.
- Output exactly one final photorealistic image.

IMPORTANT:
The final image must look like a believable real photo of this billboard on this day.
"""


def edit_billboard_with_gemini(
    template_path: Path,
    banner_path: Path,
    board_name: str,
    client_name: str,
    city: str,
    address: str,
    weather: dict
):
    client = genai.Client(api_key=GEMINI_API_KEY)
    model = "gemini-3.1-flash-image-preview"

    if not template_path.exists():
        raise FileNotFoundError(f"Template not found: {template_path}")

    if not banner_path.exists():
        raise FileNotFoundError(f"Banner not found: {banner_path}")

    prompt = build_prompt(board_name, client_name, city, address, weather)

    with open(template_path, "rb") as f:
        template_bytes = f.read()

    with open(banner_path, "rb") as f:
        banner_bytes = f.read()

    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=prompt),
                types.Part.from_bytes(
                    data=template_bytes,
                    mime_type=guess_mime_type(template_path)
                ),
                types.Part.from_bytes(
                    data=banner_bytes,
                    mime_type=guess_mime_type(banner_path)
                ),
            ],
        )
    ]

    config = types.GenerateContentConfig(
        response_modalities=["IMAGE", "TEXT"]
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = slugify(board_name)
    saved_output_path = None
    model_text_parts = []

    for chunk in client.models.generate_content_stream(
        model=model,
        contents=contents,
        config=config,
    ):
        parts = getattr(chunk, "parts", None)
        if not parts:
            if getattr(chunk, "text", None):
                model_text_parts.append(chunk.text)
            continue

        for part in parts:
            inline_data = getattr(part, "inline_data", None)
            if inline_data and getattr(inline_data, "data", None):
                ext = mimetypes.guess_extension(inline_data.mime_type) or ".png"
                saved_output_path = OUTPUT_DIR / f"{slug}_{timestamp}{ext}"
                with open(saved_output_path, "wb") as out:
                    out.write(inline_data.data)

            elif getattr(part, "text", None):
                model_text_parts.append(part.text)

    if not saved_output_path:
        raise RuntimeError("Gemini did not return an image.")

    return saved_output_path, "\n".join(model_text_parts).strip()