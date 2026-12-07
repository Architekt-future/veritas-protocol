import json
import unittest

from validate import validate


class RequestTest(unittest.TestCase):
    def setUp(self):
        self.base = dict(schema=1, experiment="revocation-depth-v2", mode="dry-run", request_id="smoke")

    def test_valid(self):
        self.assertEqual(validate(json.dumps(self.base).encode()), "smoke")

    def test_closed(self):
        for change in (
            dict(mode="live"), dict(experiment="other"), dict(schema=True),
            dict(command="echo"), dict(request_id="bad\n"), dict(request_id="../a"),
            dict(request_id="x" * 49), dict(request_id=1), dict(ref="main"),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(json.dumps(self.base | change).encode())

    def test_size_and_duplicates(self):
        for raw in (b" " * 1025, b'{"a":1,"a":2}', b'[]', b'\xff'):
            with self.subTest(raw=raw[:12]), self.assertRaises(ValueError):
                validate(raw)
