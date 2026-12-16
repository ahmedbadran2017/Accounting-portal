"""Investors — capital, the venture their money trades in, and each one's share.

The deal (owner, 2026-09-14, confirmed for every investor 2026-12-16) is a
Mudaraba: the investor's money is traded in goods and the operator keeps half of
the profit on that money as the fee for running it. So:

* **Venture profit** is read straight from the ledger, month by month, once for
  everybody: net sales + shipping charged − cost of goods − courier − advertising.
  The operator's running costs (payroll, rent, software) are NOT charged: they
  are what the operator's half pays for. The 600.998 VAT return is not a sale
  and stays out.
* **An investor's slice** of a month is his capital ÷ the stock the money is
  held in (owner's choice: stock is the capital the business can actually hold).
  His capital is weighted by the days it was in during the month, so money that
  arrives or leaves mid-month earns only for the days it worked. The stock figure
  is a counted snapshot the team records (the ledger's stock carries phantom
  units), and each month uses the latest snapshot taken before it.
* **His amount** = Σ month profit × slice × (1 − operator's share). Cycles are
  per investor (each has his own length and start). A losing cycle is carried
  into the next one, or taken off capital, as his terms say.

Nothing is owed until a cycle is closed; closing freezes the figures in an
`Investor Cycle` record and can post the allocation journal. Payouts are journals
against his profit account. Every write goes through `_actions`.
"""
import json
import re
import calendar

import frappe
from frappe.utils import flt, nowdate, getdate, now_datetime

from accounting_portal.api import _actions
from accounting_portal.api._cache import cached
from accounting_portal.api.permissions import assert_portal_access, can_manage_users

SALES = "Justyol Morocco"
SRC = "Maslak LTD"
# The venture is read from January 2026. The 2025 books cannot carry it: Oct–Dec
# 2025 revenue was booked by monthly lump invoice and its cost was never
# corrected, so the ledger shows that quarter at −188K USD when the measured
# per-unit figures put it near +65K. 2025 is settled outside this screen.
VENTURE_FROM = "2026-01"
_TERMS_KEY = "ap_investor_terms"
_STOCK_KEY = "ap_investor_stock"
_CACHE = "ap_investors:"
_TTL = 1800

# what each line of the venture is made of — shown on the screen, so nobody has to
# guess which accounts sit behind a figure
_BUCKETS = {
    "sales": (SALES, ("600.002",), True),
    "shipping": (SALES, ("600.903",), True),
    "cogs": (SALES, ("71.801", "71.999", "71.002.501"), False),
    "courier": (SALES, ("770.07.004", "770.07.005", "770.07.008"), False),
    "ads": (SALES, ("760.01.001", "760.01.999", "760.01.005"), False),
    "ads_src": (SRC, ("760.01.001", "760.01.005"), False),
}

# The counted stock of 31 Dec 2025, valued location by location in its own
# currency — the only snapshot taken so far. More are added from the screen.
_DEFAULT_STOCK = [{
    "date": "2025-12-31", "stock_usd": 493279,
    "source": "STOCK VALUATION 2025.xlsx — each location counted in its own currency",
    "detail": [
        {"location": "Justyol Morocco", "usd": 342016},
        {"location": "Maslak, Turkey", "usd": 10303},
        {"location": "Justyol China", "usd": 54466},
        {"location": "In transit", "usd": 86494},
    ],
}]


# ── small helpers ───────────────────────────────────────────────────────────

def _months(m0, m1):
    out, y, m = [], int(m0[:4]), int(m0[5:7])
    y1, mm1 = int(m1[:4]), int(m1[5:7])
    while (y, m) <= (y1, mm1):
        out.append(f"{y}-{m:02d}")
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def _month_end(m):
    y, mm = int(m[:4]), int(m[5:7])
    return f"{m}-{calendar.monthrange(y, mm)[1]:02d}"


def _next_month(m):
    y, mo = int(m[:4]), int(m[5:7])
    return f"{y + (mo == 12)}-{1 if mo == 12 else mo + 1:02d}"


def _this_month():
    return nowdate()[:7]


def _rate(ccy, m):
    """Units of `ccy` per USD at the end of month `m` (Currency Exchange)."""
    if not ccy or ccy == "USD":
        return 1.0
    # frappe.local is a werkzeug Local: it has no __dict__, so the memo is set as an attribute
    memo = getattr(frappe.local, "ap_inv_rates", None)
    if memo is None:
        memo = frappe.local.ap_inv_rates = {}
    k = (ccy, m)
    if k in memo:
        return memo[k]
    r = frappe.db.sql(
        """SELECT exchange_rate FROM `tabCurrency Exchange`
           WHERE from_currency='USD' AND to_currency=%s AND date <= %s
           ORDER BY date DESC LIMIT 1""", (ccy, _month_end(m)))
    if not r:  # before the first recorded rate: the earliest one is the closest truth
        r = frappe.db.sql(
            """SELECT exchange_rate FROM `tabCurrency Exchange`
               WHERE from_currency='USD' AND to_currency=%s ORDER BY date LIMIT 1""", (ccy,))
    v = flt(r[0][0]) if r else 0.0
    memo[k] = v
    return v


def _usd(amount, ccy, m):
    r = _rate(ccy, m)
    return flt(amount) / r if r else 0.0


def _co_ccy(company):
    return frappe.db.get_value("Company", company, "default_currency") or "USD"


