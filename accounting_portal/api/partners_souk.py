"""Souk · Jcuisine — the partners' tab for the Morocco local-sourcing line.

One project seen from two ends:
  Souk      the supply side: scouts find products in Morocco's markets (`LP Souk
            Pick`), the buyer buys them (`LP Souk Product`, then Purchase Orders
            and Receipts for every re-buy), photos and content, then live on Shopify.
  Jcuisine  the Shopify vendor the Souk products are sold under; its storefront
            funnel (views → add to cart → orders) is snapshotted daily in
            `Supplier Storefront Snapshot`.

A Souk product is an `LP Souk Product` carrying a Shopify product id; its items are
the Shopify variants (`Item.variant_of` = that id). Every figure follows from those
items, on Justyol Morocco, MAD:

  orders     Sales Orders holding at least one Souk line, by order date, counted
             like the partners page counts them (all submitted ones; cancelled,
             duplicated and re-keyed ones then shown apart and left out of sales)
  sales      the Souk lines only, as the customer pays them (VAT included; the
             delivery fee is a separate charge on the order and not in here)
  cost       units × the product's average RECEIPT cost (Purchase Receipts, every
             re-buy included). The Souk app keeps only the first buy, so it is the
             fallback when a product has no receipt yet
  profit     sales − cost: gross, before delivery and ads. Sales stay VAT-inclusive, like every
             management figure in the portal: Morocco's output VAT is almost all offset by input
             VAT, the TVA really paid is a few thousand a month, so dividing by 1.2 would charge
             each sale a 20% tax nobody pays (and market buys carry no deductible VAT either)
  after delivery
             on the orders whose parcel was delivered or returned: their profit, plus
             the delivery fee the customer paid, minus the courier cost per parcel
             of the last month that has it booked (a return costs the parcel and
             brings no sale). A mixed order carries the Souk share of fee and parcel
  stock      what the warehouses hold now (Bin)

Advertising is not in it: Meta spend is not booked per product line, so a profit
after ads would be invented.
"""
import frappe
from frappe.utils import add_days, cint, date_diff, flt, getdate, now_datetime

from accounting_portal.api.partners import (
    CO, JUNK_ABOVE, PERIODS, _IS_CANCELLED, _IS_DUPLICATE, _IS_MODIFIED, _ORDER_ALL,
    _cached, _courier_per_parcel, _m_today, _pct, _prev_month, _window, assert_partner_access,
)

VENDOR = "Jcuisine"
CACHE_KEY = "ap_partners:souk:v4"
SOUK_PERIODS = PERIODS + ("launch",)
LOW_MARGIN = 35      # % gross of the VAT-inclusive price: below it courier, returns and ads eat the sale
SCALE_MARGIN = 50    # % gross: worth more ad money when it also delivers
STOCK_DAYS = 5       # flag a restock when the stock covers fewer days of the last week's pace
MIN_UNITS = 5        # no verdict on a product sold fewer times than this: one sale is not a pattern
MIN_WEEK = 3         # ... nor a restock call on fewer than this many units in the last 7 days
_GONE = f"({_IS_CANCELLED} OR {_IS_DUPLICATE} OR {_IS_MODIFIED})"


def _products():
    return frappe.db.sql("""SELECT name, sku_base, title, stage, stage_at, supplier, units, total_cost,
                                   shopify_product_id pid, creation
                            FROM `tabLP Souk Product` WHERE IFNULL(shopify_product_id, '') != ''""", as_dict=True)


def _items(pids):
    """item_code → Shopify product id, for every variant of the Souk products."""
    return {i: p for i, p in frappe.db.sql(
        """SELECT name, IFNULL(variant_of, name) FROM `tabItem` WHERE variant_of IN %(p)s OR name IN %(p)s""",
        {"p": tuple(pids)})}


def _orders(d0, d1, items):
    """The orders dated d0..d1 holding a Souk line, with their Souk lines."""
    sos = frappe.db.sql(f"""
        SELECT name, transaction_date d, creation created, base_total tot,
               IFNULL(base_total_taxes_and_charges, 0) fee, IFNULL(custom_logistics_status, '') ls,
               IFNULL(custom_sales_status, '') = 'Confirmed' conf, {_GONE} gone
        FROM `tabSales Order` WHERE {_ORDER_ALL} AND transaction_date BETWEEN %(a)s AND %(b)s
          AND name IN (SELECT parent FROM `tabSales Order Item` WHERE item_code IN %(it)s)""",
        {"co": CO, "junk": JUNK_ABOVE, "a": d0, "b": d1, "it": tuple(items)}, as_dict=True)
    if not sos:
        return []
    by = {s.name: {"so": s.name, "d": str(s.d), "created": str(s.created), "tot": flt(s.tot), "fee": flt(s.fee),
                   "ls": s.ls, "conf": bool(s.conf), "gone": bool(flt(s.gone)), "amt": 0.0, "lines": []}
          for s in sos}
    for parent, ic, qty, amt in frappe.db.sql(
            """SELECT parent, item_code, qty, base_net_amount FROM `tabSales Order Item`
               WHERE parent IN %(s)s AND item_code IN %(it)s""", {"s": tuple(by), "it": tuple(items)}):
        o = by[parent]
        o["amt"] += flt(amt)
        o["lines"].append((items[ic], flt(qty), flt(amt)))
    for o in by.values():
        o["share"] = min(1.0, o["amt"] / o["tot"]) if o["tot"] > 0 else 1.0
    return list(by.values())


