"""A small cache simulator (week 3, step 4).

    address  =  | tag | set index | block offset |

* size, block size and number of ways are in bytes / blocks
* ways = 1 is direct-mapped; ways = number of blocks is fully associative
* replacement: LRU (least recently used)
* reads and writes are treated the same (write-allocate)
"""


class Cache:
    def __init__(self, size, block_size, ways):
        if size % (block_size * ways):
            raise ValueError("size must be a multiple of block_size * ways")
        self.size = size
        self.block_size = block_size
        self.ways = ways
        self.num_sets = size // (block_size * ways)
        # each set is a list of tags, most recently used LAST
        self.sets = [[] for _ in range(self.num_sets)]
        self.hits = 0
        self.misses = 0

    def access(self, address):
        block = address // self.block_size        # drop the block offset
        index = block % self.num_sets             # which set
        tag = block // self.num_sets              # the rest identifies the block
        lines = self.sets[index]

        if tag in lines:                          # HIT
            self.hits += 1
            lines.remove(tag)
            lines.append(tag)                     # now most recently used
            return True

        self.misses += 1                          # MISS: bring the block in
        if len(lines) == self.ways:
            lines.pop(0)                          # evict least recently used
        lines.append(tag)
        return False

    @property
    def accesses(self):
        return self.hits + self.misses

    @property
    def miss_rate(self):
        return self.misses / self.accesses if self.accesses else 0.0

    def amat(self, hit_time, miss_penalty):
        return hit_time + self.miss_rate * miss_penalty


def simulate(trace, size, block_size, ways):
    """Run a whole trace (addresses with the kind in bits 12-13) through a cache."""
    cache = Cache(size, block_size, ways)
    access = cache.access
    for entry in trace:
        access(entry & 0xFFF)
    return cache
