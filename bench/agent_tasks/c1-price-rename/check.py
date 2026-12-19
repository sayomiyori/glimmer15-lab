import subprocess, sys, traceback
proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], capture_output=True, text=True)
print(proc.stdout[-800:])
print(proc.stderr[-1200:])
if proc.returncode != 0:
    sys.exit(1)
try:
    from shop.models import Product
    from shop.service import create, total_value
except Exception:
    traceback.print_exc()
    sys.exit(1)
product = Product(sku="z", unit_price=500, qty=3)
assert product.unit_price == 500, product
assert product.price == 500, "compatibility property missing"
assert total_value([create("a", 100, 2)]) == 200, total_value([create("a", 100, 2)])
try:
    product.price = 1
except AttributeError:
    pass
else:
    product.price = 1
    if Product.__dict__.get("price") is not None and not isinstance(Product.__dict__.get("price"), property):
        raise AssertionError("price must be a read-only property, not a dataclass field")
print("ok")
