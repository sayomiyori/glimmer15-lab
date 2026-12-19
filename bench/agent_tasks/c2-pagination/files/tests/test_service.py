import unittest

from shop.service import list_products


class ServiceTest(unittest.TestCase):
    def test_list(self):
        self.assertEqual(len(list_products()), 5)


if __name__ == "__main__":
    unittest.main()
