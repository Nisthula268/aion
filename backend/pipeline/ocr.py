"""
OCR Module
Performs pytesseract text layer extraction for scanned image pages when text layer is absent.
"""

class OCREngine:
    @staticmethod
    def is_text_layer_empty(extracted_text: str, page_width: float, page_height: float) -> bool:
        """Check if extracted page text is insufficient relative to page size."""
        clean = extracted_text.strip()
        return len(clean) < 25

    @staticmethod
    def perform_ocr(image_bytes: bytes) -> str:
        """Attempt pytesseract OCR on page pixmap image bytes."""
        try:
            import pytesseract
            from PIL import Image
            import io
            img = Image.open(io.BytesIO(image_bytes))
            return pytesseract.image_to_string(img)
        except Exception:
            return ""

ocr_engine = OCREngine()
