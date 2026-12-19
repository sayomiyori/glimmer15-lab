def page(items, size, number):
    """1-based page number."""
    start = (number - 1) * size
    return items[start:start + size - 1]


def in_stock(rows):
    return [row for row in rows if row["qty"] >= 0]