def _display_name(account_name):
    s = account_name or ""
    s = re.sub(r"(?i)\b(as\s+investor|investor\s+via|investor)\b", " ", s)
    s = re.sub(r"(?i)\s*-?\s*(\d{1,2}-\d{1,2}-\d{2,4}|[A-Z]{3}\s+\d{1,2},\s*\d{2,4})\s*$", "", s.strip())
    s = re.sub(r"\s*-\s*J[HMC]H?\s*$", "", s.strip())
    s = re.sub(r"\s+", " ", s).strip(" -")
    if s.isupper() and s.isascii():
        s = s.title()
    return s or account_name


def _terms_all():
    try:
        return json.loads(frappe.db.get_default(_TERMS_KEY) or "{}") or {}
    except Exception:
        return {}


def bust():
    try:
        frappe.cache().delete_keys(_CACHE)
    except Exception:
        pass


# ── the venture, month by month ─────────────────────────────────────────────

def _venture_raw(m0, m1):
    d0, d1 = f"{m0}-01", _month_end(m1)
    by = {m: {**{k: 0.0 for k in _BUCKETS}, "_norate": 0} for m in _months(m0, m1)}
    for company in (SALES, SRC):
        keys = [k for k, (co, _p, _c) in _BUCKETS.items() if co == company]
        parts, sel, likes = [], [], []
        for key in keys:
            _co, prefixes, credit = _BUCKETS[key]
            col = "g.credit-g.debit" if credit else "g.debit-g.credit"
            cond = " OR ".join(["g.account LIKE %s"] * len(prefixes))
            parts.append(f"SUM(CASE WHEN ({cond}) THEN {col} ELSE 0 END) AS `{key}`")
            sel += [p + "%" for p in prefixes]
            likes += [p + "%" for p in prefixes]
        where = " OR ".join(["g.account LIKE %s"] * len(likes))
        rows = frappe.db.sql(
            f"""SELECT DATE_FORMAT(g.posting_date, '%%Y-%%m') AS m, {", ".join(parts)}
                FROM `tabGL Entry` g
                WHERE g.company=%s AND g.is_cancelled=0
                  AND g.posting_date BETWEEN %s AND %s AND ({where})
                GROUP BY m""",
            tuple(sel + [company, d0, d1] + likes), as_dict=True)
        ccy = _co_ccy(company)
        for r in rows:
            if r.m in by:
                if ccy != "USD" and not _rate(ccy, r.m):
                    by[r.m]["_norate"] = 1
                for key in keys:
                    by[r.m][key] += _usd(flt(r.get(key)), ccy, r.m)
    return by


def _venture(m0=VENTURE_FROM, m1=None):
    m1 = m1 or _this_month()

    def build():
        raw = _venture_raw(m0, m1)
        now = _this_month()
        rows, ads_seen = [], []
        for m in _months(m0, m1):
            v = raw[m]
            ads = v["ads"] + v["ads_src"]
            profit = v["sales"] + v["shipping"] - v["cogs"] - v["courier"] - ads
            flags = []
            if m >= now:
                flags.append("open")
            if v["sales"] > 0 and v["courier"] <= 0:
                flags.append("courier_missing")
            recent = ads_seen[-3:]
            if recent and ads < 0.25 * (sum(recent) / len(recent)):
                flags.append("ads_low")
            if v["sales"] > 0 and v["cogs"] > 0.8 * v["sales"]:
                flags.append("cogs_high")
            if v["_norate"]:
                flags.append("rate_missing")
            if ads > 0:
                ads_seen.append(ads)
            rows.append({
                "month": m, "sales": round(v["sales"]), "shipping": round(v["shipping"]),
                "cogs": round(v["cogs"]), "courier": round(v["courier"]),
                "ads": round(ads), "ads_morocco": round(v["ads"]), "ads_maslak": round(v["ads_src"]),
                "profit": round(profit), "rate_mad": _rate("MAD", m),
                "flags": flags, "ready": not ({"open", "courier_missing", "ads_low", "rate_missing"} & set(flags)),
            })
        return rows

    return cached(f"{_CACHE}venture:{m0}:{m1}", _TTL, build)


# ── the stock the money is held in ──────────────────────────────────────────

def _stock_snapshots():
    snaps = None
    raw = frappe.db.get_default(_STOCK_KEY)
    if raw:
        try:
            snaps = json.loads(raw)
        except Exception:
            snaps = None
    if not snaps:
        legacy = frappe.db.get_default("ap_investor_capital")
        if legacy:
            try:
                d = json.loads(legacy)
                snaps = [{"date": d.get("date"), "stock_usd": flt(d.get("stock_usd")),
                          "source": d.get("source"), "detail": d.get("detail") or []}]
            except Exception:
                snaps = None
    snaps = snaps or [dict(s) for s in _DEFAULT_STOCK]
    return sorted([s for s in snaps if flt(s.get("stock_usd")) > 0 and s.get("date")],
                  key=lambda s: s["date"])


def _stock_for(m, snaps):
    """The latest snapshot taken before month `m` starts (the earliest one if none)."""
    pick = None
    for s in snaps:
        if s["date"] < f"{m}-01":
            pick = s
    return pick or (snaps[0] if snaps else None)


# ── one investor ────────────────────────────────────────────────────────────

def _accounts():
    return frappe.db.sql(
        """SELECT a.name, a.company, a.account_name, a.account_currency
           FROM `tabAccount` a
           WHERE a.is_group=0 AND a.account_number LIKE '400.%%'
             AND a.account_name NOT LIKE '%%PROFIT%%'
             AND EXISTS (SELECT 1 FROM `tabGL Entry` g WHERE g.account=a.name AND g.is_cancelled=0)
           ORDER BY a.name""", as_dict=True)


