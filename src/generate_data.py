"""Generate a synthetic sales dataset for a B2B / B2G technology company.

Everything here is made up. Names, numbers and competitors are fictional.
The point is to have realistic-looking data to show the reports a sales
operations team runs: pipeline, forecast, win/loss, tenders and collections.

Run:  python src/generate_data.py
"""
from datetime import date, timedelta
from pathlib import Path
import random

import numpy as np
import pandas as pd

SEED = 42
AS_OF = date(2025, 11, 20)          # "today" in the dataset (week 8 of Q4 2025)
OUT = Path(__file__).resolve().parents[1] / "data"

SEGMENTS = {"Government": 0.32, "Law Enforcement": 0.28, "Defence": 0.18, "Enterprise": 0.22}
REGIONS = ["North", "West", "South", "East", "International"]
PRODUCTS = {"Digital Forensics": 1.0, "Intelligence Analytics": 1.4, "Surveillance": 1.8, "Cyber Services": 0.7}
MANAGERS = [f"AM {i:02d}" for i in range(1, 11)]
COMPETITORS = ["Competitor A", "Competitor B", "Competitor C", "Competitor D", "Competitor E"]
LOSS_REASONS = ["Price (not L1)", "Technical disqualification", "Incumbent retained",
                "Budget cut / cancelled", "Spec favoured competitor", "No decision"]
OPEN_STAGES = ["Lead", "Qualified", "Demo / PoC", "Proposal", "Tender Submitted",
               "Technical Evaluation", "Commercial Opening"]
STAGE_PROB = {"Lead": 0.05, "Qualified": 0.10, "Demo / PoC": 0.20, "Proposal": 0.35,
              "Tender Submitted": 0.45, "Technical Evaluation": 0.55, "Commercial Opening": 0.70}


def pick(d):
    return random.choices(list(d), weights=list(d.values()))[0]


def quarter_of(d):
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


def quarter_start(q):
    y, n = int(q[:4]), int(q[-1])
    return date(y, 3 * (n - 1) + 1, 1)


def build_opportunities(n=1500):
    rows = []
    start, end = date(2024, 1, 1), date(2026, 6, 30)
    span = (end - start).days
    for i in range(1, n + 1):
        seg = pick(SEGMENTS)
        prod = pick(PRODUCTS)
        route = random.choices(["Tender (GeM)", "Tender (CPPP)", "Tender (State portal)", "Direct RFP", "Direct"],
                               weights=[30, 15, 15, 20, 20] if seg != "Enterprise" else [5, 0, 0, 35, 60])[0]
        close = start + timedelta(days=random.randint(0, span))
        created = close - timedelta(days=random.randint(45, 240))
        value = round(np.random.lognormal(mean=3.2, sigma=0.7) * PRODUCTS[prod], 1)   # INR lakh
        comp = random.choice(COMPETITORS)
        is_closed = close < AS_OF
        if is_closed:
            win_p = 0.30 + (0.08 if seg == "Enterprise" else 0) + (0.05 if route == "Direct" else 0)
            stage = "Won" if random.random() < win_p else "Lost"
        else:
            stage = random.choices(OPEN_STAGES, weights=[14, 18, 16, 16, 14, 12, 10])[0]
        loss_reason = random.choices(LOSS_REASONS, weights=[34, 18, 16, 12, 12, 8])[0] if stage == "Lost" else ""
        # CRM hygiene problems, on purpose, so the hygiene report has something to find
        last_activity = min(AS_OF, close) - timedelta(days=random.randint(1, 20))
        if not is_closed and random.random() < 0.18:
            last_activity = AS_OF - timedelta(days=random.randint(31, 120))
        next_step = "" if (not is_closed and random.random() < 0.12) else "Follow-up scheduled"
        slips = 0 if is_closed else random.choices([0, 1, 2, 3], weights=[60, 22, 12, 6])[0]
        rows.append({
            "opp_id": f"OPP-{i:04d}", "account": f"Account {random.randint(1, 180):03d}",
            "segment": seg, "region": random.choice(REGIONS), "product_line": prod,
            "account_manager": random.choice(MANAGERS), "route": route,
            "created_date": created, "close_date": close, "close_quarter": quarter_of(close),
            "value_inr_lakh": value, "stage": stage,
            "probability": 1.0 if stage == "Won" else 0.0 if stage == "Lost" else STAGE_PROB[stage],
            "main_competitor": comp if stage != "Won" or random.random() < 0.7 else "",
            "loss_reason": loss_reason, "last_activity_date": last_activity,
            "next_step": next_step, "close_date_pushes": slips,
        })
    df = pd.DataFrame(rows)
    df = df[df.created_date <= AS_OF].reset_index(drop=True)   # no deals from the future
    df["opp_id"] = [f"OPP-{i:04d}" for i in range(1, len(df) + 1)]
    # forecast category for open deals
    df["forecast_category"] = np.select(
        [df.stage.isin(["Commercial Opening", "Technical Evaluation"]),
         df.stage.isin(["Tender Submitted", "Proposal"]),
         df.stage.isin(OPEN_STAGES)],
        ["Commit", "Best Case", "Pipeline"], default="Closed")
    return df


