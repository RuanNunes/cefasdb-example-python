import unittest

from app import ApiError, parse_product


class ParseProductTests(unittest.TestCase):
    def test_accepts_a_valid_product(self):
        self.assertEqual(parse_product({"id": "pen-01", "name": "Blue pen", "priceCents": 299}),
                         {"id": "pen-01", "name": "Blue pen", "priceCents": 299})

    def test_uses_the_path_id_for_updates(self):
        self.assertEqual(parse_product({"id": "ignored", "name": "Pen", "priceCents": 0}, "pen-01")["id"], "pen-01")

    def test_rejects_invalid_products(self):
        for fields in [
            None, [], {},
            {"id": "pen 01", "name": "Pen", "priceCents": 1},
            {"id": "pen", "name": "  ", "priceCents": 1},
            {"id": "pen", "name": "Pen", "priceCents": "1"},
            {"id": "pen", "name": "Pen", "priceCents": 1.5},
            {"id": "pen", "name": "Pen", "priceCents": True},
            {"id": "pen", "name": "Pen", "priceCents": -1},
            {"id": "pen", "name": "Pen", "priceCents": 1_000_000_001},
        ]:
            with self.subTest(fields=fields), self.assertRaises(ApiError) as raised:
                parse_product(fields)
            self.assertEqual(raised.exception.status, 400)


if __name__ == "__main__":
    unittest.main()
