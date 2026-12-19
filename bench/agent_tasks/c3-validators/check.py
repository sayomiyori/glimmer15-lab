import subprocess, sys, traceback
proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], capture_output=True, text=True)
print(proc.stdout[-800:])
print(proc.stderr[-1200:])
if proc.returncode != 0:
    sys.exit(1)
try:
    from shop import validators
    from shop.service import create
except Exception:
    traceback.print_exc()
    sys.exit(1)
assert callable(getattr(validators, "validate_email", None)), "validate_email missing"
assert callable(getattr(validators, "validate_quantity", None)), "validate_quantity missing"
for bad in ["nope", "a@b", None]:
    try:
        validators.validate_email(bad)
    except ValueError:
        continue
    raise AssertionError("validate_email(%r) must raise ValueError" % (bad,))
for bad in [0, -3, True, "2"]:
    try:
        validators.validate_quantity(bad)
    except ValueError:
        continue
    raise AssertionError("validate_quantity(%r) must raise ValueError" % (bad,))
validators.validate_email("a@b.co")
validators.validate_quantity(3)
try:
    create("nope", 1)
except ValueError as exc:
    assert str(exc) == "invalid email", str(exc)
try:
    create("a@b.co", 0)
except ValueError as exc:
    assert str(exc) == "quantity must be a positive integer", str(exc)
print("ok")
