"""Synthetic national-ID numbers and synthetic ID-card images for testing the OCR pipeline.

Cards carry a 'SYNTHETIC SAMPLE' watermark. No real person's data is used or needed.
"""
import io
import random
from datetime import date, timedelta
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import GOVERNORATES, SEED

_FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _load_font(path: str, size: int):
    for candidate in (path, "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_synthetic_id(rng: random.Random = None, gender: str = None, gov: str = None, dob: date = None) -> str:
    rng = rng or random.Random()
    dob = dob or date(1960, 1, 1) + timedelta(days=rng.randint(0, 365 * 42))      # age ~ 18-65 in 2026
    gov = gov or rng.choice(list(GOVERNORATES))
    gender = gender or rng.choice(["male", "female"])
    serial3 = rng.randint(0, 999)
    g_digit = rng.choice([1, 3, 5, 7, 9] if gender == "male" else [0, 2, 4, 6, 8])
    century = "2" if dob.year < 2000 else "3"
    return f"{century}{dob.year % 100:02d}{dob.month:02d}{dob.day:02d}{gov}{serial3:03d}{g_digit}{rng.randint(0, 9)}"


def render_id_card(national_id: str, rng: random.Random = None, distort: bool = True, spaced: bool = False) -> bytes:
    """Return JPEG bytes of a fake ID-like card showing the number (Latin digits)."""
    rng = rng or random.Random()
    W, H = 900, 560
    img = Image.new("RGB", (W, H), (235, 238, 228))
    d = ImageDraw.Draw(img)
    d.rectangle([10, 10, W - 10, H - 10], outline=(60, 80, 120), width=4)
    d.rectangle([10, 10, W - 10, 90], fill=(70, 100, 150))
    d.text((30, 30), "SYNTHETIC SAMPLE - NOT A REAL ID", font=_load_font(_FONT_BOLD, 34), fill=(255, 255, 255))
    d.rectangle([40, 130, 260, 380], fill=(190, 190, 200))                                   # photo placeholder
    f = _load_font(_FONT, 28)
    d.text((300, 140), "Name: TEST PERSON " + str(rng.randint(1, 999)), font=f, fill=(30, 30, 30))
    d.text((300, 190), "Address: 12 Example St.", font=f, fill=(30, 30, 30))
    d.text((300, 240), "Job: Craftsman", font=f, fill=(30, 30, 30))
    num = " ".join(national_id) if spaced else national_id
    d.text((60 if spaced else 120, 440), num, font=_load_font(_FONT_BOLD, 54 if not spaced else 40), fill=(10, 10, 10))
    if distort:
        img = img.rotate(rng.uniform(-4, 4), expand=True, fillcolor=(200, 200, 200), resample=Image.BICUBIC)
        if rng.random() < .7:
            img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 1.4)))
        arr = np.asarray(img).astype(np.float32)
        arr = arr * rng.uniform(.75, 1.15) + rng.uniform(-25, 15)
        arr += np.random.default_rng(rng.randint(0, 10**6)).normal(0, rng.uniform(3, 14), arr.shape)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=rng.randint(55, 90))
    return buf.getvalue()
