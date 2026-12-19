import subprocess, sys, traceback
proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], capture_output=True, text=True)
print(proc.stdout[-800:])
print(proc.stderr[-1200:])
if proc.returncode != 0:
    sys.exit(1)
try:
    from shop.service import list_products
except Exception:
    traceback.print_exc()
    sys.exit(1)
items, total = list_products(2, 2)
assert total == 5, total
assert [row["sku"] for row in items] == ["c", "d"], items
items, total = list_products(3, 2)
assert [row["sku"] for row in items] == ["e"], items
items, total = list_products(9, 2)
assert items == [] and total == 5, (items, total)
for bad in [(0, 2), (1, 0), (1, -1)]:
    try:
        list_products(*bad)
    except ValueError:
        continue
    raise AssertionError("list_products%r must raise ValueError" % (bad,))
print("ok")
