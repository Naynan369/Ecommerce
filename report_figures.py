"""Create print-ready figures from the verified dashboard cube and notebook exports."""

import json
from pathlib import Path
from textwrap import fill

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

from retail_analysis import SEGMENTS


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
OUTPUT = RESULTS / "report_figures"
OUTPUT.mkdir(exist_ok=True)
INK, MUTED, TEAL, BLUE, ORANGE, GRID = "#193849", "#526b77", "#087e71", "#366a89", "#b85c32", "#d8e6e5"


def decorate(fig, number, title, subtitle, note):
    fig.patch.set_facecolor("white")
    fig.text(.055, .955, f"ONLINE RETAIL II  /  FIGURE {number}", color=TEAL, weight="bold", fontsize=11)
    fig.text(.055, .905, title, color=INK, fontsize=23, weight="bold")
    fig.text(.055, .865, subtitle, color=MUTED, fontsize=11)
    fig.text(.055, .045, note, color=MUTED, fontsize=9, wrap=True)
    fig.text(.055, .022, "Daqing Chen, UCI Machine Learning Repository · Online Retail II · CC BY 4.0", color=MUTED, fontsize=8)


def save(fig, name, pdf):
    fig.savefig(OUTPUT / f"{name}.png", dpi=200, facecolor="white")
    svg_path = OUTPUT / f"{name}.svg"
    fig.savefig(svg_path, facecolor="white")
    svg_path.write_text("\n".join(line.rstrip() for line in svg_path.read_text().splitlines()) + "\n")
    pdf.savefig(fig, facecolor="white")
    plt.close(fig)


def load():
    cube = json.loads((RESULTS / "dashboard-cube.json").read_text(encoding="utf-8"))
    df = pd.DataFrame(cube["rows"], columns=[*cube["dimensions"], *cube["measures"]])
    return cube, df


def revenue_figure(df, cube, pdf):
    monthly = df.groupby("month")[["net_mills", "cancellation_mills"]].sum().sort_index() / 1e9
    months = monthly.index.tolist()
    x = np.arange(len(months))
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(13, 9.2), gridspec_kw={"height_ratios": [2, 1]}, sharex=True)
    fig.subplots_adjust(left=.09, right=.95, top=.78, bottom=.14, hspace=.24)
    decorate(fig, 1, "Revenue and cancellation impact over time", "Net revenue includes cancellation amounts; December 2011 ends on the 9th.",
             "The final month is partial and is displayed separately. Monthly totals reconcile to the cleaned transaction model.")
    top.plot(x[:-1], monthly.net_mills.iloc[:-1], color=TEAL, marker="o", markersize=3, linewidth=2.2)
    top.plot(x[-2:], monthly.net_mills.iloc[-2:], color=ORANGE, marker="o", markersize=4, linestyle="--", linewidth=2)
    top.annotate("Partial to 9 Dec", (x[-1], monthly.net_mills.iloc[-1]), xytext=(-100, 25), textcoords="offset points", color=ORANGE, fontsize=10)
    bottom.bar(x, monthly.cancellation_mills.abs(), color=BLUE, width=.7)
    bottom.bar(x[-1], abs(monthly.cancellation_mills.iloc[-1]), color=ORANGE, width=.7)
    top.set_ylabel("Net revenue (£m)"); bottom.set_ylabel("Cancellations (£m)")
    ticks = list(range(0, len(x), 3))
    bottom.set_xticks(ticks, [months[i] for i in ticks], rotation=30, ha="right")
    for ax in (top, bottom):
        ax.grid(axis="y", color=GRID)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0, pad=8, colors=MUTED)
    save(fig, "01-revenue-trend", pdf)


def product_country_figure(df, cube, pdf):
    product = df.groupby("product").net_mills.sum().sort_values(ascending=False)
    codes = [code for code in product.index if code in cube["products"]][:10]
    countries = df.groupby("country").net_mills.sum().sort_values(ascending=False)
    non_uk = countries.drop("United Kingdom", errors="ignore").head(9)
    uk_share = countries.get("United Kingdom", 0) / countries.sum() * 100
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 9.2), gridspec_kw={"width_ratios": [1.35, 1]})
    fig.subplots_adjust(left=.29, right=.93, top=.76, bottom=.14, wspace=.55)
    decorate(fig, 2, "Products and country markets", f"UK accounts for {uk_share:.1f}% of net revenue; the second panel expands other countries.",
             "Product codes use the verified canonical mapping. Product ranking excludes postage and includes returns. Country totals include all cleaned lines.")
    labels = [fill(cube["products"][code].title(), 31) for code in reversed(codes)]
    values = product.loc[list(reversed(codes))] / 1e6
    left.barh(labels, values, color=BLUE)
    right.barh(non_uk.index[::-1], (non_uk / 1e6).iloc[::-1], color=TEAL)
    left.set_title("Ten highest-revenue product codes", loc="left", fontsize=12, weight="bold", color=INK)
    right.set_title("Countries outside the UK", loc="left", fontsize=12, weight="bold", color=INK)
    for ax in (left, right):
        ax.set_xlabel("Net revenue (£k)")
        ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
        ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0, pad=6, labelsize=8, colors=MUTED)
    save(fig, "02-products-countries", pdf)


