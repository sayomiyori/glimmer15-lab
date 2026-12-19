import unittest

from shop.service import create


class ServiceTest(unittest.TestCase):
    def test_ok(self):
        customer = create("a@b.co", 2)
        self.assertEqual(customer.email, "a@b.co")

    def test_bad_email(self):
        with self.assertRaises(ValueError):
            create("nope", 1)

    def test_bad_quantity(self):
        with self.assertRaises(ValueError):
            create("a@b.co", 0)


if __name__ == "__main__":
    unittest.main()
