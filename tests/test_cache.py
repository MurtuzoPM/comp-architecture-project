"""Final cache checks. Run with: python -m unittest -v"""

import unittest

from analysis.cache import Cache, simulate


class TestCache(unittest.TestCase):
    def test_one_block_hits_the_bytes_that_follow(self):
        cache = simulate([0, 1, 2, 3], size=16, block_size=4, ways=1)
        self.assertEqual((cache.hits, cache.misses), (3, 1))

    def test_direct_mapped_cache_misses_on_a_conflict(self):
        cache = simulate([0, 16, 0, 16], size=16, block_size=4, ways=1)
        self.assertEqual(cache.misses, 4)

    def test_two_ways_keep_both_conflicting_blocks(self):
        cache = simulate([0, 16, 0, 16], size=16, block_size=4, ways=2)
        self.assertEqual(cache.misses, 2)

    def test_lru_drops_the_line_that_was_used_least_recently(self):
        cache = Cache(size=8, block_size=4, ways=2)
        for address in (0, 4, 0, 8):
            cache.access(address)
        self.assertTrue(cache.access(0))
        self.assertFalse(cache.access(4))

    def test_amat_uses_the_measured_miss_rate(self):
        cache = simulate([0, 1, 2, 3], size=16, block_size=4, ways=1)
        self.assertAlmostEqual(cache.amat(1, 20), 1 + 0.25 * 20)


if __name__ == "__main__":
    unittest.main()
