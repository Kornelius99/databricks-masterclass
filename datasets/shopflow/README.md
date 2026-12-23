# ShopFlow practice dataset

ShopFlow is the fictional e-commerce database used in the Lakehouse Lab
**SQL Full Course: Beginner to Pro in 5 Hours** on YouTube.

There is nothing to download: one SQL script builds the whole database. It uses a fixed
random seed, so you get exactly the same rows as the video.

| Table | Rows |
|---|---|
| customers | 500 |
| products | 15 |
| orders | 5,000 |
| order_items | 9,965 |
| web_events | 20,000 |

It also creates `raw_customer_import` (messy data for the cleaning module), `event_payloads`
(JSON), the `order_facts` view, and a small star schema (`dim_date`, `fct_sales`, `dim_customer`).

## Option 1: PostgreSQL on your computer

```bash
createdb shopflow
psql -d shopflow -f 00_setup.sql
```

Everything is created in the `shop` schema. In psql, run `SET search_path TO shop;` and you
can query `customers`, `orders` and the rest directly.

## Option 2: no install, in the browser

1. Open https://www.db-fiddle.com and choose **PostgreSQL**.
2. Paste the contents of `00_setup.sql` into the left (schema) panel and click **Run**.
3. Write your queries in the right panel, starting with `SET search_path TO shop;`.

Requires PostgreSQL 13 or newer. All names, emails and orders are made up.