def _profit_account(acc):
    """The account his profit and drawings run through, found by his name:
    a liability in the same company with his name and 'PROFIT' in it."""
    name = _display_name(acc.account_name).upper().strip()
    if len(name) < 4:
        return None
    # the whole name as a word, never a fragment: "ALI" must not pick "KHALID … PROFIT"
    pat = re.compile(r"(?<![A-Z])" + re.escape(name) + r"(?![A-Z])")
    hits = [a.name for a in frappe.db.sql(
            """SELECT name, account_name FROM `tabAccount`
               WHERE company=%s AND is_group=0 AND root_type='Liability'
                 AND account_name LIKE '%%PROFIT%%'""", (acc.company,), as_dict=True)
            if pat.search((a.account_name or "").upper())]
    return hits[0] if len(hits) == 1 else None


def _first_credit(account):
    d = frappe.db.sql(
        """SELECT MIN(posting_date) FROM `tabGL Entry`
           WHERE account=%s AND is_cancelled=0 AND credit>0""", (account,))[0][0]
    return str(d)[:10] if d else None


def _default_start(account):
    """His first month in the venture: January 2026 if his money was already in,
    otherwise the month it came in (a 2025 balance that netted to zero does not count)."""
    before = flt(frappe.db.sql(
        """SELECT SUM(credit_in_account_currency - debit_in_account_currency) FROM `tabGL Entry`
           WHERE account=%s AND is_cancelled=0 AND posting_date < %s""",
        (account, f"{VENTURE_FROM}-01"))[0][0])
    if before > 0.01:
        return f"{VENTURE_FROM}-01"
    d = frappe.db.sql(
        """SELECT MIN(posting_date) FROM `tabGL Entry`
           WHERE account=%s AND is_cancelled=0 AND credit>0 AND posting_date >= %s""",
        (account, f"{VENTURE_FROM}-01"))[0][0]
    return (str(d)[:7] if d else VENTURE_FROM) + "-01"


def _first_closed(account):
    d = frappe.db.sql("""SELECT MIN(date_from) FROM `tabInvestor Cycle` WHERE investor_account=%s""",
                      (account,))[0][0]
    return str(d)[:10] if d else None


def _terms(acc, saved=None):
    saved = saved if saved is not None else (_terms_all().get(acc.name) or {})
    if saved and "deal" not in saved and "loss_mode" not in saved:
        saved = {}  # written by the old investors screen in another shape: not his terms
    # once a cycle is closed, its first day anchors the cycles — a back-dated capital
    # entry must not shift the boundaries under a frozen cycle
    start = saved.get("start") or _first_closed(acc.name) or _default_start(acc.name)
    start = max(str(start)[:7], VENTURE_FROM) + "-01"
    # the last month the agreement runs (inclusive); none = open-ended
    end = str(saved.get("end"))[:7] + "-01" if saved.get("end") else None
    if end and end < start:
        end = None
    return {
        "configured": bool(saved),
        "display_name": saved.get("display_name") or _display_name(acc.account_name),
        "deal": saved.get("deal") or "mudaraba",
        "operator_pct": flt(saved.get("operator_pct")) if saved.get("operator_pct") not in (None, "") else 50.0,
        "cycle_months": int(saved.get("cycle_months") or 3),
        "start": start[:7] + "-01",
        "end": end,
        "loss_mode": saved.get("loss_mode") or "carry",
        "profit_account": saved.get("profit_account") or _profit_account(acc),
        "distribution_account": saved.get("distribution_account") or None,
        "note": saved.get("note") or "",
        "updated_by": saved.get("updated_by"), "updated_on": saved.get("updated_on"),
    }


def _moves(account):
    return frappe.db.sql(
        """SELECT posting_date, voucher_type, voucher_no, remarks,
                  credit_in_account_currency - debit_in_account_currency AS amt
           FROM `tabGL Entry` WHERE account=%s AND is_cancelled=0
           ORDER BY posting_date, creation""", (account,), as_dict=True)


def _avg_balance(moves, m):
    """Capital that was actually working during month `m`, weighted by days."""
    days = calendar.monthrange(int(m[:4]), int(m[5:7]))[1]
    start, bal = f"{m}-01", 0.0
    for mv in moves:
        d = str(mv.posting_date)[:10]
        if d < start:
            bal += flt(mv.amt)
        elif d[:7] == m:
            bal += flt(mv.amt) * (days - int(d[8:10]) + 1) / days
    return bal


def _cycles_of(terms, months_rows):
    """Cut the investor's months into his cycles, from his start, N months each."""
    n = max(1, int(terms["cycle_months"]))
    ms = [r["month"] for r in months_rows]
    out = []
    for i in range(0, len(ms), n):
        chunk = ms[i:i + n]
        # the agreement's last month closes its final cycle even if it is shorter
        last = bool(terms.get("end")) and chunk[-1] == terms["end"][:7]
        out.append({"from": chunk[0] + "-01", "to": _month_end(chunk[-1]), "months": chunk,
                    "complete": len(chunk) == n or last})
    return out


def _booking(rec):
    """Where a closed cycle stands in the ledger: the submitted entry that books it
    (linked on the record, or posted later through the approval gate) and whether a
    booking is still waiting for an approver."""
    je = None
    if rec.journal_entry and frappe.db.get_value("Journal Entry", rec.journal_entry, "docstatus") == 1:
        je = rec.journal_entry
    pending = False
    for a in frappe.get_all(_actions.APA, filters={"reference_doctype": "Investor Cycle",
                                                   "reference_name": rec.name,
                                                   "dedupe_key": ("like", "invcyc:%")},
                            fields=["status", "voucher_no"]):
        if a.status in ("Proposed", "Approved"):
            pending = True
        elif a.status == "Posted" and a.voucher_no and not je and \
                frappe.db.get_value("Journal Entry", a.voucher_no, "docstatus") == 1:
            je = a.voucher_no
    return {"je": je, "pending": pending and not je}


