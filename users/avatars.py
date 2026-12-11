from io import BytesIO
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont


AVATAR_SIZE = 128
BACKGROUND_COLORS = ("#4c6272", "#526555", "#795a67", "#655c85", "#78604f")


def generate_avatar(name):
    initial = name[0].upper()[:1]
    font_path = (
        Path(settings.BASE_DIR) / "static/fonts/Neue_Haas_Grotesk_Display_Pro_75_Bold.otf"
    )
    font = ImageFont.truetype(font_path, 64)
    color = BACKGROUND_COLORS[ord(initial) % len(BACKGROUND_COLORS)]
    image = Image.new("RGB", (AVATAR_SIZE, AVATAR_SIZE), color)
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = draw.textbbox((0, 0), initial, font=font)
    position = ((AVATAR_SIZE - left - right) / 2, (AVATAR_SIZE - top - bottom) / 2)
    draw.text(position, initial, font=font, fill="white")

    output = BytesIO()
    image.save(output, format="PNG")
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.png")
