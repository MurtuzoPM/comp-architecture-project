"""Cache model used by the week-3 sweep.

    address  =  | tag | set index | block offset |

* size, block size and ways are in bytes and lines
* ways = 1 is direct-mapped; ways = block count is fully associative
* replacement is LRU (least recently used leaves first)
* loads and stores both allocate a line
"""


class Cache:
    def __init__(self, size, block_size, ways):
        if size % (block_size * ways):
            raise ValueError("size must be a multiple of block_size * ways")
        self.size = size
        self.block_size = block_size
        self.ways = ways
        self.num_sets = size // (block_size * ways)
        # Each set lists tags from oldest to newest.
        self.sets = [[] for _ in range(self.num_sets)]
        self.hits = 0
        self.misses = 0

    def access(self, address):
        block_id = address // self.block_size
        set_index = block_id % self.num_sets
        tag = block_id // self.num_sets
        lines = self.sets[set_index]

        if tag in lines:
            self.hits += 1
            lines.remove(tag)
            lines.append(tag)
            return True

        self.misses += 1
        if len(lines) == self.ways:
            lines.pop(0)
        lines.append(tag)
        return False

    @property
    def accesses(self):
        return self.hits + self.misses

    @property
    def miss_rate(self):
        if not self.accesses:
            return 0.0
        return self.misses / self.accesses

    def amat(self, hit_time, miss_penalty):
        return hit_time + self.miss_rate * miss_penalty


def simulate(trace, size, block_size, ways):
    """Replay a trace. Bits 12-13 hold the access kind; the address is the rest."""
    cache = Cache(size, block_size, ways)
    touch = cache.access
    for entry in trace:
        touch(entry & 0xFFF)
    return cache