def _calc(acc, venture=None, snaps=None, saved=None):
    """Everything about one investor, in USD unless named otherwise."""
    venture = venture if venture is not None else _venture()
    snaps = snaps if snaps is not None else _stock_snapshots()
    t = _terms(acc, saved)
    ccy = acc.account_currency or _co_ccy(acc.company)
    moves = _moves(acc.name)
    capital = sum(flt(m.amt) for m in moves)
    now = _this_month()

    closed = {str(c.date_from): c for c in frappe.get_all(
        "Investor Cycle", filters={"investor_account": acc.name},
        fields=["name", "date_from", "date_to", "status", "amount_usd", "gross_share_usd",
                "carry_in_usd", "carry_out_usd", "journal_entry", "approved_on", "approved_by",
                "amount_deal", "note", "venture_profit_usd", "snapshot"])}
    booking = {rec.name: _booking(rec) for rec in closed.values()}
    booked = {b["je"] for b in booking.values() if b["je"]}

    pa = t["profit_account"]
    pa_ccy = frappe.db.get_value("Account", pa, "account_currency") if pa else None
    draws = []
    if pa:
        for r in frappe.db.sql(
                """SELECT posting_date, voucher_type, voucher_no, remarks,
                          debit_in_account_currency - credit_in_account_currency AS amt
                   FROM `tabGL Entry` WHERE account=%s AND is_cancelled=0
                   ORDER BY posting_date, creation""", (pa,), as_dict=True):
            # a credit on the profit account is a cycle being booked to him, not a drawing
            if r.voucher_no in booked:
                continue
            m = str(r.posting_date)[:7]
            draws.append({"date": str(r.posting_date)[:10], "voucher": r.voucher_no,
                          "voucher_type": r.voucher_type, "amount": round(flt(r.amt), 2),
                          "usd": round(_usd(r.amt, pa_ccy, m), 2), "note": (r.remarks or "")[:140]})

    op = flt(t["operator_pct"]) / 100.0
    loan = t["deal"] == "loan"
    months = []
    for v in venture:
        if v["month"] < t["start"][:7] or (t["end"] and v["month"] > t["end"][:7]):
            continue
        snap = _stock_for(v["month"], snaps)
        stock = flt(snap["stock_usd"]) if snap else 0.0
        cap_usd = _usd(_avg_balance(moves, v["month"]), ccy, v["month"])
        share = 0.0 if loan or not stock else min(max(cap_usd / stock, 0.0), 1.0)
        gross = v["profit"] * share
        months.append({
            "month": v["month"], "profit": v["profit"], "capital_usd": round(cap_usd),
            "stock_usd": round(stock), "stock_date": snap["date"] if snap else None,
            "share_pct": round(share * 100, 2), "gross": round(gross, 2),
            "investor": round(gross * (1 - op), 2), "flags": v["flags"], "ready": v["ready"],
        })

    # a closed cycle shows the months exactly as they were frozen, so the statement's
    # months always add up to the frozen amount even if the books moved since
    frozen_profit = {}
    for rec in closed.values():
        try:
            snap_rows = (json.loads(rec.snapshot or "{}") or {}).get("months") or []
        except Exception:
            snap_rows = []
        for fr in snap_rows:
            for k, r in enumerate(months):
                if r["month"] == fr.get("month"):
                    months[k] = {**r, **fr, "frozen": True}
        frozen_profit[rec.name] = rec.venture_profit_usd
    cycles, carry = [], 0.0
    mrow = {r["month"]: r for r in months}
    for c in _cycles_of(t, months):
        rows = [mrow[m] for m in c["months"]]
        c_drawn = sum(d["usd"] for d in draws if c["from"] <= d["date"] <= c["to"])
        flags = sorted({f for r in rows for f in r["flags"]})
        rec = closed.get(c["from"])
        if rec:
            b = booking[rec.name]
            cycles.append({**c, "status": "posted" if b["je"] else "closed",
                           "record": rec.name, "journal_entry": b["je"],
                           "pending_approval": b["pending"],
                           "approved_by": rec.approved_by, "approved_on": str(rec.approved_on or "")[:16],
                           "note": rec.note,
                           "profit": round(flt(frozen_profit.get(rec.name))) if frozen_profit.get(rec.name) is not None
                           else round(sum(r["profit"] for r in rows)),
                           "gross": round(flt(rec.gross_share_usd), 2),
                           "carry_in": round(flt(rec.carry_in_usd), 2),
                           "amount": round(flt(rec.amount_usd), 2),
                           "carry_out": round(flt(rec.carry_out_usd), 2),
                           "drawn": round(c_drawn, 2), "flags": flags})
            carry = flt(rec.carry_out_usd)
            continue
        gross = sum(r["gross"] for r in rows)
        net = gross + carry
        if net >= 0:
            amount, carry_out = net * (1 - op), 0.0
        elif t["loss_mode"] == "capital":
            amount, carry_out = net, 0.0          # he bears the loss on his capital in full
        else:
            amount, carry_out = 0.0, net          # nothing paid; the loss waits for the next profit
        if not c["complete"] or any(m >= now for m in c["months"]):
            status = "open"
        elif all(r["ready"] for r in rows):
            status = "ready"
        else:
            status = "blocked"
        cycles.append({**c, "status": status, "record": None, "journal_entry": None,
                       "profit": round(sum(r["profit"] for r in rows)), "gross": round(gross, 2),
                       "carry_in": round(carry, 2), "amount": round(amount, 2),
                       "carry_out": round(carry_out, 2), "drawn": round(c_drawn, 2), "flags": flags})
        if status != "open":
            carry = carry_out

    earned_closed = sum(c["amount"] for c in cycles if c["status"] in ("closed", "posted"))
    earned_ready = sum(c["amount"] for c in cycles if c["status"] in ("ready", "blocked"))
    # drawings before his start were settled against the 2025 statement, not these cycles
    drawn_usd = sum(d["usd"] for d in draws if d["date"] >= t["start"])
    drawn_before = sum(d["usd"] for d in draws if d["date"] < t["start"])
    last_m = max(now, VENTURE_FROM)
    return {
        "account": acc.name, "company": acc.company, "account_name": acc.account_name,
        "name": t["display_name"], "currency": ccy,
        "capital": round(capital, 2), "capital_usd": round(_usd(capital, ccy, last_m), 2),
        "capital_in": round(sum(flt(m.amt) for m in moves if flt(m.amt) > 0), 2),
        "capital_out": round(-sum(flt(m.amt) for m in moves if flt(m.amt) < 0), 2),
        "first_date": _first_credit(acc.name),
        "last_movement": str(moves[-1].posting_date)[:10] if moves else None,
        "moves": [{"date": str(m.posting_date)[:10], "voucher": m.voucher_no,
                   "voucher_type": m.voucher_type, "amount": round(flt(m.amt), 2),
                   "note": (m.remarks or "")[:140]} for m in moves],
        "profit_account": pa, "profit_currency": pa_ccy,
        "draws": draws, "drawn_usd": round(drawn_usd, 2), "drawn_before_usd": round(drawn_before, 2),
        "terms": t, "months": months, "cycles": cycles,
        "earned_closed": round(earned_closed, 2), "earned_ready": round(earned_ready, 2),
        "open_so_far": round(sum(c["amount"] for c in cycles if c["status"] == "open"), 2),
        "balance_closed": round(earned_closed - drawn_usd, 2),
        "balance_if_closed": round(earned_closed + earned_ready - drawn_usd, 2),
        "rate_now": _rate(ccy, last_m),
        # past the agreement's last month, whatever capital is still in is owed back to him
        "ended": bool(t["end"]) and now > t["end"][:7],
        "ends_soon": bool(t["end"]) and now <= t["end"][:7] <= _next_month(now),
    }