def _supply(items, prods):
    """Per product: units received, average receipt cost, stock now, receipt value."""
    got = {}
    for pid, q, v in frappe.db.sql(
            """SELECT IFNULL(i.variant_of, i.name), SUM(pri.stock_qty), SUM(pri.base_net_amount)
               FROM `tabPurchase Receipt Item` pri
               JOIN `tabPurchase Receipt` pr ON pr.name = pri.parent AND pr.docstatus = 1
               JOIN `tabItem` i ON i.name = pri.item_code
               WHERE pri.item_code IN %(it)s GROUP BY 1""", {"it": tuple(items)}):
        got[pid] = (flt(q), flt(v))
    stock = {}
    for ic, q in frappe.db.sql("""SELECT item_code, SUM(actual_qty) FROM `tabBin`
                                  WHERE item_code IN %(it)s GROUP BY item_code""", {"it": tuple(items)}):
        stock[items[ic]] = stock.get(items[ic], 0) + flt(q)
    cost, bought, spent = {}, {}, {}
    for p in prods:
        q, v = got.get(p.pid, (0.0, 0.0))
        if q > 0 and v > 0:
            cost[p.pid] = v / q
        elif cint(p.units) and flt(p.total_cost):
            cost[p.pid] = flt(p.total_cost) / cint(p.units)
        bought[p.pid] = q or cint(p.units)
        spent[p.pid] = v or flt(p.total_cost)
    return cost, bought, stock, spent


def _stats(orders, cost):
    real = [o for o in orders if not o["gone"]]
    sales = sum(o["amt"] for o in real)
    pcost = sum(cost.get(p, 0) * q for o in real for p, q, _a in o["lines"])
    nocost = sum(q for o in real for p, q, _a in o["lines"] if p not in cost)
    units = sum(q for o in real for _p, q, _a in o["lines"])
    net = sales
    return {"orders": len(orders), "real": len(real), "gone": len(orders) - len(real),
            "confirmed": sum(1 for o in real if o["conf"]), "units": round(units),
            "sales": round(sales), "avg": round(sales / len(real), 1) if real else None,
            "cost": round(pcost), "profit": round(net - pcost),
            "margin": round((net - pcost) / net * 100, 1) if net > 0 else None,
            "units_no_cost": round(nocost)}


def _courier():
    """MAD per parcel from the last month whose courier bill is booked (up to 3 back)."""
    ym = _m_today()[:7]
    for k in range(1, 4):
        m = _prev_month(ym, k)
        rate, _cost = _courier_per_parcel(m)
        if rate:
            return rate, m
    return None, None


def _delivery(orders, cost):
    """Outcome of the period's parcels, and what the finished ones earned after delivery."""
    rate, month = _courier()
    real = [o for o in orders if not o["gone"]]
    dl = [o for o in real if o["ls"] == "Delivered"]
    rt = [o for o in real if o["ls"] == "Returned"]
    moving = [o for o in real if o["ls"] in ("Shipped", "Label Printed", "Label Generated")]
    waiting = len(real) - len(dl) - len(rt) - len(moving)
    sales = sum(o["amt"] for o in dl)

    def gross(os_):
        return sum(o["amt"] - sum(cost.get(p, 0) * q for p, q, _a in o["lines"]) for o in os_)

    gross_dl = gross(dl)
    fees = sum(o["fee"] * o["share"] for o in dl)
    parcels = sum(o["share"] for o in dl + rt)
    after = None
    if rate is not None:
        after = round(gross_dl + fees - rate * parcels)
    done = len(dl) + len(rt)
    open_ = [o for o in real if o["ls"] not in ("Delivered", "Returned")]
    # The bridge from the period's gross profit (all real orders) to "after delivery" (finished parcels
    # only): the open orders' profit is not lost, it lands when they are delivered; the returned ones earn
    # nothing but still cost a courier trip. Most Souk orders ship free (fee 0 above ~129 MAD).
    return {"delivered": len(dl), "returned": len(rt), "moving": len(moving), "waiting": waiting,
            "rate": round(len(dl) / done * 100, 1) if done else None,
            "delivered_sales": round(sales), "gross_delivered": round(gross_dl),
            "fees": round(fees), "fees_net": round(fees), "free_shipping": sum(1 for o in dl if not o["fee"]),
            "parcels": round(parcels), "open": len(open_), "open_profit": round(gross(open_)),
            "returned_profit": round(gross(rt)),
            "courier_rate": rate, "courier_month": month,
            "courier_cost": round(rate * parcels) if rate is not None else None, "after_delivery": after}


