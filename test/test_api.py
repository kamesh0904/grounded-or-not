import unittest

from app import app
from test.test_documents import make_docx, make_pdf


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_end_to_end_upload_and_check(self):
        text = "A receipt is required for repairs."
        for ext, content in [
            ("txt", text.encode()),
            ("pdf", make_pdf(text)),
            ("docx", make_docx(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>")),
        ]:
            with self.subTest(ext=ext):
                response = self.client.post("/api/extract?name=file." + ext,
                                            data=content, content_type="application/octet-stream")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["text"], text)
                checked = self.client.post("/api/check", json={
                    "reference": response.json["text"], "answer": "You need a receipt for repairs."
                })
                self.assertEqual(checked.json["results"][0]["verdict"], "supported")
                self.assertEqual(checked.headers["Cache-Control"], "no-store")

    def test_errors_and_private_files(self):
        for path in ["/.git/config", "/app.py", "/checker.mjs", "/.models/model.onnx"]:
            self.assertEqual(self.client.get(path).status_code, 404)
        for data in [[], {}, {"reference": "Policy", "answer": " "}, {"reference": ["text"], "answer": "text"}]:
            response = self.client.post("/api/check", json=data)
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.json)
        self.assertEqual(self.client.post("/api/extract?name=x.pdf", data=b"broken",
                                          content_type="application/octet-stream").status_code, 400)
