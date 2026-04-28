from unittest.mock import patch, MagicMock

from app.services.pdf_extractor import extract_text_from_pdf


def test_extract_text_from_pdf_bytes():
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "売上高 100億円\n営業利益 10億円"

    with patch("app.services.pdf_extractor.pdfplumber.open") as mock_open:
        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]
        mock_pdf.__enter__ = lambda s: mock_pdf
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_open.return_value = mock_pdf

        result = extract_text_from_pdf(b"fake-pdf-bytes")

    assert "売上高" in result
    assert "営業利益" in result


def test_extract_text_empty_pdf():
    with patch("app.services.pdf_extractor.pdfplumber.open") as mock_open:
        mock_pdf = MagicMock()
        mock_pdf.pages = []
        mock_pdf.__enter__ = lambda s: mock_pdf
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_open.return_value = mock_pdf

        result = extract_text_from_pdf(b"fake-pdf-bytes")

    assert result == ""