def build_forecast_snapshots(opps):
    """Weekly forecast calls per quarter. Early calls are noisier than late ones,
    and calls get tighter after a weekly review cadence starts in 2025."""
    rows = []
    for q in sorted(opps.close_quarter.unique()):
        qs = quarter_start(q)
        if qs > AS_OF:
            continue
        g = opps[opps.close_quarter == q]
        actual = g[g.stage == "Won"].value_inr_lakh.sum()
        if qs + timedelta(days=91) > AS_OF:      # quarter in progress: likely landing = won + commit + half of best case
            actual += (g[g.forecast_category == "Commit"].value_inr_lakh.sum()
                       + 0.5 * g[g.forecast_category == "Best Case"].value_inr_lakh.sum())
        cadence = qs >= date(2025, 1, 1)
        for wk in range(1, 14):
            wk_date = qs + timedelta(weeks=wk - 1)
            if wk_date > AS_OF:
                break
            noise = (0.30 if not cadence else 0.15) * (13 - wk) / 12
            bias = (0.18 if not cadence else 0.06) * (13 - wk) / 12      # optimism early in the quarter
            commit = actual * (1 + bias + random.uniform(-noise, noise))
            rows.append({"quarter": q, "week": wk, "snapshot_date": wk_date,
                         "commit_inr_lakh": round(commit, 1),
                         "best_case_inr_lakh": round(commit * random.uniform(1.15, 1.35), 1),
                         "pipeline_inr_lakh": round(commit * random.uniform(1.8, 2.6), 1),
                         "actual_inr_lakh": round(actual, 1) if quarter_start(q) + timedelta(days=91) <= AS_OF else None})
    return pd.DataFrame(rows)