def _get_acc(account):
    acc = frappe.db.get_value("Account", account,
                              ["name", "company", "account_name", "account_currency"], as_dict=True)
    if not acc or not str(frappe.db.get_value("Account", account, "account_number") or "").startswith("400."):
        frappe.throw("Unknown investor account")
    return acc


def _suspect_moves(inv):
    """Two equal capital movements a few days apart where one has no description:
    the shape a double-booked withdrawal takes."""
    out, mv = [], inv["moves"]
    for i, a in enumerate(mv):
        for b in mv[i + 1:]:
            if (getdate(b["date"]) - getdate(a["date"])).days > 3:
                break
            if abs(a["amount"] - b["amount"]) < 0.01 and (not a["note"] or not b["note"]):
                out.append({"account": inv["account"], "name": inv["name"],
                            "a": a["voucher"], "b": b["voucher"], "date_a": a["date"],
                            "date_b": b["date"], "amount": b["amount"], "currency": inv["currency"]})
    return out


# ── endpoints ───────────────────────────────────────────────────────────────

@frappe.whitelist()
def investor_list():
    """Every investor, his capital in its own currency, what he drew and is owed."""
    assert_portal_access()
    venture = _venture()
    snaps = _stock_snapshots()
    saved = _terms_all()
    invs = [_calc(a, venture, snaps, saved.get(a.name) or {}) for a in _accounts()]
    invs.sort(key=lambda r: -abs(r["capital_usd"]))

    closed_months = [v for v in venture if "open" not in v["flags"]]
    alerts = []
    for v in closed_months[-3:]:
        if "courier_missing" in v["flags"]:
            alerts.append({"kind": "courier_missing", "month": v["month"]})
        if "ads_low" in v["flags"]:
            alerts.append({"kind": "ads_low", "month": v["month"], "ads": v["ads"]})
    ending = [{"name": i["name"], "account": i["account"], "end": i["terms"]["end"],
               "capital": i["capital"], "currency": i["currency"], "ended": i["ended"]}
              for i in invs if (i["ended"] and abs(i["capital"]) > 0.01) or i["ends_soon"]]
    if ending:
        alerts.append({"kind": "agreement_end", "items": ending})
    unset = [i["name"] for i in invs if not i["terms"]["configured"]]
    if unset:
        alerts.append({"kind": "terms_unset", "names": unset})
    for i in invs:
        for s in _suspect_moves(i):
            alerts.append({"kind": "suspect_move", **s})
    if snaps and closed_months:
        last = snaps[-1]["date"]
        if (getdate(_month_end(closed_months[-1]["month"])) - getdate(last)).days > 200:
            alerts.append({"kind": "stock_old", "date": last})

    ready = [v for v in venture if v["ready"]]
    by_ccy = {}
    for i in invs:
        by_ccy[i["currency"]] = round(by_ccy.get(i["currency"], 0) + i["capital"], 2)
    keep = ("account", "company", "name", "currency", "capital", "capital_usd", "capital_in",
            "capital_out", "first_date", "last_movement", "drawn_usd", "earned_closed",
            "earned_ready", "balance_closed", "balance_if_closed", "profit_account")
    rows = []
    for i in invs:
        r = {k: i[k] for k in keep}
        r.update({"terms_set": i["terms"]["configured"], "cycle_months": i["terms"]["cycle_months"],
                  "start": i["terms"]["start"], "end": i["terms"]["end"], "ended": i["ended"],
                  "deal": i["terms"]["deal"],
                  "last_cycle": next((c for c in reversed(i["cycles"]) if c["status"] != "open"), None),
                  "draw_count": len(i["draws"]),
                  "last_draw": i["draws"][-1]["date"] if i["draws"] else None})
        rows.append(r)
    y = f"{_this_month()[:4]}"
    return {
        "investors": rows,
        "totals": {
            "capital_by_currency": by_ccy,
            "capital_usd": round(sum(i["capital_usd"] for i in invs), 2),
            "drawn_usd": round(sum(i["drawn_usd"] for i in invs), 2),
            "earned_closed": round(sum(i["earned_closed"] for i in invs), 2),
            "earned_ready": round(sum(i["earned_ready"] for i in invs), 2),
            "balance_closed": round(sum(i["balance_closed"] for i in invs), 2),
            "any_closed": any(c["status"] in ("closed", "posted") for i in invs for c in i["cycles"]),
            "last_ready_month": ready[-1]["month"] if ready else None,
        },
        "venture_year": {
            "year": y,
            "months": [v["month"] for v in venture if v["month"].startswith(y) and v["ready"]],
            "profit": sum(v["profit"] for v in venture if v["month"].startswith(y) and v["ready"]),
        },
        "stock": snaps,
        "alerts": alerts,
        "can_manage": can_manage_users(),
    }


