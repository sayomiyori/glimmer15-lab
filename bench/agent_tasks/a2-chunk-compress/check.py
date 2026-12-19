import sys, traceback
sys.path.insert(0, ".")
try:
    from solution import chunk, compress_ranges
except Exception:
    traceback.print_exc()
    sys.exit(1)
assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]], chunk([1, 2, 3, 4, 5], 2)
assert chunk([], 3) == [], "empty chunk"
try:
    chunk([1], 0)
except ValueError:
    pass
else:
    raise AssertionError("chunk with n=0 must raise ValueError")
assert compress_ranges([]) == "", compress_ranges([])
assert compress_ranges([4]) == "4", compress_ranges([4])
assert compress_ranges([1, 3]) == "1,3", compress_ranges([1, 3])
assert compress_ranges([7, 8]) == "7,8", compress_ranges([7, 8])
assert compress_ranges([1, 2, 3, 5, 7, 8]) == "1-3,5,7,8", compress_ranges([1, 2, 3, 5, 7, 8])
assert compress_ranges([1, 2, 3, 4]) == "1-4", compress_ranges([1, 2, 3, 4])
print("ok")
