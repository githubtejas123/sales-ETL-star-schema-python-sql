"""ETL: extract the raw CSVs, clean and validate them with pandas/NumPy,
reject bad rows with a reason, and load a star schema into warehouse.db.
Run generate_raw_data.py first, then: python etl.py"""
import os, sqlite3
import numpy as np, pandas as pd

os.makedirs("exports", exist_ok=True)
report = []
def log(msg): report.append(msg); print(msg)

# ---------- Extract
products = pd.read_csv("raw/products.csv")
customers = pd.read_csv("raw/customers.csv")
orders = pd.read_csv("raw/orders.csv")
raw_rows = len(orders)
log(f"EXTRACT  orders={raw_rows}, customers={len(customers)}, products={len(products)}")

# ---------- Transform: customers
city_map = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
            "hyderabad": "Hyderabad", "hyd": "Hyderabad", "pune": "Pune", "chennai": "Chennai", "madras": "Chennai"}
customers["city_clean"] = customers["city"].str.strip().str.lower().map(city_map)
missing_city = customers["city_clean"].isna().sum()
customers["city_clean"] = customers["city_clean"].fillna("Unknown")
log(f"CLEAN    customers: standardised {customers['city'].nunique()} city spellings to {customers['city_clean'].nunique() - 1} cities; {missing_city} missing cities set to 'Unknown'")

# ---------- Transform: orders
rejects = []
def reject(df, mask, reason):
    bad = df[mask].copy(); bad["reject_reason"] = reason
    rejects.append(bad); log(f"REJECT   {reason}: {len(bad)} rows")
    return df[~mask]

dup = orders.duplicated(keep="first")
orders = reject(orders, dup, "exact duplicate row")

def parse_date(s):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"):
        d = pd.to_datetime(s, format=fmt, errors="coerce")
        if pd.notna(d): return d
    return pd.NaT
orders["order_date_clean"] = orders["order_date"].map(parse_date)
orders = reject(orders, orders["order_date_clean"].isna(), "unreadable order date")

orders = reject(orders, orders["quantity"].isna(), "missing quantity")
orders = reject(orders, orders["quantity"] <= 0, "quantity not positive")
filled = orders["discount_pct"].isna().sum()
orders["discount_pct"] = orders["discount_pct"].fillna(0)
log(f"CLEAN    discount_pct: {filled} missing values set to 0 (no discount recorded)")
orders = reject(orders, ~orders["discount_pct"].between(0, 100), "discount outside 0-100")
orders = reject(orders, ~orders["product_id"].isin(products["product_id"]), "product_id not in product list")
orders = reject(orders, ~orders["customer_id"].isin(customers["customer_id"]), "customer_id not in customer list")

pay_map = {"upi": "UPI", "card": "Card", "cod": "COD", "cash on delivery": "COD", "netbanking": "Net Banking", "net banking": "Net Banking"}
orders["payment_clean"] = orders["payment_method"].str.strip().str.lower().map(pay_map)
log(f"CLEAN    payment_method: {orders['payment_method'].nunique()} spellings standardised to {orders['payment_clean'].nunique()} methods")

orders = orders.merge(products[["product_id", "unit_price"]], on="product_id")
orders["quantity"] = orders["quantity"].astype(int)
orders["gross_amount"] = np.round(orders["quantity"] * orders["unit_price"], 2)
orders["net_revenue"] = np.round(orders["gross_amount"] * (1 - orders["discount_pct"] / 100), 2)

# ---------- Reconciliation
rej = pd.concat(rejects) if rejects else pd.DataFrame()
rej.to_csv("exports/rejected_orders.csv", index=False)
ok = (len(orders) + len(rej) == raw_rows)
log(f"CHECK    raw rows {raw_rows} = loaded {len(orders)} + rejected {len(rej)} -> {'OK' if ok else 'MISMATCH'}")
assert ok

# ---------- Build dimensions
dim_date = pd.DataFrame({"full_date": pd.date_range(orders["order_date_clean"].min(), orders["order_date_clean"].max())})
dim_date["date_key"] = dim_date["full_date"].dt.strftime("%Y%m%d").astype(int)
dim_date["year"] = dim_date["full_date"].dt.year
dim_date["quarter"] = dim_date["full_date"].dt.quarter
dim_date["month"] = dim_date["full_date"].dt.month
dim_date["month_name"] = dim_date["full_date"].dt.strftime("%b")
dim_date["weekday_name"] = dim_date["full_date"].dt.strftime("%A")
dim_date["is_weekend"] = (dim_date["full_date"].dt.weekday >= 5).astype(int)
dim_date["full_date"] = dim_date["full_date"].dt.strftime("%Y-%m-%d")
dim_date = dim_date[["date_key", "full_date", "year", "quarter", "month", "month_name", "weekday_name", "is_weekend"]]

dim_customer = customers.rename(columns={"city_clean": "city_c"})[["customer_id", "city_c", "segment", "signup_date"]].rename(columns={"city_c": "city"})
dim_customer.insert(0, "customer_key", np.arange(1, len(dim_customer) + 1))
dim_product = products.copy(); dim_product.insert(0, "product_key", np.arange(1, len(dim_product) + 1))

fact = (orders.merge(dim_customer[["customer_key", "customer_id"]], on="customer_id")
              .merge(dim_product[["product_key", "product_id"]], on="product_id"))
fact["date_key"] = fact["order_date_clean"].dt.strftime("%Y%m%d").astype(int)
fact = fact.sort_values("order_id").reset_index(drop=True)
fact.insert(0, "sale_id", np.arange(1, len(fact) + 1))
fact = fact.rename(columns={"payment_clean": "payment_method_c"})
fact = fact[["sale_id", "order_id", "date_key", "customer_key", "product_key", "quantity", "discount_pct",
             "gross_amount", "net_revenue", "payment_method_c", "status"]].rename(columns={"payment_method_c": "payment_method"})

# ---------- Load
if os.path.exists("warehouse.db"): os.remove("warehouse.db")
con = sqlite3.connect("warehouse.db")
con.execute("PRAGMA foreign_keys = ON")
con.executescript(open("schema.sql").read())
for name, df in [("dim_date", dim_date), ("dim_customer", dim_customer), ("dim_product", dim_product), ("fact_sales", fact)]:
    df.to_sql(name, con, if_exists="append", index=False)
    df.to_csv(f"exports/{name}.csv", index=False)
con.commit()
n = con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
orphans = con.execute("""SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_customer c USING(customer_key)
                         LEFT JOIN dim_product p USING(product_key) LEFT JOIN dim_date d USING(date_key)
                         WHERE c.customer_key IS NULL OR p.product_key IS NULL OR d.date_key IS NULL""").fetchone()[0]
log(f"LOAD     fact_sales={n} rows, dim_customer={len(dim_customer)}, dim_product={len(dim_product)}, dim_date={len(dim_date)}; orphan fact rows={orphans}")
con.close()
open("exports/data_quality_report.txt", "w").write("\n".join(report) + "\n")
