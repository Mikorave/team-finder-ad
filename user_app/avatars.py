from io import BytesIO
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

AVATAR_SIZE = 256
AVATAR_FONT_SIZE = 140


def create_avatar(name):
    image = Image.new("RGB", (AVATAR_SIZE, AVATAR_SIZE), "#dce5ee")
    font_path = settings.BASE_DIR / "static/fonts/Neue_Haas_Grotesk_Display_Pro_75_Bold.otf"
    font = ImageFont.truetype(str(font_path), AVATAR_FONT_SIZE)
    draw = ImageDraw.Draw(image)
    center = AVATAR_SIZE // 2
    draw.text(
        (center, center), name.strip()[:1].upper() or "?", font=font, fill="#334155", anchor="mm"
    )
    output = BytesIO()
    image.save(output, format="PNG")
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.png")
