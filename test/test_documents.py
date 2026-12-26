import unittest
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from documents import MAX_BYTES, MAX_CHARS, MAX_PAGES, MAX_XML_BYTES, extract_document


def make_pdf(text="", pages=1, password=None):
    writer = PdfWriter()
    for _ in range(pages):
        page = writer.add_blank_page(width=300, height=200)
    if text:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 80 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = stream
    if password:
        writer.encrypt(password)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def make_docx(body, prefix=""):
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
          <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
          <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
        </Types>""")
        archive.writestr("_rels/.rels", """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
          <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
        </Relationships>""")
        archive.writestr("word/document.xml", prefix + f"""
          <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:body>{body}</w:body>
          </w:document>""")
    return output.getvalue()


class DocumentTests(unittest.TestCase):
    def test_txt_utf8_bom_and_windows_line_endings(self):
        data = "Fee £5.\r\nNo returns.".encode("utf-8-sig")
        self.assertEqual(extract_document("terms.TXT", data), "Fee £5.\nNo returns.")

    def test_pdf_selectable_text(self):
        self.assertEqual(extract_document("terms.pdf", make_pdf("Repairs cost $20.")), "Repairs cost $20.")

    def test_pdf_limits(self):
        for pdf, message in [(make_pdf(), "selectable"), (make_pdf(password="test"), "password"),
                             (make_pdf(pages=MAX_PAGES + 1), "pages")]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                extract_document("terms.pdf", pdf)

    def test_docx_runs_and_table_cells(self):
        data = make_docx("""
          <w:p><w:r><w:t>Refu</w:t></w:r><w:r><w:t>nds take 5 days.</w:t></w:r></w:p>
          <w:tbl><w:tr><w:tc><w:p><w:r><w:t>Delivery</w:t><w:tab/><w:t>is free.</w:t></w:r></w:p></w:tc></w:tr></w:tbl>""")
        self.assertEqual(extract_document("terms.docx", data), "Refunds take 5 days.\nDelivery is free.")

    def test_docx_rejects_large_xml_and_doctype(self):
        with self.assertRaisesRegex(ValueError, "too large"):
            extract_document("terms.docx", make_docx(" " * MAX_XML_BYTES))
        with self.assertRaisesRegex(ValueError, "declaration"):
            extract_document("terms.docx", make_docx("", "<!DOCTYPE document>"))

    def test_rejects_unsupported_empty_malformed_and_oversized_files(self):
        for name, data in [("x.doc", b"text"), ("x.docx", b"invalid"), ("x.pdf", b"invalid"),
                           ("x.txt", b"\xff"), ("x.txt", b"\x00"), ("x.txt", b"   "),
                           ("x.txt", b"x" * (MAX_CHARS + 1)), ("x.txt", b" " * (MAX_BYTES + 1))]:
            with self.subTest(name=name, size=len(data)), self.assertRaises(ValueError):
                extract_document(name, data)
