import sys, traceback
sys.path.insert(0, ".")
try:
    from solution import merge_intervals as f
except Exception:
    traceback.print_exc()
    sys.exit(1)
cases = [
    ([[1, 3], [2, 6], [8, 10], [15, 18]], [[1, 6], [8, 10], [15, 18]]),
    ([], []),
    ([[1, 4], [4, 5]], [[1, 5]]),
    ([[5, 7], [1, 2]], [[1, 2], [5, 7]]),
    ([[1, 10], [2, 3]], [[1, 10]]),
    ([[1, 2], [3, 4]], [[1, 2], [3, 4]]),
]
for arg, want in cases:
    got = f(arg)
    assert got == want, "%r -> %r, want %r" % (arg, got, want)
src = [[3, 4], [1, 2]]
f(src)
assert src == [[3, 4], [1, 2]], "input list was mutated"
print("ok")
