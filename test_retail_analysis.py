import unittest

import pandas as pd

from retail_analysis import code_aliases, pandas_products, product_lines, sql_products


class ProductReconciliationTest(unittest.TestCase):
    def test_merge_requires_a_shared_description_and_preserves_net_amounts(self):
        sales = pd.DataFrame([
            ("Ab", "RED BAG", 1, 4.125), ("AB", " red bag ", 2, 8.25),
            ("AB", "LARGE RED BAG", -1, -4.125), ("X", "CUP", 1, 5),
            ("x", "PLATE", 1, 3), ("FEE", "Postage", 1, 100),
        ], columns=["StockCode", "Description", "Quantity", "Revenue"])
        lines = product_lines(sales)
        aliases = code_aliases(lines)
        actual = pandas_products(lines, aliases)
        pd.testing.assert_frame_equal(actual, sql_products(lines, aliases))
        self.assertEqual(list(actual.itertuples(index=False, name=None)),
                         [("AB", "RED BAG", 2, 8250), ("X", "CUP", 1, 5000), ("x", "PLATE", 1, 3000)])

    def test_a_shared_name_does_not_merge_unrelated_stock_codes(self):
        sales = pd.DataFrame([("A1", "CUP", 1, 3), ("A2", "CUP", 1, 3)],
                             columns=["StockCode", "Description", "Quantity", "Revenue"])
        lines = product_lines(sales)
        aliases = code_aliases(lines)
        result = sql_products(lines, aliases)
        pd.testing.assert_frame_equal(result, pandas_products(lines, aliases))
        self.assertEqual(result.stock_code.tolist(), ["A1", "A2"])


if __name__ == "__main__":
    unittest.main()
