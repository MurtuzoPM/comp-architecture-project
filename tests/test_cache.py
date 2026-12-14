import unittest

from analysis.cache import Cache, simulate


class TestCache(unittest.TestCase):
    def test_spatial_locality_in_one_block(self):
        c = simulate([0, 1, 2, 3], size=16, block_size=4, ways=1)
        self.assertEqual((c.hits, c.misses), (3, 1))

    def test_direct_mapped_conflict(self):
        # Addresses 0 and 16 land in the same set of this direct-mapped cache.
        c = simulate([0, 16, 0, 16], size=16, block_size=4, ways=1)
        self.assertEqual(c.misses, 4)

    def test_two_way_removes_conflict(self):
        c = simulate([0, 16, 0, 16], size=16, block_size=4, ways=2)
        self.assertEqual(c.misses, 2)

    def test_lru_evicts_least_recent(self):
        c = Cache(size=8, block_size=4, ways=2)   # a single set with two lines
        for a in (0, 4, 0, 8):                    # 8 should evict 4, leaving 0
            c.access(a)
        self.assertTrue(c.access(0))
        self.assertFalse(c.access(4))

    def test_amat(self):
        c = simulate([0, 1, 2, 3], size=16, block_size=4, ways=1)
        self.assertAlmostEqual(c.amat(1, 20), 1 + 0.25 * 20)


if __name__ == "__main__":
    unittest.main()