@frappe.whitelist()
def venture_profit():
    """The venture every investor shares in, month by month, in USD."""
    assert_portal_access()
    accounts = {k: {"company": co, "prefixes": list(p)} for k, (co, p, _c) in _BUCKETS.items()}
    return {"months": _venture(), "accounts": accounts, "stock": _stock_snapshots(),
            "can_manage": can_manage_users()}


@frappe.whitelist()
def investor_statement(account=None):
    """One investor in full: capital, drawings, his months and his cycles."""
    assert_portal_access()
    if not account:
        frappe.throw("account required")
    inv = _calc(_get_acc(account))
    inv["suspect"] = _suspect_moves(inv)
    inv["stock"] = _stock_snapshots()
    inv["can_manage"] = can_manage_users()
    return inv


@frappe.whitelist()
def set_investor_terms(account=None, terms=None):
    """Record what was agreed with one investor. Super Admin only."""
    if not can_manage_users():
        frappe.throw("Restricted to the Super Admin", frappe.PermissionError)
    acc = _get_acc(account)
    t = frappe.parse_json(terms) if isinstance(terms, str) else (terms or {})
    deal = t.get("deal") or "mudaraba"
    if deal not in ("mudaraba", "loan"):
        frappe.throw("deal must be mudaraba or loan")
    op = 50.0 if t.get("operator_pct") in (None, "") else flt(t.get("operator_pct"))
    if not 0 <= op <= 100:
        frappe.throw("The operator's share must be between 0 and 100")
    n = int(flt(t.get("cycle_months") or 3))
    if not 1 <= n <= 12:
        frappe.throw("A cycle is between 1 and 12 months")
    loss = t.get("loss_mode") or "carry"
    if loss not in ("carry", "capital"):
        frappe.throw("loss_mode must be carry or capital")
    for f in ("profit_account", "distribution_account"):
        if t.get(f) and frappe.db.get_value("Account", t[f], "company") != acc.company:
            frappe.throw(f"{t[f]} is not in {acc.company}")
    start_m = max(str(t.get("start"))[:7], VENTURE_FROM) if t.get("start") else None
    end_m = str(t.get("end"))[:7] if t.get("end") else None
    if end_m and not re.match(r"^\d{4}-\d{2}$", end_m):
        frappe.throw("The end must be a month (YYYY-MM)")
    cur = _terms(acc)
    if end_m and end_m < (start_m or cur["start"][:7]):
        frappe.throw("The agreement cannot end before it starts")
    last_closed = frappe.db.sql("""SELECT MAX(date_to) FROM `tabInvestor Cycle` WHERE investor_account=%s""",
                                (account,))[0][0]
    if end_m and last_closed and end_m < str(last_closed)[:7]:
        frappe.throw(f"A cycle up to {last_closed} is already closed: reopen it before ending the agreement earlier")
    if frappe.get_all("Investor Cycle", filters={"investor_account": account}, limit=1) and (
            max(str(t.get("start") or cur["start"])[:7], VENTURE_FROM) != cur["start"][:7]
            or n != cur["cycle_months"]):
        frappe.throw("He already has closed cycles: reopen them before moving his start or cycle length")
    rec = {
        "display_name": (t.get("display_name") or "").strip() or None,
        "deal": deal, "operator_pct": op, "cycle_months": n,
        "start": (start_m + "-01") if start_m else None,
        "end": (end_m + "-01") if end_m else None,
        "loss_mode": loss,
        "profit_account": t.get("profit_account") or None,
        "distribution_account": t.get("distribution_account") or None,
        "note": (t.get("note") or "")[:500],
        "updated_by": frappe.session.user, "updated_on": str(now_datetime())[:16],
    }
    allt = _terms_all()
    before = allt.get(account)
    allt[account] = rec
    frappe.db.set_default(_TERMS_KEY, json.dumps(allt))
    _actions.record("Set Investor Terms", acc.company, reference_doctype="Account",
                    reference_name=account, payload=json.dumps({"before": before, "after": rec}),
                    notes=f"Investor terms · {rec['display_name'] or _display_name(acc.account_name)}")
    frappe.db.commit()
    bust()
    return _terms(acc, rec)


