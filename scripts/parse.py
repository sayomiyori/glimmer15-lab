import re,sys
t=sys.stdin.read()
m=re.search(r"([\d.]+) tok/s \([^\d]+([\d.]+) / [^\d]+([\d.]+)\)",t)
print("\t".join(m.groups()) if m else "ERR\t\t")