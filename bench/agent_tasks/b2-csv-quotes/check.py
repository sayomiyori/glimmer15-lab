import sys, traceback
sys.path.insert(0, ".")
try:
    from csvparse import load, parse_line
except Exception:
    traceback.print_exc()
    sys.exit(1)
assert parse_line("a,b,c") == ["a", "b", "c"], parse_line("a,b,c")
assert parse_line('"Doe, John",Kazan') == ["Doe, John", "Kazan"], parse_line('"Doe, John",Kazan')
assert parse_line('"say ""hi""",2') == ['say "hi"', "2"], parse_line('"say ""hi""",2')
assert parse_line("") == [], parse_line("")
rows = load('name,city\n"Doe, John",Kazan\nSmith,Sochi\n')
assert rows == [{"name": "Doe, John", "city": "Kazan"}, {"name": "Smith", "city": "Sochi"}], rows
print("ok")
