"""Draw the English and Italian figures from the case study's result tables."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

from retail_analysis import SEGMENTS

LABELS = {
    "en": dict(title="Which customers merit a retention review?", kicker="ONLINE RETAIL II   /   CUSTOMER ANALYTICS",
               segment="Customers by RFM segment", product="Five products with the highest net revenue",
               month="Monthly net revenue", note="All-invoice RFM • Counts and shares of identified customers",
               product_note="Verified stock codes • Net of returns • Postage excluded",
               partial="Through 9 Dec", full="Complete month", source="Source: Daqing Chen, UCI Machine Learning Repository • Online Retail II • CC BY 4.0",
               labels=SEGMENTS, months=["Dec", "Jun", "Dec", "Jun", "Dec"]),
    "it": dict(title="Quali clienti meritano un’analisi di fidelizzazione?", kicker="ONLINE RETAIL II   /   ANALISI DELLA CLIENTELA",
               segment="Clienti per segmento RFM", product="I cinque prodotti con i ricavi netti più alti",
               month="Ricavi netti mensili", note="RFM su tutte le fatture • Numero e quota dei clienti identificati",
               product_note="Codici articolo verificati • Ricavi al netto dei resi • Spedizione esclusa",
               partial="Fino al 9 dic", full="Mese completo", source="Fonte: Daqing Chen, UCI Machine Learning Repository • Online Retail II • CC BY 4.0",
               labels=["Clienti persi", "Clienti fedeli", "Clienti migliori", "Clienti a rischio", "Clienti recenti"],
               months=["Dic", "Giu", "Dic", "Giu", "Dic"]),
}


def numeric(value, lang, decimal=0):
    text = f"{value:,.{decimal}f}"
    return text if lang == "en" else text.translate(str.maketrans(",.", ".,"))


def draw(segments, products, monthly, language, destination):
    t = LABELS[language]
    ink, muted, teal, grid, orange = "#172f3b", "#435b65", "#16796d", "#dce6e6", "#9d470f"
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 11, "text.color": ink,
                         "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": ink,
                         "figure.facecolor": "white", "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": False, "axes.spines.bottom": False}):
        fig = plt.figure(figsize=(13, 9.6))
        fig.text(.055, .947, t["kicker"], color=teal, fontsize=11, weight="bold")
        fig.text(.055, .89, t["title"], fontsize=26, weight="bold")
        left = fig.add_axes([.055, .48, .39, .31])
        right = fig.add_axes([.515, .48, .43, .31])

        def bars(ax, values, names, fmt, color):
            cap = max(values)
            for i, (v, name) in enumerate(zip(values, names)):
                y = 4-i
                ax.barh(y-.15, v, height=.21, color=color)
                ax.text(0, y+.1, name, fontsize=10, va="bottom")
                ax.text(v + cap*.025, y-.15, fmt(i, v), va="center", fontsize=10, weight="bold")
            ax.set(xlim=(0, cap*1.50), ylim=(-.55, 4.65))
            ax.axis("off")

        for ax, title, note in [(left, t["segment"], t["note"]), (right, t["product"], t["product_note"])]:
            ax.set_title(title, fontsize=15, loc="left", weight="bold", pad=18)
            ax.text(0, 1.005, note, transform=ax.transAxes, fontsize=8.5, color=muted)
        counts = segments.set_index("Segment").loc[SEGMENTS, "customers"]
        bars(left, counts.values, t["labels"],
             lambda i, v: numeric(v, language) + "  ·  " + numeric(100*v/counts.sum(), language, 1) + "%", teal)
        top = products.head(5)
        bars(right, top.Total_Revenue.values, top.Description.str.title(),
             lambda i, v: "£" + numeric(v, language), "#376782")
        timeline = fig.add_axes([.11, .13, .80, .25])
        fig.text(.055, .414, t["month"], fontsize=15, weight="bold")
        x = np.arange(len(monthly))
        y = monthly.net_revenue.to_numpy() / 1e6
        complete = ~monthly.partial_month.to_numpy()
        timeline.plot(x, np.where(complete, y, np.nan), color=teal, lw=2.3, marker="o", ms=3.5,
                      label=t["full"])
        for index in x[~complete]:
            neighbors = [i for i in [index-1, index+1] if 0 <= i < len(x) and complete[i]]
            for neighbor in neighbors:
                timeline.plot([neighbor, index], y[[neighbor, index]], color=orange, ls="--", lw=2)
            timeline.scatter(index, y[index], s=34, facecolors="white", edgecolors=orange, zorder=4)
            timeline.annotate(t["partial"], (index, y[index]), xytext=(-4, -17), textcoords="offset points",
                              ha="right", fontsize=9, color=orange)
        timeline.set(xlim=(-.35, len(x)-.35), ylim=(0, y.max()*1.14))
        tick_indices = list(range(0, len(x), 6))
        dates = pd.to_datetime(monthly.month)
        timeline.set_xticks(tick_indices, [f"{m} {dates.iloc[i].year}" for i, m in zip(tick_indices, t["months"])])
        timeline.set_yticks([0, .5, 1, 1.5])
        timeline.yaxis.set_major_formatter(FuncFormatter(lambda v, _: "£" + numeric(v, language, 1) + "m"))
        timeline.grid(axis="y", color=grid); timeline.set_axisbelow(True)
        timeline.tick_params(length=0, pad=6)
        fig.text(.055, .043, t["source"], fontsize=9, color=muted)
        fig.savefig(destination, dpi=150, metadata={"Title": t["title"]})
        plt.close(fig)


def write_charts(segments, products, monthly, out_dir):
    for language in LABELS:
        draw(segments, products, monthly, language, Path(out_dir) / f"retail-analysis-{language}.png")
