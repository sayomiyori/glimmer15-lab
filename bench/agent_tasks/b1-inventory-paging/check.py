import sys, traceback
sys.path.insert(0, ".")
try:
    from inventory import page, in_stock
except Exception:
    traceback.print_exc()
    sys.exit(1)
assert page([1, 2, 3, 4], 2, 1) == [1, 2], page([1, 2, 3, 4], 2, 1)
assert page([1, 2, 3, 4], 2, 2) == [3, 4], page([1, 2, 3, 4], 2, 2)
assert page([1, 2, 3, 4], 2, 3) == [], page([1, 2, 3, 4], 2, 3)
assert page([1, 2, 3], 10, 1) == [1, 2, 3], page([1, 2, 3], 10, 1)
rows = [{"sku": "a", "qty": 0}, {"sku": "b", "qty": 3}, {"sku": "c", "qty": -1}, {"sku": "d", "qty": 1}]
assert [r["sku"] for r in in_stock(rows)] == ["b", "d"], [r["sku"] for r in in_stock(rows)]
print("ok")
