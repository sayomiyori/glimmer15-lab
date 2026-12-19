import sys, traceback
sys.path.insert(0, ".")
try:
    from cache import TTLCache
except Exception:
    traceback.print_exc()
    sys.exit(1)

class Clock:
    def __init__(self):
        self.now = 0.0
    def __call__(self):
        return self.now

clock = Clock()
cache = TTLCache(10, clock)
assert cache.get("missing") is None, "missing key must be None"
cache.set("k", "v")
assert cache.get("k") == "v", "fresh value"
clock.now = 9.9
assert cache.get("k") == "v", "not expired yet"
clock.now = 19.9
assert cache.get("k") == "v", "get must refresh the ttl"
clock.now = 29.9
assert cache.get("k") is None, "expires at age >= ttl"
assert cache.size() == 0, cache.size()
cache.set("a", 1)
clock.now = 40
assert cache.get("a") is None, "boundary expiry"
print("ok")
