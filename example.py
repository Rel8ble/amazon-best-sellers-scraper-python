"""Amazon Best Sellers / New Releases research with the Amazon Best Sellers Scraper actor on Apify.

1. Pulls the ranked list (up to 100 products) of every CATEGORY on one marketplace.
2. Writes one row per ranked product to amazon_best_sellers.csv.
3. Prints a summary per list (median price, median rating, products under 1,000 ratings),
   then the newcomers: top-100 products with the fewest ratings, which are usually
   recent launches that are selling fast.

Usage:
    pip install -r requirements.txt
    set APIFY_TOKEN=...   (or export APIFY_TOKEN=... on macOS/Linux)
    python example.py
    python example.py electronics,books amazon.co.uk
    LIST_TYPE=new-releases python example.py electronics amazon.de
    SUBCATEGORIES=1 MAX_ITEMS=50 python example.py electronics
"""
import csv
import os
import sys
from collections import defaultdict
from statistics import median

from apify_client import ApifyClient

TOKEN = os.environ.get("APIFY_TOKEN", "<YOUR_APIFY_TOKEN>")
MAX_ITEMS = int(os.environ.get("MAX_ITEMS", "100"))            # per list, 1-100; you pay per product
LIST_TYPE = os.environ.get("LIST_TYPE", "bestsellers")         # bestsellers or new-releases
SUBCATEGORIES = os.environ.get("SUBCATEGORIES", "") == "1"     # adds each child category's list
NEWCOMER_MAX_RATINGS = int(os.environ.get("NEWCOMER_MAX_RATINGS", "1000"))

categories = [c.strip() for c in (sys.argv[1] if len(sys.argv) > 1 else "electronics").split(",") if c.strip()]
domain = sys.argv[2] if len(sys.argv) > 2 else "amazon.com"

client = ApifyClient(TOKEN)
run = client.actor("rel8ble/amazon-bestsellers-scraper").call(run_input={
    "categoryUrls": [],            # empty on purpose: the lists come from categoryIds below
    "categoryIds": categories,
    "domain": domain,
    "listType": LIST_TYPE,
    "maxItemsPerList": MAX_ITEMS,
    "includeSubcategories": SUBCATEGORIES,
})
products = list(client.dataset(run["defaultDatasetId"]).iterate_items())

COLS = ["marketplace", "listType", "listName", "categoryPath", "rank", "asin", "title", "price",
        "currency", "rating", "ratingsCount", "url", "scrapedAt"]

with open("amazon_best_sellers.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(COLS)
    for p in products:
        w.writerow([p.get(c) for c in COLS])
print(f"Saved {len(products)} ranked products to amazon_best_sellers.csv\n")

lists = defaultdict(list)
for p in products:
    lists[p.get("listName") or p.get("listUrl")].append(p)


def med(values, digits=2):
    values = [v for v in values if v is not None]
    return f"{median(values):.{digits}f}" if values else "-"


few_label = f"<{NEWCOMER_MAX_RATINGS} ratings"
print(f"{'List':<46}{'Items':>6}{'Med price':>11}{'Med rating':>12}{few_label:>15}")
for name, rows in lists.items():
    few = sum(1 for p in rows if (p.get("ratingsCount") or 0) < NEWCOMER_MAX_RATINGS)
    print(f"{str(name)[:45]:<46}{len(rows):>6}{med([p.get('price') for p in rows]):>11}"
          f"{med([p.get('rating') for p in rows], 1):>12}{few:>15}")

newcomers = [p for p in products if (p.get("ratingsCount") or 0) < NEWCOMER_MAX_RATINGS]
newcomers.sort(key=lambda p: (p.get("ratingsCount") or 0, p.get("rank") or 999))
print(f"\nNewcomers (under {NEWCOMER_MAX_RATINGS} ratings, fewest first): {len(newcomers)}")
for p in newcomers[:25]:
    print(f"  #{str(p.get('rank')):<4}{str(p.get('asin')):<12}{(p.get('priceText') or '-')[:12]:<13}"
          f"{(p.get('ratingsCount') or 0):>6} ratings  {(p.get('title') or '')[:60]}")
