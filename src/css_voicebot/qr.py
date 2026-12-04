"""QR code for the demo URL: printed in the terminal and saved as a PNG for slides / a printed poster."""

from __future__ import annotations

from pathlib import Path


def make_qr(url: str, png: Path | None = None) -> None:
    import qrcode

    qr = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    qr.print_ascii(invert=True)
    if png:
        qr.make_image(fill_color="black", back_color="white").save(png)
        print(f"QR code saved to {png}")
