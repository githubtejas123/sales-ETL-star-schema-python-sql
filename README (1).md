# Sales ETL Pipeline and Star Schema (Python + SQL)

A practice project. It takes messy order, customer and product files, cleans and validates them with pandas and NumPy, loads a star schema into SQLite, and then answers business questions with SQL and basic statistics. The exported tables can be loaded straight into Power BI or Tableau.

**The data is synthetic.** `generate_raw_data.py` makes 12,180 order rows with problems added on purpose (duplicates, mixed date formats, misspelled cities, impossible quantities and discounts, orders pointing at products or customers that don't exist). Nothing here comes from a real company.

## Files

| File | What it does |
|---|---|
| `generate_raw_data.py` | Creates the messy files in `raw/` |
| `schema.sql` | Star schema: `fact_sales` plus `dim_date`, `dim_customer`, `dim_product`, with keys and CHECK constraints |
| `etl.py` | Extract, clean, validate, reconcile, load. Writes `warehouse.db` and `exports/` |
| `analysis.py` | SQL queries (CTEs, window functions, joins) and statistical tests. Writes `charts/` and `analysis_output.txt` |
| `exports/` | The four tables as CSV for BI tools, `rejected_orders.csv` with a reason per row, and `data_quality_report.txt` |

Run order: `python generate_raw_data.py`, `python etl.py`, `python analysis.py`.

## ETL results

- 12,180 raw order rows: 11,697 loaded and 483 rejected, so the counts reconcile.
- Rejected rows, each with a reason: 180 duplicates, 119 missing quantity, 60 non-positive quantity, 40 discounts outside 0-100, 50 unknown products, 34 unknown customers.
- 146 missing discounts were set to 0. 15 city spellings became 5 cities (40 missing cities are kept as "Unknown"). 12 payment spellings became 4 methods.
- After loading, no fact row points at a missing dimension row.

## What the sample data shows

- Delivered revenue by month ranged from INR 10.2 million (Feb and Jun) to INR 11.9 million (May).
- Electronics brought in 68.1% of delivered revenue. Bengaluru was the largest city by revenue.
- Order values are skewed (median INR 3,066, mean INR 6,432), so the median describes a typical order better than the mean.
- Discount % and quantity were not related (r = -0.005, p = 0.63). Weekend and weekday order values did not differ (p = 0.47), and neither did customer segments (ANOVA p = 0.36).

The data is random, so the lack of relationships is expected. The numbers show how the pipeline and tests work. They are not business findings.
