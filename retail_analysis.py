"""Reporting definitions shared by the Online Retail II notebook and figures."""
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SEGMENTS = ["Lost Customers", "Loyal Customers", "Champions", "At Risk", "Recent Customers"]
NO_PURCHASE = "No observed purchase"


def product_lines(sales):
    """Exclude postage lines and keep the source's full monetary precision."""
    lines = sales.loc[~sales["Description"].fillna("").str.contains("POSTAGE", case=False),
                      ["StockCode", "Description", "Quantity", "Revenue"]].copy()
    lines.columns = ["stock_code", "description", "quantity", "revenue"]
    lines["stock_code"] = lines["stock_code"].astype(str)
    lines["description"] = lines["description"].fillna("").str.strip().str.upper()
    mills = lines.pop("revenue") * 1000
    if not np.allclose(mills, mills.round(), rtol=0, atol=1e-5):
        raise ValueError("A revenue value requires more than three decimal places.")
    lines["revenue_mills"] = mills.round().astype("int64")
    return lines


def code_aliases(lines):
    """Merge a case family only if all spellings share a nonempty description."""
    names = lines[["stock_code", "description"]].drop_duplicates()
    families = names.assign(family=names["stock_code"].str.upper())
    rows = []
    for family, group in families.groupby("family"):
        spellings = group["stock_code"].unique()
        if len(spellings) < 2:
            continue
        shared = set.intersection(*(set(g["description"]) for _, g in group.groupby("stock_code"))) - {""}
        for spelling in sorted(spellings):
            rows.append((spelling, family if shared else spelling, min(shared) if shared else ""))
    return pd.DataFrame(rows, columns=["stock_code", "canonical_code", "shared_description"])


def canonical_codes(codes, aliases):
    mapping = aliases.set_index("stock_code")["canonical_code"]
    return codes.map(mapping).fillna(codes)


def pandas_products(lines, aliases):
    canonical = canonical_codes(lines["stock_code"], aliases)
    totals = lines.groupby(canonical)[["quantity", "revenue_mills"]].sum()
    counts = (lines.loc[lines["description"].ne("")].groupby([canonical, "description"])
              .size().rename("lines").reset_index()
              .sort_values(["lines", "description"], ascending=[False, True]))
    common_name = counts.drop_duplicates("stock_code").set_index("stock_code")["description"]
    totals["description"] = common_name.reindex(totals.index).fillna("")
    return (totals.reset_index()[["stock_code", "description", "quantity", "revenue_mills"]]
            .sort_values(["revenue_mills", "stock_code"], ascending=[False, True]).reset_index(drop=True))


def sql_products(lines, aliases):
    """Run the same ranking independently in SQL, starting with original stock codes."""
    with sqlite3.connect(":memory:") as db:
        lines.to_sql("product_lines", db, index=False)
        aliases.to_sql("code_aliases", db, index=False)
        return pd.read_sql_query((ROOT / "sql/product_ranking.sql").read_text(), db)


def score_customers(activity, net_spend, snapshot):
    last = activity.groupby("Customer ID")["InvoiceDate"].max()
    rfm = pd.DataFrame({"Recency": (snapshot - last).dt.days,
                        "Frequency": activity.groupby("Customer ID")["Invoice"].nunique(),
                        "Monetary": net_spend.reindex(last.index)}).sort_index()
    for field in ["Recency", "Frequency", "Monetary"]:
        labels = [5, 4, 3, 2, 1] if field == "Recency" else [1, 2, 3, 4, 5]
        ranks = rfm[field].rank(method="first")
        rfm[field[0] + "_Score"] = pd.qcut(ranks, 5, labels=labels).astype(int)
    r, f, m = (rfm[c] for c in ["R_Score", "F_Score", "M_Score"])
    rfm["RFM_Score"] = r.astype(str) + f.astype(str) + m.astype(str)
    rfm["Segment"] = np.select([(r >= 4) & (f >= 4) & (m >= 4), (r >= 3) & (f >= 3),
                                r >= 4, (r <= 2) & (f >= 3)],
                               ["Champions", "Loyal Customers", "Recent Customers", "At Risk"],
                               default="Lost Customers")
    return rfm


def customer_comparison(sales):
    identified = sales.loc[sales["Customer ID"].notna()]
    snapshot = identified["InvoiceDate"].max() + pd.Timedelta(days=1)
    net_spend = identified.groupby("Customer ID")["Revenue"].sum()
    purchases = identified.loc[~identified["IsCancellation"] & (identified["Quantity"] > 0)]
    baseline = score_customers(identified, net_spend, snapshot)
    purchase_rfm = score_customers(purchases, net_spend, snapshot)
    alternative = purchase_rfm["Segment"].reindex(baseline.index).fillna(NO_PURCHASE)
    transitions = pd.crosstab(baseline["Segment"], alternative).reindex(
        index=SEGMENTS, columns=[*SEGMENTS, NO_PURCHASE], fill_value=0)
    transitions.index.name = "All invoice activity"
    transitions.columns.name = "Purchase activity"
    return baseline, purchase_rfm, transitions


def product_export(ranking):
    frame = ranking.rename(columns={"stock_code": "StockCode", "description": "Description",
                                   "quantity": "Total_Quantity"}).copy()
    frame["Total_Revenue"] = frame.pop("revenue_mills") / 1000
    return frame


def monthly_totals(sales):
    dates = sales["InvoiceDate"]
    months = sales.groupby(dates.dt.to_period("M"))["Revenue"].sum().rename("net_revenue").reset_index()
    months.columns = ["month", "net_revenue"]
    months["partial_month"] = ((months.month == dates.min().to_period("M")) & (dates.min().day != 1)
                               | (months.month == dates.max().to_period("M")) & (not dates.max().is_month_end))
    months["month"] = months.month.astype(str)
    return months
