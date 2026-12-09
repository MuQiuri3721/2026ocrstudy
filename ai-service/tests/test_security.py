import time
import unittest

from app.core.security import sign, verify


class SecurityTest(unittest.TestCase):
    def test_roundtrip(self):
        body = b'{"taskNo":"T1"}'
        timestamp = str(int(time.time()))
        self.assertTrue(verify(timestamp, body, sign(timestamp, body)))

    def test_rejects_tampered_body(self):
        body = b'{"taskNo":"T1"}'
        timestamp = str(int(time.time()))
        signature = sign(timestamp, body)
        self.assertFalse(verify(timestamp, body + b"x", signature))

    def test_rejects_expired_timestamp(self):
        body = b"{}"
        old = str(int(time.time()) - 1000)
        self.assertFalse(verify(old, body, sign(old, body)))

    def test_accepts_custom_secret(self):
        body = b"{}"
        timestamp = str(int(time.time()))
        self.assertTrue(verify(timestamp, body, sign(timestamp, body, "another-secret"), "another-secret"))


if __name__ == "__main__":
    unittest.main()
