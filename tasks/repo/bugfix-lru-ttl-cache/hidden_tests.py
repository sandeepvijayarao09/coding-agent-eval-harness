from cache import TTLCache
from clock import FakeClock


def test_expires_exactly_at_ttl():
    clk = FakeClock()
    c = TTLCache(4, ttl=10, clock=clk)
    c.set("a", 1)
    clk.advance(9.5)
    assert c.get("a") == 1
    clk.advance(0.5)
    assert c.get("a") is None
    assert c.get("a", "dflt") == "dflt"


def test_get_does_not_extend_ttl():
    clk = FakeClock()
    c = TTLCache(4, ttl=10, clock=clk)
    c.set("a", 1)
    clk.advance(6)
    assert c.get("a") == 1
    clk.advance(4)
    assert "a" not in c


def test_update_in_full_cache_does_not_evict():
    c = TTLCache(2, ttl=100, clock=FakeClock())
    c.set("a", 1)
    c.set("b", 2)
    c.set("b", 20)
    assert c.get("a") == 1
    assert c.get("b") == 20
    assert len(c) == 2


def test_update_resets_ttl_and_recency():
    clk = FakeClock()
    c = TTLCache(2, ttl=10, clock=clk)
    c.set("a", 1)
    c.set("b", 2)
    clk.advance(8)
    c.set("a", 11)
    clk.advance(5)  # b expired (13 >= 10), a alive (5 < 10)
    assert c.get("a") == 11
    assert c.get("b") is None
    c2 = TTLCache(2, ttl=100, clock=FakeClock())
    c2.set("x", 1)
    c2.set("y", 2)
    c2.set("x", 3)
    c2.set("z", 4)  # y is now LRU
    assert "y" not in c2 and "x" in c2 and "z" in c2


def test_expired_purged_before_lru_eviction():
    clk = FakeClock()
    c = TTLCache(2, ttl=10, clock=clk)
    c.set("a", 1)      # t=0
    clk.advance(1)
    c.set("b", 2)      # t=1
    clk.advance(1)
    assert c.get("a") == 1   # a becomes MRU, b is LRU
    clk.advance(8)     # t=10: a expired, b alive
    c.set("c", 3)
    assert c.get("b") == 2
    assert c.get("c") == 3
    assert c.get("a") is None


def test_len_counts_live_entries_only():
    clk = FakeClock()
    c = TTLCache(5, ttl=10, clock=clk)
    c.set("a", 1)
    clk.advance(5)
    c.set("b", 2)
    assert len(c) == 2
    clk.advance(5)
    assert len(c) == 1


def test_contains_does_not_change_recency():
    c = TTLCache(2, ttl=100, clock=FakeClock())
    c.set("a", 1)
    c.set("b", 2)
    assert "a" in c
    c.set("c", 3)
    assert "a" not in c
    assert "b" in c and "c" in c


def test_invalid_arguments():
    for cap, ttl in [(0, 1), (-1, 1), (1, 0), (1, -5)]:
        try:
            TTLCache(cap, ttl)
        except ValueError:
            pass
        else:
            raise AssertionError((cap, ttl))


def test_capacity_one():
    c = TTLCache(1, ttl=100, clock=FakeClock())
    c.set("a", 1)
    c.set("a", 2)
    assert c.get("a") == 2
    c.set("b", 3)
    assert c.get("a") is None and c.get("b") == 3
