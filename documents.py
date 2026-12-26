"""Read a policy into plain text without saving uploads or opening links."""

from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 50_000
MAX_PAGES = 100
MAX_XML_BYTES = 4 * 1024 * 1024


class _DocumentError(ValueError):
    """Only messages raised here should reach the user."""


def _pdf(data):
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data), strict=True)
    if reader.is_encrypted:
        raise _DocumentError("Please upload a PDF without password protection.")
    if len(reader.pages) > MAX_PAGES:
        raise _DocumentError(f"Choose a PDF with at most {MAX_PAGES} pages.")
    pages = []
    length = 0
    for page in reader.pages:
        text = page.extract_text().strip()
        length += len(text)
        if length > MAX_CHARS:
            raise _DocumentError("Choose a document with at most 50,000 characters.")
        if text:
            pages.append(text)
    if not pages:
        raise _DocumentError("No selectable text found. Use OCR on scanned PDFs or paste the text.")
    return "\n".join(pages)


class _WordText:
    """Collect text in document order, including runs inside table cells."""

    def __init__(self):
        self.output = []
        self.namespace = None
        self.reading = False

    def doctype(self, name, pubid, system):
        raise _DocumentError("DOCX files with a document type declaration are unsupported.")

    def start(self, tag, attrs):
        namespace, _, name = tag.rpartition("}")
        if self.namespace is None:
            if name != "document" or not namespace:
                raise _DocumentError("Invalid Word document.")
            self.namespace = namespace
        self.reading = namespace == self.namespace and name == "t"
        if namespace == self.namespace and name in {"tab", "br", "cr"}:
            self.output.append(" ")

    def data(self, text):
        if self.reading:
            self.output.append(text)

    def end(self, tag):
        self.reading = False
        if tag == self.namespace + "}p":
            self.output.append("\n")

    def close(self):
        return "".join(self.output)


def _docx(data):
    # Only read the body. Never unpack the archive, media or external relationships.
    with ZipFile(BytesIO(data)) as archive:
        info = archive.getinfo("word/document.xml")
        if info.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
            raise _DocumentError("Unsupported Word compression. Save as a new DOCX.")
        if info.file_size > MAX_XML_BYTES:
            raise _DocumentError("The uncompressed Word document is too large.")
        with archive.open(info) as body:
            parser = ET.XMLParser(target=_WordText())
            return ET.fromstring(body.read(MAX_XML_BYTES + 1), parser=parser)


def extract_document(filename: str, data: bytes) -> str:
    """Extract a UTF-8 text file, selectable PDF or DOCX. Never truncate a policy."""
    if len(data) > MAX_BYTES:
        raise ValueError("Choose a file no larger than 5 MiB.")
    extension = Path(filename).suffix.lower()
    try:
        if extension == ".txt":
            text = data.decode("utf-8-sig")
            if "\x00" in text:
                raise _DocumentError("Save the text file as UTF-8.")
        elif extension == ".pdf":
            text = _pdf(data)
        elif extension == ".docx":
            text = _docx(data)
        else:
            raise _DocumentError("Choose a PDF, DOCX or UTF-8 TXT file.")
    except _DocumentError:
        raise
    except UnicodeDecodeError as exc:
        raise ValueError("Save the document as UTF-8 text and try again.") from exc
    except Exception as exc:
        # PDF, ZIP and XML parsers can each fail with several exception types.
        raise ValueError("Could not read this document. Check the file or paste its text.") from exc

    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("The document contains no readable text.")
    if len(text) > MAX_CHARS:
        raise ValueError("Choose a document with at most 50,000 characters.")
    return text