@frappe.whitelist()
def set_stock_snapshot(date=None, stock_usd=None, source=None, remove=0):
    """Add, replace or remove a counted-stock snapshot. Super Admin only."""
    if not can_manage_users():
        frappe.throw("Restricted to the Super Admin", frappe.PermissionError)
    if not date:
        frappe.throw("date required")
    date = str(getdate(date))
    removing = bool(int(remove or 0))
    snaps = [s for s in _stock_snapshots() if s["date"] != date]
    if not removing:
        if flt(stock_usd) <= 0:
            frappe.throw("The stock value must be above zero")
        snaps.append({"date": date, "stock_usd": flt(stock_usd),
                      "source": (source or "counted stock")[:200], "detail": []})
    if not snaps:
        frappe.throw("At least one stock snapshot must remain")
    frappe.db.set_default(_STOCK_KEY, json.dumps(sorted(snaps, key=lambda s: s["date"])))
    _actions.record("Set Investor Stock", SALES,
                    notes=(f"Stock snapshot {date} removed" if removing
                           else f"Stock snapshot {date}: {flt(stock_usd):,.0f} USD"))
    frappe.db.commit()
    bust()
    return _stock_snapshots()


@frappe.whitelist()
def stock_in_books(date=None):
    """What the ledgers carry as stock on a date, in USD — a reference while
    entering a counted figure, never used in the calculation."""
    assert_portal_access()
    date = str(getdate(date or nowdate()))
    out = []
    for co in (SALES, SRC, "Justyol China"):
        v = flt(frappe.db.sql(
            """SELECT SUM(g.debit-g.credit) FROM `tabGL Entry` g
               JOIN `tabAccount` a ON a.name=g.account
               WHERE g.company=%s AND g.is_cancelled=0 AND a.account_type='Stock'
                 AND g.posting_date <= %s""", (co, date))[0][0])
        ccy = _co_ccy(co)
        out.append({"company": co, "currency": ccy, "amount": round(v),
                    "usd": round(_usd(v, ccy, date[:7]))})
    return {"date": date, "rows": out}


def _find_cycle(inv, date_from):
    for c in inv["cycles"]:
        if c["from"] == str(getdate(date_from)):
            return c
    frappe.throw("No such cycle for this investor")


@frappe.whitelist()
def close_cycle(account=None, date_from=None, note=None):
    """Freeze one cycle's figures. Nothing is owed on a cycle until this is done."""
    if not can_manage_users():
        frappe.throw("Restricted to the Super Admin", frappe.PermissionError)
    acc = _get_acc(account)
    # one close at a time per investor (two tabs, two admins), on figures read now
    frappe.db.sql("SELECT name FROM `tabAccount` WHERE name=%s FOR UPDATE", (acc.name,))
    if frappe.db.exists("Investor Cycle", {"investor_account": acc.name, "date_from": str(getdate(date_from))}):
        frappe.throw("This cycle is already closed")
    bust()
    inv = _calc(acc)
    c = _find_cycle(inv, date_from)
    if c["status"] in ("closed", "posted"):
        frappe.throw("This cycle is already closed")
    if c["status"] == "open":
        frappe.throw("This cycle still has months that are not finished")
    earlier = [x for x in inv["cycles"] if x["from"] < c["from"] and x["status"] in ("ready", "blocked")]
    if earlier:
        frappe.throw(f"Close the earlier cycle first ({earlier[0]['from']} → {earlier[0]['to']}): "
                     "a loss carried from it changes this one")
    rows = [m for m in inv["months"] if m["month"] in c["months"]]
    rate = _rate(inv["currency"], c["months"][-1])
    doc = frappe.get_doc({
        "doctype": "Investor Cycle", "investor_account": acc.name, "company": acc.company,
        "date_from": c["from"], "date_to": c["to"], "status": "Approved",
        "venture_profit_usd": c["profit"], "gross_share_usd": c["gross"],
        "carry_in_usd": c["carry_in"], "operator_pct": inv["terms"]["operator_pct"],
        "amount_usd": c["amount"], "carry_out_usd": c["carry_out"],
        "amount_deal": round(c["amount"] * rate, 2), "deal_currency": inv["currency"],
        "drawn_usd": c["drawn"], "approved_by": frappe.session.user, "approved_on": now_datetime(),
        "note": (note or "")[:1000],
        "snapshot": json.dumps({"months": rows, "terms": inv["terms"], "flags": c["flags"]}),
    })
    doc.insert(ignore_permissions=True)
    _actions.record("Close Investor Cycle", acc.company, reference_doctype="Investor Cycle",
                    reference_name=doc.name, amount=abs(c["amount"]),
                    notes=f"{inv['name']} · {c['from']} → {c['to']} · {c['amount']:,.2f} USD")
    frappe.db.commit()
    bust()
    return {"record": doc.name, "amount": c["amount"]}


