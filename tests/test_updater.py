import json
import unittest
from io import BytesIO

from core import updater


class Response(BytesIO):
    def __init__(self, payload, url):
        super().__init__(json.dumps(payload).encode())
        self.url = url

    def geturl(self):
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class UpdateTest(unittest.TestCase):
    def test_version_order(self):
        self.assertTrue(updater.newer("1.2.0", "1.0.0"))
        self.assertFalse(updater.newer("v1.0.0", "1.0.0"))
        self.assertFalse(updater.newer("0.9.0", "1.0.0"))

    def test_empty_repository_skips_the_check(self):
        original = updater.RELEASE.read_text(encoding="utf-8")
        try:
            updater.RELEASE.write_text('{"version":"1.0.0","repository":""}', encoding="utf-8")
            self.assertIsNone(updater.latest(lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("rete"))))
        finally:
            updater.RELEASE.write_text(original, encoding="utf-8")

    def test_latest_reports_only_a_newer_release(self):
        original = updater.RELEASE.read_text(encoding="utf-8")
        payload = {"tag_name": "v1.1.0", "body": "Correzioni", "zipball_url": "https://api.github.com/repos/a/b/zipball/v1.1.0", "assets": []}

        def opener(request, timeout):
            return Response(payload, "https://api.github.com/repos/a/b/releases/latest")

        try:
            updater.RELEASE.write_text('{"version":"1.0.0","repository":"Andrea/desktop-pet"}', encoding="utf-8")
            info = updater.latest(opener)
            self.assertEqual(info["version"], "1.1.0")
            updater.RELEASE.write_text('{"version":"1.1.0","repository":"Andrea/desktop-pet"}', encoding="utf-8")
            self.assertIsNone(updater.latest(opener))
        finally:
            updater.RELEASE.write_text(original, encoding="utf-8")

if __name__ == "__main__":
    unittest.main()
