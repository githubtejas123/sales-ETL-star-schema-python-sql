"""Creates deliberately messy raw files in raw/ (synthetic, for practice):
products.csv, customers.csv, orders.csv. etl.py cleans them."""
import random, os
import numpy as np, pandas as pd
import datetime as dt

random.seed(11); np.random.seed(11)
os.makedirs("raw", exist_ok=True)

# products
cats = {"Electronics": (2500, 18000), "Fashion": (400, 3500), "Grocery": (60, 600),
        "Home": (300, 6000), "Beauty": (150, 2200)}
prod = []
for i in range(1, 41):
    cat = random.choice(list(cats))
    lo, hi = cats[cat]
    prod.append((f"P{i:03d}", f"{cat} Item {i}", cat, round(random.uniform(lo, hi), -1)))
products = pd.DataFrame(prod, columns=["product_id", "product_name", "category", "unit_price"])
products.to_csv("raw/products.csv", index=False)

# customers (messy city names)
city_variants = {"Bengaluru": ["Bengaluru", "bangalore", "Bengaluru ", "BLR"], "Mumbai": ["Mumbai", "mumbai", "Bombay"],
                 "Hyderabad": ["Hyderabad", "hyderabad ", "HYD"], "Pune": ["Pune", "pune"], "Chennai": ["Chennai", "chennai", "Madras"]}
city_w = [0.3, 0.22, 0.18, 0.15, 0.15]
cust = []
for i in range(1, 3001):
    c = random.choices(list(city_variants), weights=city_w)[0]
    seg = random.choices(["Regular", "Premium", "New"], weights=[0.6, 0.15, 0.25])[0]
    signup = dt.date(2025, 1, 1) + dt.timedelta(days=random.randint(0, 600))
    cust.append((f"C{i:05d}", random.choice(city_variants[c]), seg, signup.isoformat()))
customers = pd.DataFrame(cust, columns=["customer_id", "city", "segment", "signup_date"])
customers.loc[random.sample(range(3000), 40), "city"] = None   # missing city
customers.to_csv("raw/customers.csv", index=False)

# orders (messy dates, quantities, discounts, payment names, duplicates, orphans)
pay_variants = {"UPI": ["UPI", "upi", "Upi "], "Card": ["Card", "card", "CARD"], "COD": ["COD", "cod", "Cash on Delivery"],
                "Net Banking": ["Net Banking", "netbanking", "NET BANKING"]}
rows = []
n = 12000
start = dt.date(2026, 1, 1)
for i in range(1, n + 1):
    d = start + dt.timedelta(days=random.randint(0, 179))
    fmt = random.choices([0, 1, 2], weights=[0.6, 0.25, 0.15])[0]
    ds = [d.isoformat(), d.strftime("%d/%m/%Y"), d.strftime("%d-%b-%Y")][fmt]
    pid = random.choice(products.product_id.tolist())
    qty = int(np.random.choice([1, 2, 3, 4, 5], p=[0.55, 0.25, 0.1, 0.06, 0.04]))
    disc = float(np.random.choice([0, 5, 10, 15, 20, 30], p=[0.3, 0.2, 0.2, 0.15, 0.1, 0.05]))
    pm = random.choices(list(pay_variants), weights=[0.45, 0.28, 0.17, 0.10])[0]
    pay = random.choice(pay_variants[pm])
    status = random.choices(["Delivered", "Cancelled", "Returned"], weights=[0.88, 0.07, 0.05])[0]
    rows.append([f"O{i:06d}", ds, f"C{random.randint(1, 3000):05d}", pid, qty, disc, pay, status])
orders = pd.DataFrame(rows, columns=["order_id", "order_date", "customer_id", "product_id", "quantity", "discount_pct", "payment_method", "status"])
idx = orders.index.tolist()
orders.loc[random.sample(idx, 120), "quantity"] = np.nan          # missing quantity
orders.loc[random.sample(idx, 60), "quantity"] = -1               # impossible quantity
orders.loc[random.sample(idx, 150), "discount_pct"] = np.nan      # missing discount
orders.loc[random.sample(idx, 40), "discount_pct"] = 150          # impossible discount
orders.loc[random.sample(idx, 50), "product_id"] = "P999"         # product not in catalogue
orders.loc[random.sample(idx, 35), "customer_id"] = "C99999"      # customer not in customer file
dups = orders.sample(180, random_state=3)                         # exact duplicate rows
orders = pd.concat([orders, dups]).sample(frac=1, random_state=5).reset_index(drop=True)
orders.to_csv("raw/orders.csv", index=False)
print(len(orders), "raw order rows,", len(customers), "customers,", len(products), "products")
