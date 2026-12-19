import unittest

from shop.models import Product
from shop.service import create, total_value, with_sale


class ServiceTest(unittest.TestCase):
    def test_create(self):
        product = create("a", 100, 2)
        self.assertEqual(product.price, 100)
        self.assertEqual(product.qty, 2)

    def test_total(self):
        self.assertEqual(total_value([create("a", 100, 2), create("b", 50, 1)]), 250)

    def test_sale(self):
        result = with_sale([create("a", 100, 2)], 10)
        self.assertEqual(result[0].price, 90)


if __name__ == "__main__":
    unittest.main()
