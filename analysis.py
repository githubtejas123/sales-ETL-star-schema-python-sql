"""BI queries and statistical analysis on warehouse.db. Run etl.py first, then: python analysis.py"""
import os, sqlite3
import numpy as np, pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

pd.set_option("display.width", 170)
os.makedirs("charts", exist_ok=True)
con = sqlite3.connect("warehouse.db")
q = lambda s: pd.read_sql(s, con)
out = []
def show(title, df):
    txt = f"{title}\n{df.to_string(index=False)}\n"; out.append(txt); print(txt)

DELIVERED = "f.status = 'Delivered'"

monthly = q(f"""
WITH m AS (
  SELECT d.year, d.month, d.month_name, COUNT(*) AS orders, ROUND(SUM(f.net_revenue), 0) AS revenue
  FROM fact_sales f JOIN dim_date d USING(date_key) WHERE {DELIVERED}
  GROUP BY d.year, d.month, d.month_name)
SELECT month_name AS month_label, orders, revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY year, month)) / LAG(revenue) OVER (ORDER BY year, month), 1) AS mom_growth_pct
FROM m ORDER BY m.year, m.month""")
show("Monthly delivered revenue and month-on-month growth", monthly)

cat_city = q(f"""
SELECT p.category, ROUND(SUM(f.net_revenue), 0) AS revenue, COUNT(*) AS orders,
       ROUND(SUM(f.net_revenue) / COUNT(*), 0) AS avg_order_value,
       ROUND(100.0 * SUM(f.net_revenue) / (SELECT SUM(net_revenue) FROM fact_sales WHERE status = 'Delivered'), 1) AS share_pct
FROM fact_sales f JOIN dim_product p USING(product_key) WHERE {DELIVERED}
GROUP BY p.category ORDER BY revenue DESC""")
show("Revenue by category", cat_city)

city = q(f"""
SELECT c.city, COUNT(*) AS orders, ROUND(SUM(f.net_revenue), 0) AS revenue,
       ROUND(SUM(f.net_revenue) / COUNT(*), 0) AS avg_order_value
FROM fact_sales f JOIN dim_customer c USING(customer_key) WHERE {DELIVERED}
GROUP BY c.city ORDER BY revenue DESC""")
show("Revenue by city", city)

top = q(f"""
SELECT RANK() OVER (ORDER BY SUM(f.net_revenue) DESC) AS rnk, p.product_name, p.category, ROUND(SUM(f.net_revenue), 0) AS revenue
FROM fact_sales f JOIN dim_product p USING(product_key) WHERE {DELIVERED}
GROUP BY p.product_key ORDER BY rnk LIMIT 5""")
show("Top 5 products by revenue", top)

status = q("""SELECT status, COUNT(*) AS orders, ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM fact_sales), 1) AS pct
              FROM fact_sales GROUP BY status ORDER BY orders DESC""")
show("Order status mix", status)

# ---------- Statistical analysis
df = q(f"""SELECT f.net_revenue, f.quantity, f.discount_pct, d.is_weekend, c.segment
           FROM fact_sales f JOIN dim_date d USING(date_key) JOIN dim_customer c USING(customer_key) WHERE {DELIVERED}""")
desc = df["net_revenue"].describe().round(0)
desc_txt = f"Order value (net_revenue), descriptive statistics\n{desc.to_string()}\nmedian {df.net_revenue.median():.0f}, skew {df.net_revenue.skew():.2f}\n"
out.append(desc_txt); print(desc_txt)

r, p_r = stats.pearsonr(df["discount_pct"], df["quantity"])
t1 = f"Correlation, discount % vs quantity: r = {r:.3f}, p = {p_r:.3f}\n"
wk = df[df.is_weekend == 1]["net_revenue"]; wd = df[df.is_weekend == 0]["net_revenue"]
t, p_t = stats.ttest_ind(wk, wd, equal_var=False)
t2 = f"Welch t-test, weekend vs weekday order value: weekend mean {wk.mean():.0f}, weekday mean {wd.mean():.0f}, t = {t:.2f}, p = {p_t:.3f}\n"
groups = [g["net_revenue"].values for _, g in df.groupby("segment")]
f_stat, p_f = stats.f_oneway(*groups)
means = df.groupby("segment")["net_revenue"].mean().round(0).to_dict()
t3 = f"One-way ANOVA, order value across customer segments {means}: F = {f_stat:.2f}, p = {p_f:.3f}\n"
for tx in (t1, t2, t3): out.append(tx); print(tx)
open("analysis_output.txt", "w").write("\n".join(out))

# ---------- Charts
fig, ax = plt.subplots(figsize=(8, 4))
ax.bar(monthly["month_label"], monthly["revenue"] / 1e6); ax.set_title("Monthly delivered revenue (INR million)"); ax.set_ylabel("INR million")
fig.tight_layout(); fig.savefig("charts/monthly_revenue.png", dpi=130); plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 4))
ax.barh(cat_city["category"][::-1], cat_city["revenue"][::-1] / 1e6); ax.set_title("Revenue by category (INR million)")
fig.tight_layout(); fig.savefig("charts/category_revenue.png", dpi=130); plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 4))
ax.hist(np.log10(df["net_revenue"]), bins=30); ax.set_title("Order value distribution (log10 scale)"); ax.set_xlabel("log10(INR)")
fig.tight_layout(); fig.savefig("charts/order_value_distribution.png", dpi=130); plt.close(fig)
