import unittest

from cache import TTLCache


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.cache = TTLCache(10, self.clock)

    def test_expires_at_boundary(self):
        self.cache.set("k", "v")
        self.clock.now = 10
        self.assertIsNone(self.cache.get("k"))

    def test_get_refreshes(self):
        self.cache.set("k", "v")
        self.clock.now = 8
        self.assertEqual(self.cache.get("k"), "v")
        self.clock.now = 15
        self.assertEqual(self.cache.get("k"), "v")


if __name__ == "__main__":
    unittest.main()
