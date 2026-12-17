# codechi:test zut
"""codeteam v2 unit tests: dan.manifest.runtime.default_warm_s."""
import unittest



class WarmTests(unittest.TestCase):
    def test_warm_follows_cache_lifetime(self):
        from dan.manifest.runtime import default_warm_s
        self.assertEqual(default_warm_s("1h"), 3300)
        self.assertEqual(default_warm_s("5m"), 240)