def _funnel(d0, d1):
    rows = frappe.db.sql("""SELECT snapshot_date, total_views, add_to_carts, orders
                            FROM `tabSupplier Storefront Snapshot`
                            WHERE supplier = %s AND snapshot_date BETWEEN %s AND %s""", (VENDOR, d0, d1))
    return {str(d): (cint(v), cint(a), cint(o)) for d, v, a, o in rows}


def _morocco_by_day(d0, d1):
    """Item sales (VAT included, delivery fee out) of all real Morocco orders, per day."""
    return {str(d): flt(v) for d, v in frappe.db.sql(
        f"""SELECT transaction_date, SUM(base_total) FROM `tabSales Order`
            WHERE {_ORDER_ALL} AND transaction_date BETWEEN %(a)s AND %(b)s AND NOT {_GONE}
            GROUP BY transaction_date""", {"co": CO, "junk": JUNK_ABOVE, "a": d0, "b": d1})}


def _product_rows(prods, orders_all, cur, last7, cost, bought, stock, spent, today):
    def agg(orders):
        out = {}
        for o in orders:
            if o["gone"]:
                continue
            for p, q, a in o["lines"]:
                x = out.setdefault(p, {"u": 0.0, "s": 0.0, "dl": 0.0, "rt": 0.0})
                x["u"] += q; x["s"] += a
                if o["ls"] == "Delivered":
                    x["dl"] += q
                elif o["ls"] == "Returned":
                    x["rt"] += q
        return out
    alls, per, wk = agg(orders_all), agg(cur), agg(last7)
    rows = []
    for p in prods:
        a = alls.get(p.pid, {"u": 0, "s": 0, "dl": 0, "rt": 0})
        c = cost.get(p.pid)
        net = a["s"]
        margin = round((net - c * a["u"]) / net * 100, 1) if c and net > 0 else None
        done = a["dl"] + a["rt"]
        drate = round(a["dl"] / done * 100) if done >= 5 else None
        pace = flt((wk.get(p.pid) or {}).get("u")) / 7
        left = stock.get(p.pid, 0)
        days_left = round(left / pace, 1) if pace > 0 else None
        live_days = date_diff(today, getdate(p.stage_at)) if p.stage == "live" and p.stage_at else None
        week_units = flt((wk.get(p.pid) or {}).get("u"))
        flags = []
        if margin is not None and margin < LOW_MARGIN and a["u"] >= MIN_UNITS:
            flags.append("low_margin")
        if week_units >= MIN_WEEK and (left <= 0 or (days_left is not None and days_left < STOCK_DAYS)):
            flags.append("restock")
        if p.stage == "live" and live_days is not None and live_days >= 7 and not (wk.get(p.pid) or {}).get("u"):
            flags.append("no_sales")
        if margin is not None and margin >= SCALE_MARGIN and (drate is None or drate >= 70) and a["u"] >= 2 * MIN_UNITS:
            flags.append("scale")
        rows.append({
            "sku": p.sku_base, "title": p.title, "stage": p.stage, "supplier": p.supplier,
            "unit_cost": round(c, 2) if c else None,
            "price": round(a["s"] / a["u"], 1) if a["u"] else None,
            "bought": round(flt(bought.get(p.pid))), "spent": round(flt(spent.get(p.pid))), "stock": round(left),
            "sold": round(a["u"]), "sales": round(a["s"]), "margin": margin,
            "sold_period": round(flt((per.get(p.pid) or {}).get("u"))),
            "sales_period": round(flt((per.get(p.pid) or {}).get("s"))),
            "per_day": round(pace, 1), "days_left": days_left,
            "delivered": round(a["dl"]), "returned": round(a["rt"]), "delivery_rate": drate,
            "live_days": live_days, "flags": flags,
        })
    rows.sort(key=lambda r: (-r["sales_period"], -r["sales"]))
    return rows


def _pipeline(stock, cost):
    stages = {s: int(n) for s, n in frappe.db.sql("SELECT stage, COUNT(*) FROM `tabLP Souk Product` GROUP BY stage")}
    picks = {s: int(n) for s, n in frappe.db.sql("SELECT status, COUNT(*) FROM `tabLP Souk Pick` GROUP BY status")}
    stock_value = sum(max(q, 0) * flt(cost.get(p)) for p, q in stock.items())
    return {"stages": stages, "picks": picks, "stock_value": round(stock_value),
            "stock_units": round(sum(max(q, 0) for q in stock.values()))}


