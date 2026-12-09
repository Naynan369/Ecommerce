"""Write the three existing reporting tables without holding a million Excel rows in memory."""
from pathlib import Path
from tempfile import NamedTemporaryFile

from openpyxl import Workbook
import pandas as pd

from retail_analysis import canonical_codes, code_aliases, product_lines


def write_model(sales, customers, products, destination):
    output = Path(destination)
    lines = product_lines(sales)
    keys = canonical_codes(lines["stock_code"], code_aliases(lines))
    sales = sales.assign(ProductCode=keys.reindex(sales.index))
    book = Workbook(write_only=True)
    for name, table in [("Sales", sales), ("Customers", customers), ("Products", products)]:
        sheet = book.create_sheet(name)
        sheet.append(list(table.columns))
        for row in table.itertuples(index=False, name=None):
            sheet.append([None if pd.isna(value) else value for value in row])
    with NamedTemporaryFile(suffix=".xlsx", dir=output.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        book.save(temp)
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
