import io

import qrcode
from qrcode.image.svg import SvgPathImage

from app.core.config import get_settings


def report_url(qr_token: str) -> str:
    return f"{get_settings().public_base_url.rstrip('/')}/r/{qr_token}"


def qr_png(qr_token: str) -> bytes:
    img = qrcode.make(report_url(qr_token), box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def qr_svg(qr_token: str) -> bytes:
    img = qrcode.make(report_url(qr_token), image_factory=SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue()
