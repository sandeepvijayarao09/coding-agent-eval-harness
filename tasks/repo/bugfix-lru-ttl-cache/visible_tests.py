from cache import TTLCache
from clock import FakeClock


def test_get_marks_key_recently_used():
    c = TTLCache(2, ttl=100, clock=FakeClock())
    c.set("a", 1)
    c.set("b", 2)
    assert c.get("a") == 1
    c.set("c", 3)  # evicts b, the least recently used
    assert c.get("a") == 1
    assert c.get("b") is None
    assert c.get("c") == 3
