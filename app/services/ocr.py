import fitz  # PyMuPDF


def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract all text from a PDF file.

    Args:
        file_path: Path to the PDF file.

    Returns:
        A single string containing all extracted text.
    """
    text = []

    with fitz.open(file_path) as pdf:
        for page in pdf:
            page_text = page.get_text("text")

            if page_text:
                text.append(page_text)

    return "\n".join(text).strip()


def render_first_page_png(file_path: str) -> bytes:
    """
    Renders the first page of a PDF as PNG, for scanned PDFs without a
    text layer that need to be read as an image.
    """
    with fitz.open(file_path) as pdf:
        pixmap = pdf[0].get_pixmap(dpi=150)
        return pixmap.tobytes("png")
