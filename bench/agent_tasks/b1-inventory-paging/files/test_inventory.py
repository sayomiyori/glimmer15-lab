import unittest

from inventory import page, in_stock


class InventoryTest(unittest.TestCase):
    def test_first_page_is_full(self):
        self.assertEqual(page([1, 2, 3, 4], 2, 1), [1, 2])

    def test_zero_qty_is_not_in_stock(self):
        rows = [{"sku": "a", "qty": 0}, {"sku": "b", "qty": 3}]
        self.assertEqual([r["sku"] for r in in_stock(rows)], ["b"])


if __name__ == "__main__":
    unittest.main()
