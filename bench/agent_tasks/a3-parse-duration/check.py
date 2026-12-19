import sys, traceback
sys.path.insert(0, ".")
try:
    from solution import parse_duration as f
except Exception:
    traceback.print_exc()
    sys.exit(1)
cases = {
    "90s": 90,
    "1h30m": 5400,
    "2d4h": 187200,
    "1w": 604800,
    "45": 45,
    "1h30m15s": 5415,
    "1d1h1m1s": 90061,
}
for text, want in cases.items():
    got = f(text)
    assert got == want, "%r -> %r, want %r" % (text, got, want)
for bad in ("", "abc", "1x", "1h1h", "h"):
    try:
        f(bad)
    except ValueError:
        continue
    raise AssertionError("%r must raise ValueError" % bad)
print("ok")