def _cmp(cur, prev):
    if prev is None:
        return None
    return {"real": prev["real"], "sales": prev["sales"], "avg": prev["avg"], "profit": prev["profit"],
            "margin": prev["margin"],
            "pct_real": _pct(cur["real"], prev["real"]), "pct_sales": _pct(cur["sales"], prev["sales"]),
            "pct_avg": _pct(cur["avg"] or 0, prev["avg"] or 0) if prev["avg"] else None,
            "pct_profit": _pct(cur["profit"], prev["profit"]) if prev["profit"] > 0 else None}


def _build(key):
    prods = _products()
    if not prods:
        return {"empty": True}
    items = _items([p.pid for p in prods])
    if not items:
        return {"empty": True}
    today = _m_today()
    launch = str(min(getdate(p.creation) for p in prods))
    if key == "launch":
        d0, d1, p0, p1, live = launch, today, None, None, True
    else:
        d0, d1, p0, p1, live = _window(key)
    start = min(x for x in (launch, d0, p0) if x)
    orders = _orders(start, today, items)
    cost, bought, stock, spent = _supply(items, prods)

    cur = [o for o in orders if d0 <= o["d"] <= d1]
    prev = None
    if p0 and p1 >= launch:
        # a running day is held against the same hour a week before, not the full day
        until = str(add_days(now_datetime(), -7)) if key == "today" else "9999"
        prev = [o for o in orders if p0 <= o["d"] <= p1 and o["created"] <= until]
    head = _stats(cur, cost)
    prev_stats = _stats(prev, cost) if prev is not None else None
    # share of Morocco only over the days Souk existed: a window reaching before launch would dilute it
    mo = _morocco_by_day(max(d0, launch), d1)
    mo_sales = sum(mo.values())
    head["share"] = round(head["sales"] / mo_sales * 100, 1) if mo_sales else None

    # since launch, day by day: the growth line, the funnel, the share of Morocco
    days = [str(add_days(launch, i)) for i in range(date_diff(today, launch) + 1)]
    fn = _funnel(launch, today)
    mo_all = _morocco_by_day(launch, today)
    by_day = {}
    for o in orders:
        if o["d"] < launch or o["gone"]:
            continue
        x = by_day.setdefault(o["d"], [0, 0.0, 0.0])
        x[0] += 1; x[1] += o["amt"]
        x[2] += o["amt"] - sum(cost.get(p, 0) * q for p, q, _a in o["lines"])
    series = []
    for d in days:
        n, s, pr = by_day.get(d, (0, 0.0, 0.0))
        v, a, so = fn.get(d, (None, None, None))
        series.append({"d": d, "orders": n, "sales": round(s), "profit": round(pr),
                       "share": round(s / mo_all[d] * 100, 1) if mo_all.get(d) else None,
                       "views": v, "carts": a, "store_orders": so})
    fv = [fn[d] for d in fn if d0 <= d <= d1]
    views, carts, sorders = (sum(x[i] for x in fv) for i in range(3))
    # Shopify's snapshot lands a day late: no snapshot in the window is "not in yet", not zero visits
    if not fv:
        views = carts = sorders = None
    funnel = {"views": views, "carts": carts, "orders": sorders, "days": len(fv),
              "cart_rate": round(carts / views * 100, 1) if views else None,
              "cvr": round(sorders / views * 100, 2) if views else None}

    wk0 = str(add_days(today, -7))
    last7 = [o for o in orders if wk0 <= o["d"] < today]
    since = [o for o in orders if o["d"] >= launch]
    return {
        "key": key, "from": d0, "to": d1, "prev_from": p0, "prev_to": p1, "live": live,
        "launch": launch, "today": today, "vendor": VENDOR, "generated_at": str(now_datetime())[:16],
        "head": head, "prev": _cmp(head, prev_stats) if prev_stats else None,
        "delivery": _delivery(cur, cost),
        "funnel": funnel, "series": series,
        "products": _product_rows(prods, since, cur, last7, cost, bought, stock, spent, today),
        "pipeline": _pipeline(stock, cost),
        "thresholds": {"low_margin": LOW_MARGIN, "scale_margin": SCALE_MARGIN, "stock_days": STOCK_DAYS},
    }


@frappe.whitelist()
def get_souk(period="7d", fresh=0):
    """The Souk · Jcuisine tab: the chosen period (the partners page's periods plus
    `launch` = since the first Souk product), cached five minutes."""
    assert_partner_access()
    period = period if period in SOUK_PERIODS else "7d"
    return _cached(f"{CACHE_KEY}:{period}", lambda: _build(period), cint(fresh))