def build_tenders(opps):
    t = opps[opps.route.str.startswith("Tender") | (opps.route == "Direct RFP")].copy()
    rows = []
    for _, o in t.iterrows():
        due = o.close_date - timedelta(days=random.randint(20, 60))
        bidders = random.randint(2, 7)
        our = o.value_inr_lakh
        if o.stage == "Won":
            l1, l1_bidder = our, "Us"
        else:
            l1 = round(our * random.uniform(0.78, 1.02), 1)
            l1_bidder = "Us" if l1 >= our else o.main_competitor or random.choice(COMPETITORS)
            l1 = min(l1, our) if l1_bidder == "Us" else l1
        submitted = due < AS_OF
        rows.append({
            "tender_id": f"TND-{len(rows) + 1:04d}", "opp_id": o.opp_id, "portal": o.route.replace("Tender (", "").replace(")", ""),
            "segment": o.segment, "bid_due_date": due,
            "prebid_query_date": due - timedelta(days=random.randint(7, 15)),
            "emd_required_inr_lakh": 0.0 if o.route == "Direct RFP" else round(our * 0.02, 2),
            "emd_status": ("Not required" if o.route == "Direct RFP" else "Submitted" if submitted or random.random() < 0.5
                           else random.choice(["Pending", "Requested from Finance"])),
            "pbg_status": "Issued" if o.stage == "Won" else "Not required yet",
            "docs_ready_pct": 100 if submitted else random.choice([40, 60, 75, 90, 100]),
            "bidders": bidders, "qualified_bidders": random.randint(1, bidders),
            "our_price_inr_lakh": our if submitted else None,
            "l1_price_inr_lakh": l1 if submitted and o.stage in ("Won", "Lost") else None,
            "l1_bidder": l1_bidder if submitted and o.stage in ("Won", "Lost") else "",
            "result": o.stage if o.stage in ("Won", "Lost") else ("Under evaluation" if submitted else "Not yet submitted"),
        })
    return pd.DataFrame(rows)


def build_invoices(opps):
    won = opps[opps.stage == "Won"]
    rows = []
    for _, o in won.iterrows():
        n = random.choice([1, 2, 3])          # milestone billing
        for m in range(n):
            inv = o.close_date + timedelta(days=30 + 45 * m)
            if inv > AS_OF:
                continue
            terms = 30 if o.segment == "Enterprise" else 60
            days_to_pay = int(np.random.gamma(3, 25 if o.segment != "Enterprise" else 12))
            paid = inv + timedelta(days=days_to_pay)
            if o.segment != "Enterprise" and random.random() < 0.07:
                paid = AS_OF + timedelta(days=1)       # stuck: acceptance or paperwork pending
            rows.append({"invoice_id": f"INV-{len(rows) + 1:05d}", "opp_id": o.opp_id, "segment": o.segment,
                         "account_manager": o.account_manager, "invoice_date": inv,
                         "amount_inr_lakh": round(o.value_inr_lakh / n, 2), "payment_terms_days": terms,
                         "due_date": inv + timedelta(days=terms),
                         "paid_date": paid if paid <= AS_OF else None})
    return pd.DataFrame(rows)


def build_action_log():
    # (action, who usually owns it); "AM" means one of the account managers
    items = [("Confirm budget approval with customer", "AM"), ("Submit pre-bid queries", "Bid Manager"),
             ("Get OEM authorisation letter", "Bid Manager"), ("Arrange PoC hardware", "Pre-sales Lead"),
             ("Chase PO after award", "AM"), ("Update CRM close date and next step", "AM"),
             ("Share revised commercials", "AM"), ("Escalate payment delay", "Finance"),
             ("Collect EMD refund", "Finance"), ("Book demo with end user", "Pre-sales Lead"),
             ("Confirm delivery and installation date", "Delivery Lead")]
    rows = []
    for i in range(1, 61):
        raised = AS_OF - timedelta(days=random.randint(0, 56))
        due = raised + timedelta(days=random.choice([3, 5, 7, 14]))
        status = "Closed" if random.random() < 0.68 else ("Overdue" if due < AS_OF else "Open")
        action, owner = random.choice(items)
        rows.append({"action_id": f"ACT-{i:03d}", "raised_in": "Weekly pipeline review",
                     "raised_date": raised, "action": action,
                     "owner": random.choice(MANAGERS) if owner == "AM" else owner,
                     "due_date": due, "status": status})
    return pd.DataFrame(rows)


def main():
    random.seed(SEED)
    np.random.seed(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    opps = build_opportunities()
    tables = {"opportunities": opps, "forecast_snapshots": build_forecast_snapshots(opps),
              "tenders": build_tenders(opps), "invoices": build_invoices(opps), "action_log": build_action_log()}
    for name, df in tables.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name}: {len(df)} rows")


if __name__ == "__main__":
    main()