def rfm_figure(cube, pdf):
    matrix = np.array(cube["transitions"])
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(13, 9.2), gridspec_kw={"height_ratios": [1, 2]})
    fig.subplots_adjust(left=.19, right=.95, top=.78, bottom=.18, hspace=.48)
    decorate(fig, 3, "How RFM membership changes", "Baseline recency and frequency count all invoices; comparison counts purchase activity.",
             "Both definitions use spending net of returns. Purchase scoring excludes 61 customers without an observed purchase. Segment boundaries are recalculated for eligible customers.")
    baseline = matrix.sum(axis=1)
    comparison = matrix[:, :5].sum(axis=0)
    x = np.arange(5)
    top.bar(x - .18, baseline, width=.36, color=BLUE, label="All invoices (5,939)")
    top.bar(x + .18, comparison, width=.36, color=TEAL, label="Purchase activity (5,878)")
    top.set_xticks(x, SEGMENTS, rotation=12, ha="right", fontsize=8)
    top.set_ylabel("Customers"); top.legend(frameon=False, loc="upper right", fontsize=9)
    top.spines[["top", "right"]].set_visible(False)
    names = [*SEGMENTS, "No purchase"]
    bottom.imshow(matrix, cmap="BuGn", aspect="auto", vmin=0, vmax=1722)
    bottom.set_xticks(range(6), names, rotation=22, ha="right", fontsize=8)
    bottom.set_yticks(range(5), SEGMENTS, fontsize=9)
    bottom.set_xlabel("Purchase activity segment"); bottom.set_ylabel("All-invoice segment")
    for (row, column), count in np.ndenumerate(matrix):
        bottom.text(column, row, f"{count:,}", ha="center", va="center", color="white" if count >= 700 else INK, fontsize=8, weight="bold")
    save(fig, "03-rfm-transitions", pdf)


def segment_quality_figure(df, pdf):
    segment = df.groupby("baseline")[["net_mills", "lines"]].sum().sort_values("net_mills", ascending=False)
    anon = segment.loc["Unidentified"]
    anonymous_lines = anon.lines / segment.lines.sum() * 100
    anonymous_revenue = anon.net_mills / segment.net_mills.sum() * 100
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 9.2))
    fig.subplots_adjust(left=.18, right=.94, top=.77, bottom=.18, wspace=.36)
    decorate(fig, 4, "Segment revenue and missing customer IDs", "Segments are assigned from each identified customer’s full observed history.",
             "Anonymous lines remain in sales totals but cannot be scored for RFM. Revenue by segment describes the sample; it does not identify a causal effect or predict churn.")
    segment_values = (segment.net_mills / 1e6).iloc[::-1]
    left.barh(segment_values.index, segment_values, color=[ORANGE if name == "Unidentified" else TEAL for name in segment_values.index])
    left.set_xlabel("Net revenue (£k)"); left.set_title("Revenue by baseline RFM segment", loc="left", color=INK, fontsize=12, weight="bold")
    right.barh(["Lines without ID", "Revenue without ID"], [anonymous_lines, anonymous_revenue], color=ORANGE)
    right.set_xlim(0, max(35, anonymous_lines * 1.4)); right.set_xlabel("Share of lines or net revenue (%)")
    right.set_title("Identification gap", loc="left", color=INK, fontsize=12, weight="bold")
    for index, value in enumerate((anonymous_lines, anonymous_revenue)):
        right.text(value + 1, index, f"{value:.1f}%", va="center", color=INK)
    for ax in (left, right):
        ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0, pad=8, colors=MUTED, labelsize=9)
    save(fig, "04-segments-data-quality", pdf)


if __name__ == "__main__":
    cube, df = load()
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10}):
        with PdfPages(OUTPUT / "retail-report-figures.pdf") as pdf:
            revenue_figure(df, cube, pdf)
            product_country_figure(df, cube, pdf)
            rfm_figure(cube, pdf)
            segment_quality_figure(df, pdf)
    print(f"Created four figure pairs and {OUTPUT / 'retail-report-figures.pdf'}")
