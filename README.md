# E-commerce analytics

**Which customers merit a retention review?** Of 5,939 identified customers, 1,919 (32.31%) fell into the historical “Lost Customers” RFM segment. Using purchase activity for recency and frequency leaves 1,722 of those customers in that segment under both definitions. That overlap is the first group I would investigate. The data contain no confirmed churn outcome.

![Customer segments, product revenue and monthly net revenue](results/retail-analysis-en.png)

## What changes when returns count as activity?

| Customer measure | All-invoice baseline | Purchase-activity comparison |
| --- | ---: | ---: |
| Customers scored | 5,939 | 5,878 |
| Lost Customers | 1,919 | 1,910 |
| Champions | 1,301 | 1,290 |
| No observed purchase | 61 included in baseline | 61 set aside before scoring |

Across the 5,878 customers with a purchase, **536 (9.12%) changed segment**. Both definitions use a common snapshot and lifetime spend after refunds. The comparison counts only positive, non-cancellation purchases for frequency and recency. Each eligible population is scored in quintiles. Ties are broken by ascending customer ID, so a change can also reflect a shift in the scoring boundaries. For a retention campaign, review buying intervals, eligibility for contact and recent returns before testing a treatment against a holdout group.

[Baseline counts](results/customer_segments.csv) · [Full transition matrix](results/segment_transitions.csv)

## Why the product ranking changed

An invoice line records a stock code and the description used at the time. The red Retrospot bag appeared under multiple descriptions and two code spellings. The uppercase code accounted for £178,400.52 and the lowercase code added £2,111.64. Combining them puts the bag **third at £180,512.16**.

The pipeline merges a case family only when all spellings share at least one normalized, nonempty description. All 171 multi-spelling families in this workbook passed that check. Other codes retain their identity. The display name is the most frequent description, with an alphabetical tie-break. The model excludes lines containing “POSTAGE” from the ranking and retains cancellation amounts. Net revenue is summed at the source precision of £0.001 before display rounding. The notebook independently groups the original lines in pandas and SQL and checks every product row.

[Product ranking](products.csv) · [Alias evidence](results/code_aliases.csv) · [Ranking query](sql/product_ranking.sql)

## Scope and reproducibility

The two annual sheets contain invoice lines from a UK retailer, December 2009 to December 2011. After removing exact duplicates and nonpositive prices there are 1,027,017 rows and £19,014,209.84 in net revenue. Customer analysis requires a customer ID. Revenue totals include anonymous transactions. The 22.32% of retained lines without a customer ID cannot inform individual retention decisions. December 2011 runs through the 9th, so the monthly chart marks it with a dashed line and the PostgreSQL growth query omits its growth rate.

1. Open a shell in the clone and install the dependencies with `python -m pip install -r requirements.txt`.
2. Run `jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=900 E-commerce.ipynb`. Both source sheets are in the tracked workbook. The notebook runs the SQL ranking with embedded SQLite and rebuilds the CSVs and both chart images.
3. To rebuild the large Excel model as well, prefix the same command with `WRITE_RETAIL_MODEL=1`. Its Sales sheet keeps the original StockCode and a ProductCode key for linking to StockCode on Products. Postage lines have an empty product key. Customers contains the baseline RFM segments.

[Executed notebook](E-commerce.ipynb) · [PDF](E-commerce.pdf) · [Excel model](Retail_Analytics_Model.xlsx) · [Italian figure](results/retail-analysis-it.png)

## Interactive dashboard and report figures

Run `python export_dashboard.py` after the notebook and model are current. The exporter streams the cleaned Sales sheet, reconstructs the purchase-based RFM labels, checks every transition against the notebook export, and reconciles monthly totals, product rankings and all 1,027,017 source lines. It writes `results/dashboard-cube.json`, a compact aggregate with month, country, baseline segment, purchase segment and product group. The top twelve product codes and top nine countries are fixed by full-period net revenue; other values remain in explicit buckets, so the totals are preserved. No customer identifiers are included.

Run `python report_figures.py` to create four report-ready charts as PNG and SVG plus `results/report_figures/retail-report-figures.pdf`. The figures cover monthly revenue and cancellations, products and countries, RFM transitions, and the customer-ID gap. The portfolio uses the JSON export for linked filtering by month, country, product group and RFM transition. Its CSV download contains the selected aggregate rows. RFM labels are based on each customer's full observed history and do not get recomputed by a month filter.

The figures and dashboard are generated in Python from the verified model and rendered in the browser. They do not modify or reproduce a separate Power BI report file.

### Run the ranking in PostgreSQL

In a psql session opened from the repository root, with the original cleaned transactions in `retail.sales`, run the following. The query requires one row per retained invoice line, original stock-code case and the source precision for revenue. The C collation gives deterministic alphabetical tie-breaking.

```sql
CREATE TEMP VIEW product_lines AS
SELECT stock_code::text COLLATE "C" AS stock_code,
       upper(trim(coalesce(description, ''))) COLLATE "C" AS description,
       quantity, round(revenue::numeric * 1000)::bigint AS revenue_mills
FROM retail.sales
WHERE upper(coalesce(description, '')) NOT LIKE '%POSTAGE%';

CREATE TEMP TABLE code_aliases (
    stock_code text COLLATE "C" PRIMARY KEY,
    canonical_code text COLLATE "C",
    shared_description text
);
\copy code_aliases FROM 'results/code_aliases.csv' CSV HEADER
\i sql/product_ranking.sql
```

[Additional PostgreSQL sales queries](sql/exploration.sql)

## Data credit

Daqing Chen, *Online Retail II*, UCI Machine Learning Repository, licensed under CC BY 4.0. Cleaning, identity reconciliation, scoring and charts are derived from this dataset. [Dataset and license](https://archive.ics.uci.edu/dataset/502/online+retail+ii)
