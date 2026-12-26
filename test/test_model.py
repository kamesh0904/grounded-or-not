"""Exercise first-run downloads without contacting the model host."""
from contextlib import redirect_stderr
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import model


def response(body, status=200):
    stream = BytesIO(body)
    stream.status = status
    return stream


class DownloadTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cache = Path(directory.name)
        self.enterContext(patch.object(model, "CACHE", self.cache))
        files = {"sample": ("sample", 6, sha256(b"abcdef").hexdigest())}
        self.enterContext(patch.object(model, "FILES", files))
        self.fetch = self.enterContext(patch.object(model, "urlopen"))
        self.enterContext(redirect_stderr(StringIO()))

    def test_resume_and_reuse_verified_file(self):
        self.fetch.side_effect = [response(b"abc"), response(b"def", 206)]
        model.prepare()
        self.assertEqual(self.fetch.call_args.args[0].get_header("Range"), "bytes=3-")
        self.assertEqual((self.cache / "sample").read_bytes(), b"abcdef")
        model.prepare()
        self.assertEqual(self.fetch.call_count, 2)

    def test_restart_if_server_ignores_range(self):
        self.fetch.side_effect = [TimeoutError(), response(b"ab"), response(b"abcdef")]
        model.prepare()
        self.assertEqual((self.cache / "sample").read_bytes(), b"abcdef")

    def test_corrupt_files_never_enter_cache(self):
        self.fetch.side_effect = [response(b"badbad") for _ in range(3)]
        with self.assertRaisesRegex(ValueError, "Could not verify"):
            model.prepare()
        self.assertEqual(list(self.cache.iterdir()), [])