@frappe.whitelist()
def reopen_cycle(name=None):
    """Undo a close that is not booked in the ledger."""
    if not can_manage_users():
        frappe.throw("Restricted to the Super Admin", frappe.PermissionError)
    doc = frappe.get_doc("Investor Cycle", name)
    later = frappe.get_all("Investor Cycle", filters={"investor_account": doc.investor_account,
                                                      "date_from": (">", doc.date_from)}, limit=1)
    if later:
        frappe.throw("Reopen the later cycles first: they carry this one's result")
    b = _booking(doc)
    if b["je"]:
        frappe.throw(f"Cancel {b['je']} first — the allocation is already in the ledger")
    if b["pending"]:
        frappe.throw("Its booking is waiting for approval — reject it first, then reopen")
    _actions.record("Reopen Investor Cycle", doc.company, reference_doctype="Investor Cycle",
                    reference_name=doc.name, notes=f"{doc.investor_account} · {doc.date_from}")
    frappe.delete_doc("Investor Cycle", doc.name, ignore_permissions=True)
    frappe.db.commit()
    bust()
    return {"ok": True}


def _same_ccy_or_throw(a, b):
    ca = frappe.db.get_value("Account", a, "account_currency")
    cb = frappe.db.get_value("Account", b, "account_currency")
    if ca != cb:
        frappe.throw(f"{a} is in {ca} and {b} is in {cb}: pick two accounts in the same currency")
    return ca


@frappe.whitelist()
def post_cycle(name=None):
    """Book a closed cycle: Dr profit distribution / Cr the investor's profit account."""
    if not can_manage_users():
        frappe.throw("Restricted to the Super Admin", frappe.PermissionError)
    from accounting_portal.api.accountant import JE_ACTION
    doc = frappe.get_doc("Investor Cycle", name)
    b = _booking(doc)
    if b["je"]:
        frappe.throw(f"Already booked as {b['je']}")
    if b["pending"]:
        frappe.throw("Its booking is already waiting for approval")
    # a cancelled entry is history: a new booking gets a new key, or the gateway
    # would hand back the cancelled one without posting
    prior = doc.journal_entry or ""
    if flt(doc.amount_usd) <= 0:
        frappe.throw("Nothing to book: this cycle gives him no profit")
    acc = _get_acc(doc.investor_account)
    t = _terms(acc)
    pa, da = t["profit_account"], t["distribution_account"]
    if not (pa and da):
        frappe.throw("Set his profit account and the distribution account in his terms first")
    ccy = _same_ccy_or_throw(da, pa)
    amount = round(flt(doc.amount_usd) * _rate(ccy, str(doc.date_to)[:7]), 2)
    remark = f"Investor profit {doc.date_from} → {doc.date_to} · {t['display_name']}"
    da_line = {"account": da, "debit": amount, "credit": 0}
    if frappe.db.get_value("Account", da, "report_type") == "Profit and Loss":
        da_line["cost_center"] = frappe.get_cached_value("Company", acc.company, "cost_center")
    res = _actions.execute(
        JE_ACTION, acc.company, "invcyc:" + _actions.digest(f"{doc.name}:{prior}"),
        payload={"posting_date": str(doc.date_to), "remark": remark, "lines": [
            da_line,
            {"account": pa, "debit": 0, "credit": amount}]},
        amount=amount, reference_doctype="Investor Cycle", reference_name=doc.name, notes=remark)
    if res.get("status") == "Posted" and res.get("voucher_no"):
        doc.db_set("journal_entry", res["voucher_no"])
        doc.db_set("status", "Posted")
        frappe.db.commit()
    bust()
    return res


@frappe.whitelist()
def record_payout(account=None, amount=None, bank_account=None, posting_date=None, note=None):
    """Pay an investor: Dr his profit account / Cr the bank, in the profit account's currency."""
    if not can_manage_users():
        frappe.throw("Restricted to the Super Admin", frappe.PermissionError)
    from accounting_portal.api.accountant import JE_ACTION
    acc = _get_acc(account)
    t = _terms(acc)
    pa = t["profit_account"]
    if not pa:
        frappe.throw("He has no profit account — set one in his terms")
    if not bank_account:
        frappe.throw("Pick the bank or cash account it was paid from")
    if frappe.db.get_value("Account", bank_account, "company") != acc.company:
        frappe.throw(f"{bank_account} is not in {acc.company}")
    _same_ccy_or_throw(bank_account, pa)
    amount = round(flt(amount), 2)
    if amount <= 0:
        frappe.throw("Amount must be above zero")
    date = str(getdate(posting_date or nowdate()))
    remark = (f"Investor payout · {t['display_name']}" + (f" · {note}" if note else ""))[:140]
    res = _actions.execute(
        JE_ACTION, acc.company,
        "invpay:" + _actions.digest(f"{acc.name}:{date}:{amount}:{bank_account}"),
        payload={"posting_date": date, "remark": remark, "lines": [
            {"account": pa, "debit": amount, "credit": 0},
            {"account": bank_account, "debit": 0, "credit": amount}]},
        amount=amount, reference_doctype="Account", reference_name=acc.name, notes=remark)
    bust()
    return res


@frappe.whitelist()
def account_choices(account=None):
    """Accounts the terms and payout forms can pick from, in the investor's company."""
    assert_portal_access()
    acc = _get_acc(account)
    rows = frappe.db.sql(
        """SELECT name, account_currency AS currency, root_type, IFNULL(account_type,'') AS type
           FROM `tabAccount` WHERE company=%s AND is_group=0 AND disabled=0
             AND (root_type IN ('Liability','Equity','Expense') OR account_type IN ('Bank','Cash'))
           ORDER BY name""", (acc.company,), as_dict=True)
    return {
        "profit": [r for r in rows if r.root_type in ("Liability", "Equity")],
        # the side debited when a cycle is booked: an equity distribution or a profit-share expense
        "distribution": [r for r in rows if r.root_type in ("Equity", "Expense")],
        "bank": [r for r in rows if r.type in ("Bank", "Cash")],
    }
