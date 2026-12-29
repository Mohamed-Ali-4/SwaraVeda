"""Copy the screenshots the commercial uses into assets/ (JPEG) and cut out the logo.

usage: python prepare_assets.py DESKTOP_SHOTS PHONE_SHOTS
DESKTOP_SHOTS come from docs/video/capture.js, PHONE_SHOTS from capture_phone.js.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

desk, phone = Path(sys.argv[1]), Path(sys.argv[2])
out = Path(__file__).resolve().parent / "assets"
out.mkdir(exist_ok=True)

for name in ("home", "new3", "rec_play", "review", "shelf1", "shelf2", "shelf3", "search"):
    Image.open(desk / f"{name}.png").convert("RGB").resize((2560, 1440), Image.LANCZOS).save(out / f"d_{name}.jpg", quality=92)
for name in ("m_new1", "m_rec2", "m_review", "m_home", "m_shelf"):
    Image.open(phone / f"{name}.png").convert("RGB").save(out / f"{name}.jpg", quality=92)

# The logo in its own colours (one frame of the sign-in page's cycling logo), keyed out of the page.
src = Image.open(desk / "login_13.png").convert("RGB").crop((330, 170, 980, 560))
a = np.asarray(src).astype(np.float32)
alpha = np.clip((a.max(2) - a.min(2) - 28) * 255 / 45, 0, 255).astype(np.uint8)
logo = src.convert("RGBA")
logo.putalpha(Image.fromarray(alpha))
logo.save(out / "logo.png")
print("assets in", out)
