"""Optional OCR via Tesseract (pytesseract). Availability is detected at runtime, never assumed."""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass

log = logging.getLogger(__name__)

OCR_HELP = (
    "This PDF has no text layer (it looks scanned). To enable OCR install Tesseract "
    "(macOS: `brew install tesseract`; Debian/Ubuntu: `sudo apt install tesseract-ocr`), "
    "set OCR_ENABLED=true (and TESSERACT_CMD if it is not on PATH) in .env, restart the backend and reprocess the document."
)


@dataclass
class OcrStatus:
    enabled: bool
    available: bool
    engine: str
    languages: str
    version: str | None = None
    error: str | None = None


class OcrEngine:
    def __init__(self, enabled: bool, languages: str = "eng", tesseract_cmd: str | None = None, dpi: int = 200):
        self.enabled = enabled
        self.languages = languages
        self.tesseract_cmd = tesseract_cmd
        self.dpi = dpi
        self._status: OcrStatus | None = None

    def status(self, refresh: bool = False) -> OcrStatus:
        if self._status is not None and not refresh:
            return self._status
        st = OcrStatus(enabled=self.enabled, available=False, engine="tesseract", languages=self.languages)
        try:
            import pytesseract

            cmd = self.tesseract_cmd or shutil.which("tesseract")
            if not cmd:
                raise RuntimeError("tesseract binary not found on PATH")
            pytesseract.pytesseract.tesseract_cmd = cmd
            st.version = str(pytesseract.get_tesseract_version())
            st.available = True
        except Exception as exc:  # noqa: BLE001 - any failure means "not available"
            st.error = str(exc)[:200]
        self._status = st
        return st

    @property
    def usable(self) -> bool:
        return self.enabled and self.status().available

    def ocr_page(self, page) -> str:
        """Render a PyMuPDF page and run Tesseract on it."""
        import pytesseract
        from PIL import Image

        pix = page.get_pixmap(dpi=self.dpi, alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        return pytesseract.image_to_string(img, lang=self.languages)
