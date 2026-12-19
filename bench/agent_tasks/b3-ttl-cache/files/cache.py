class TTLCache:
    def __init__(self, ttl, clock):
        self.ttl = ttl
        self.clock = clock
        self.data = {}

    def set(self, key, value):
        self.data[key] = [value, self.clock()]
        return value

    def get(self, key):
        if key not in self.data:
            return None
        value, stamp = self.data[key]
        if self.clock() - stamp > self.ttl:
            del self.data[key]
            return None
        return value

    def size(self):
        return len(self.data)
