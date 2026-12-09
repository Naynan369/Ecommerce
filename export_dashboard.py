"""Export a compact, reconciled transaction cube for the portfolio dashboard.

Run after the notebook has rebuilt Retail_Analytics_Model.xlsx and the CSV exports.
All revenue is stored in integer thousandths of a pound to retain source precision.
"""

import csv
import json
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

from retail_analysis import NO_PURCHASE, SEGMENTS


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
MODEL = ROOT / "Retail_Analytics_Model.xlsx"
OUTPUT = RESULTS / "dashboard-cube.json"
FIELDS = ("Invoice", "Description", "Quantity", "InvoiceDate", "Customer ID", "Country", "Revenue", "IsCancellation", "ProductCode")


def load_csv(path):
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def sale_rows(workbook):
    sheet = workbook["Sales"]
    stream = sheet.iter_rows(values_only=True)
    columns = next(stream)
    indexes = [columns.index(field) for field in FIELDS]
    for row in stream:
        yield tuple(row[index] if index < len(row) else None for index in indexes)


def purchase_segments(workbook, customers):
    latest, invoices = {}, defaultdict(set)
    last_identified_date = None
    for invoice, _, quantity, date, customer, _, _, cancelled, _ in sale_rows(workbook):
        if customer is None:
            continue
        last_identified_date = date if last_identified_date is None or date > last_identified_date else last_identified_date
        if not cancelled and quantity > 0:
            latest[customer] = max(date, latest.get(customer, date))
            invoices[customer].add(invoice)
    snapshot = last_identified_date + timedelta(days=1)
    frame = pd.DataFrame(
        [(customer, (snapshot - date).days, len(invoices[customer]), customers[customer]["monetary"])
         for customer, date in latest.items()],
        columns=["customer", "Recency", "Frequency", "Monetary"],
    ).set_index("customer").sort_index()
    for field in ("Recency", "Frequency", "Monetary"):
        labels = [5, 4, 3, 2, 1] if field == "Recency" else [1, 2, 3, 4, 5]
        frame[field[0] + "_Score"] = pd.qcut(frame[field].rank(method="first"), 5, labels=labels).astype(int)
    r, f, m = (frame[key] for key in ("R_Score", "F_Score", "M_Score"))
    frame["segment"] = np.select(
        [(r >= 4) & (f >= 4) & (m >= 4), (r >= 3) & (f >= 3), r >= 4, (r <= 2) & (f >= 3)],
        ["Champions", "Loyal Customers", "Recent Customers", "At Risk"],
        default="Lost Customers",
    )
    purchase = frame["segment"].to_dict()
    transitions = pd.crosstab(
        pd.Series({customer: item["segment"] for customer, item in customers.items()}),
        pd.Series({customer: purchase.get(customer, NO_PURCHASE) for customer in customers}),
    ).reindex(index=SEGMENTS, columns=[*SEGMENTS, NO_PURCHASE], fill_value=0)
    expected = load_csv(RESULTS / "segment_transitions.csv")
    for row in expected:
        baseline = row["All invoice activity"]
        for comparison in [*SEGMENTS, NO_PURCHASE]:
            assert transitions.loc[baseline, comparison] == int(row[comparison]), (baseline, comparison)
    return purchase, transitions


def main():
    customer_records = load_csv(ROOT / "customers.csv")
    customers = {
        int(float(row["Customer ID"])): {"segment": row["Segment"], "monetary": float(row["Monetary"])}
        for row in customer_records
    }
    products = load_csv(ROOT / "products.csv")
    top_codes = {row["StockCode"] for row in products[:12]}
    product_labels = {row["StockCode"]: row["Description"].title() for row in products[:12]}
    model = openpyxl.load_workbook(MODEL, read_only=True, data_only=True)
    try:
        purchase, transitions = purchase_segments(model, customers)
        print(f"Reconstructed and checked {len(purchase):,} purchase-based customer labels.", flush=True)
        # A first pass for country ranking keeps the drilldown readable while preserving
        # all remaining countries in a separate bucket.
        country_revenue = defaultdict(int)
        for _, _, _, _, _, country, revenue, _, _ in sale_rows(model):
            country_revenue[country or "Unknown"] += round(float(revenue) * 1000)
        print("Ranked countries across the cleaned sales lines.", flush=True)
        top_countries = {country for country, _ in sorted(country_revenue.items(), key=lambda item: -item[1])[:9]}

        cube = defaultdict(lambda: [0, 0, 0])
        line_count = 0
        monthly = defaultdict(int)
        for _, description, _, date, customer, country, revenue, cancelled, code in sale_rows(model):
            country = country or "Unknown"
            country = country if country in top_countries else "Other countries"
            if code is None:
                product = "Postage/fees" if "POSTAGE" in (description or "").upper() else "Other codes/adjustments"
            else:
                product = str(code) if str(code) in top_codes else "Other products"
            baseline = customers[int(customer)]["segment"] if customer is not None else "Unidentified"
            comparison = purchase.get(int(customer), NO_PURCHASE) if customer is not None else "Unidentified"
            month = date.strftime("%Y-%m")
            amount = round(float(revenue) * 1000)
            bucket = cube[(month, country, baseline, comparison, product)]
            bucket[0] += amount
            bucket[1] += amount if cancelled else 0
            bucket[2] += 1
            monthly[month] += amount
            line_count += 1
    finally:
        model.close()

    expected_monthly = load_csv(RESULTS / "monthly_revenue.csv")
    for row in expected_monthly:
        assert abs(monthly[row["month"]] - round(float(row["net_revenue"]) * 1000)) <= 2, row["month"]
    assert line_count == 1_027_017, line_count
    assert sum(monthly.values()) == sum(country_revenue.values())
    assert len(customers) == 5939

    document = {
        "dimensions": ["month", "country", "baseline", "comparison", "product"],
        "measures": ["net_mills", "cancellation_mills", "lines"],
        "products": product_labels,
        "segments": SEGMENTS,
        "partialMonths": [row["month"] for row in expected_monthly if row["partial_month"] == "True"],
        "transitions": [[int(row[col]) for col in [*SEGMENTS, NO_PURCHASE]] for row in load_csv(RESULTS / "segment_transitions.csv")],
        "rows": [[*key, *values] for key, values in sorted(cube.items())],
        "totalLines": line_count,
        "totalNetMills": sum(monthly.values()),
        "identifiedCustomers": len(customers),
        "source": "Online Retail II, Daqing Chen, UCI Machine Learning Repository, CC BY 4.0",
        "scope": "Cleaned transaction lines; baseline and comparison RFM segments are based on each customer's full observed history.",
    }
    OUTPUT.write_text(json.dumps(document, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUTPUT}: {len(cube):,} groups, {line_count:,} sales lines, £{sum(monthly.values()) / 1000:,.2f}")


if __name__ == "__main__":
    main()
