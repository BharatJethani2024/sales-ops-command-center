"""Build the sales operations reports from the CSVs in data/.

Outputs
  images/*.png                          charts used in the README
  outputs/Sales_Ops_Pack.xlsx           one workbook, one sheet per report
  outputs/weekly_pipeline_review.md     the pack I'd send before a weekly review

Run:  python src/build_reports.py
"""
from datetime import date, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import load_workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
DATA, IMG, OUT = ROOT / "data", ROOT / "images", ROOT / "outputs"
AS_OF = date(2025, 11, 20)
CUR_Q = "2025-Q4"
NAVY, TEAL, AMBER, RED, GREY = "#1F3A5F", "#2A9D8F", "#E9A23B", "#C8553D", "#9AA5B1"

# Quarterly booking targets (INR lakh). Set once a year in annual planning.
TARGETS = {"2024-Q1": 1100, "2024-Q2": 2600, "2024-Q3": 2500, "2024-Q4": 2700,
           "2025-Q1": 2400, "2025-Q2": 2600, "2025-Q3": 2500, "2025-Q4": 2800,
           "2026-Q1": 2700, "2026-Q2": 2900}


def load():
    p = {"parse_dates": None}
    opps = pd.read_csv(DATA / "opportunities.csv", parse_dates=["created_date", "close_date", "last_activity_date"])
    fc = pd.read_csv(DATA / "forecast_snapshots.csv", parse_dates=["snapshot_date"])
    tnd = pd.read_csv(DATA / "tenders.csv", parse_dates=["bid_due_date", "prebid_query_date"])
    inv = pd.read_csv(DATA / "invoices.csv", parse_dates=["invoice_date", "due_date", "paid_date"])
    act = pd.read_csv(DATA / "action_log.csv", parse_dates=["raised_date", "due_date"])
    return opps, fc, tnd, inv, act


# ---------------------------------------------------------------- reports
def bookings_vs_target(opps):
    won = opps[opps.stage == "Won"].groupby("close_quarter").value_inr_lakh.sum()
    df = pd.DataFrame({"quarter": list(TARGETS)}).set_index("quarter")
    df["target"] = pd.Series(TARGETS)
    df["bookings"] = won.reindex(df.index).fillna(0).round(1)
    df = df.loc[: CUR_Q]
    df["attainment_pct"] = (100 * df.bookings / df.target).round(1)
    return df.reset_index()


def forecast_accuracy(fc):
    closed = fc.dropna(subset=["actual_inr_lakh"])
    out = []
    for q, g in closed.groupby("quarter"):
        row = {"quarter": q, "actual": g.actual_inr_lakh.iloc[0]}
        for wk in (4, 8, 12):
            call = g.loc[g.week == wk, "commit_inr_lakh"].iloc[0]
            row[f"week{wk}_commit"] = call
            row[f"week{wk}_error_pct"] = round(100 * (call - row["actual"]) / row["actual"], 1)
        out.append(row)
    df = pd.DataFrame(out)
    df["week4_within_10pct"] = df.week4_error_pct.abs() <= 10
    return df


def win_loss(opps):
    closed = opps[opps.stage.isin(["Won", "Lost"])]
    by_seg = (closed.groupby("segment").agg(deals=("opp_id", "count"),
                                            won=("stage", lambda s: (s == "Won").sum()),
                                            won_value=("value_inr_lakh", lambda v: v[closed.loc[v.index, "stage"] == "Won"].sum()))
              .assign(win_rate_pct=lambda d: (100 * d.won / d.deals).round(1)).reset_index())
    lost = closed[closed.stage == "Lost"]
    reasons = (lost.groupby("loss_reason").agg(deals=("opp_id", "count"), value=("value_inr_lakh", "sum"))
               .sort_values("deals", ascending=False).reset_index())
    reasons["share_pct"] = (100 * reasons.deals / reasons.deals.sum()).round(1)
    vs_comp = (lost.groupby("main_competitor").agg(losses=("opp_id", "count"), value_lost=("value_inr_lakh", "sum"))
               .sort_values("value_lost", ascending=False).round(1).reset_index())
    by_route = (closed.groupby("route").stage.apply(lambda s: round(100 * (s == "Won").mean(), 1))
                .rename("win_rate_pct").reset_index())
    return by_seg, reasons, vs_comp, by_route


def pipeline_coverage(opps):
    open_ = opps[~opps.stage.isin(["Won", "Lost"])]
    quarters = ["2025-Q4", "2026-Q1", "2026-Q2"]
    won_cur = opps[(opps.stage == "Won") & (opps.close_quarter == CUR_Q)].value_inr_lakh.sum()
    rows = []
    for q in quarters:
        g = open_[open_.close_quarter == q]
        cats = g.groupby("forecast_category").value_inr_lakh.sum()
        remaining = TARGETS[q] - (won_cur if q == CUR_Q else 0)
        total = g.value_inr_lakh.sum()
        rows.append({"quarter": q, "target": TARGETS[q], "already_won": round(won_cur if q == CUR_Q else 0, 1),
                     "gap_to_target": round(remaining, 1),
                     "commit": round(cats.get("Commit", 0), 1), "best_case": round(cats.get("Best Case", 0), 1),
                     "pipeline": round(cats.get("Pipeline", 0), 1), "open_total": round(total, 1),
                     "coverage_x": round(total / remaining, 2) if remaining > 0 else None})
    return pd.DataFrame(rows)


def hygiene(opps):
    open_ = opps[~opps.stage.isin(["Won", "Lost"])].copy()
    as_of = pd.Timestamp(AS_OF)
    open_["days_since_activity"] = (as_of - open_.last_activity_date).dt.days
    checks = {
        "No activity in 30+ days": open_.days_since_activity > 30,
        "Close date in the past": open_.close_date < as_of,
        "No next step": open_.next_step.isna() | (open_.next_step == ""),
        "Close date pushed 2+ times": open_.close_date_pushes >= 2,
    }
    rows = []
    for name, mask in checks.items():
        for _, r in open_[mask].iterrows():
            rows.append({"issue": name, "opp_id": r.opp_id, "account_manager": r.account_manager,
                         "stage": r.stage, "value_inr_lakh": r.value_inr_lakh,
                         "close_date": r.close_date.date(), "days_since_activity": r.days_since_activity})
    detail = pd.DataFrame(rows)
    flagged = detail.opp_id.nunique()
    score = round(100 * (1 - flagged / len(open_)), 1)
    by_am = (detail.groupby(["account_manager", "issue"]).opp_id.count().unstack(fill_value=0)
             .assign(total=lambda d: d.sum(axis=1)).sort_values("total", ascending=False).reset_index())
    return detail, by_am, score, len(open_)


def tender_tracker(tnd):
    as_of = pd.Timestamp(AS_OF)
    upcoming = tnd[(tnd.bid_due_date >= as_of) & (tnd.bid_due_date <= as_of + pd.Timedelta(days=30))].copy()
    upcoming["days_left"] = (upcoming.bid_due_date - as_of).dt.days
    upcoming["risk"] = "OK"
    upcoming.loc[(upcoming.docs_ready_pct < 100) & (upcoming.days_left <= 7), "risk"] = "HIGH: docs not ready"
    upcoming.loc[upcoming.emd_status.isin(["Pending", "Requested from Finance"]) & (upcoming.days_left <= 10),
                 "risk"] = "HIGH: EMD pending"
    upcoming = upcoming.sort_values("days_left")[["tender_id", "opp_id", "portal", "segment", "bid_due_date",
                                                   "days_left", "docs_ready_pct", "emd_status", "risk"]]
    lost = tnd[(tnd.result == "Lost") & tnd.l1_price_inr_lakh.notna()].copy()
    lost["gap_vs_l1_pct"] = (100 * (lost.our_price_inr_lakh - lost.l1_price_inr_lakh) / lost.l1_price_inr_lakh).round(1)
    gap = (lost.groupby("l1_bidder").agg(tenders_lost=("tender_id", "count"),
                                         median_gap_pct=("gap_vs_l1_pct", "median"),
                                         lost_within_5pct=("gap_vs_l1_pct", lambda g: int((g <= 5).sum())))
           .sort_values("tenders_lost", ascending=False).reset_index())
    upcoming["bid_due_date"] = upcoming.bid_due_date.dt.date
    return upcoming, gap, lost


def receivables(inv):
    as_of = pd.Timestamp(AS_OF)
    open_ = inv[inv.paid_date.isna()].copy()
    open_["days_overdue"] = (as_of - open_.due_date).dt.days
    bins = [-10_000, 0, 30, 60, 90, 10_000]
    labels = ["Not due", "1-30", "31-60", "61-90", "90+"]
    open_["bucket"] = pd.cut(open_.days_overdue, bins=bins, labels=labels)
    ageing = open_.pivot_table(index="segment", columns="bucket", values="amount_inr_lakh",
                               aggfunc="sum", fill_value=0, observed=False).round(1)
    ageing["total"] = ageing.sum(axis=1)
    paid = inv.dropna(subset=["paid_date"])
    dso = ((paid.paid_date - paid.invoice_date).dt.days.groupby(paid.segment).mean().round(0)
           .rename("avg_days_to_collect").reset_index())
    return ageing.reset_index(), dso, open_


def actions(act):
    summary = act.status.value_counts().rename_axis("status").reset_index(name="count")
    closure = round(100 * (act.status == "Closed").mean(), 1)
    overdue = act[act.status == "Overdue"].sort_values("due_date")
    return summary, closure, overdue


# ---------------------------------------------------------------- charts
def style(ax, title):
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color="#222")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", alpha=0.25)


def charts(bvt, fa, by_seg, reasons, cov, ageing, lost_tenders):
    IMG.mkdir(exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    x = range(len(bvt))
    ax.bar(x, bvt.bookings, color=[NAVY if q != CUR_Q else GREY for q in bvt.quarter], label="Bookings")
    ax.plot(x, bvt.target, color=AMBER, marker="o", lw=2, label="Target")
    for i, r in bvt.iterrows():
        ax.text(i, r.bookings + 40, f"{r.attainment_pct:.0f}%", ha="center", fontsize=9)
    ax.set_xticks(list(x), bvt.quarter, rotation=0, fontsize=9)
    ax.set_ylabel("INR lakh")
    style(ax, "Bookings vs target by quarter (grey = quarter in progress)")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(IMG / "01_bookings_vs_target.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.axhspan(-10, 10, color=TEAL, alpha=0.12, label="±10% target band")
    ax.plot(fa.quarter, fa.week4_error_pct, marker="o", color=RED, lw=2, label="Week 4 commit")
    ax.plot(fa.quarter, fa.week8_error_pct, marker="o", color=NAVY, lw=2, label="Week 8 commit")
    ax.axhline(0, color="#555", lw=0.8)
    ax.axvline(3.5, color=GREY, ls="--"); ax.text(3.55, ax.get_ylim()[1] * 0.85, "weekly review\ncadence starts", fontsize=9, color="#555")
    ax.set_ylabel("Forecast error vs actual (%)")
    style(ax, "Forecast accuracy: commit call vs actual bookings")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout(); fig.savefig(IMG / "02_forecast_accuracy.png", dpi=150); plt.close(fig)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.5))
    a1.barh(by_seg.segment, by_seg.win_rate_pct, color=TEAL)
    for i, v in enumerate(by_seg.win_rate_pct):
        a1.text(v + 0.5, i, f"{v:.0f}%", va="center", fontsize=9)
    style(a1, "Win rate by segment"); a1.set_xlabel("%")
    r = reasons.sort_values("deals")
    a2.barh(r.loss_reason, r.deals, color=RED)
    style(a2, "Why we lose (count of lost deals)")
    fig.tight_layout(); fig.savefig(IMG / "03_win_loss.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    bottom = [0] * len(cov)
    for col, colr, lab in (("commit", NAVY, "Commit"), ("best_case", TEAL, "Best case"), ("pipeline", GREY, "Pipeline")):
        ax.bar(cov.quarter, cov[col], bottom=bottom, color=colr, label=lab)
        bottom = [b + v for b, v in zip(bottom, cov[col])]
    ax.scatter(cov.quarter, cov.gap_to_target, color=AMBER, s=120, marker="_", lw=3, label="Gap to target", zorder=3)
    for i, r in cov.iterrows():
        ax.text(i, bottom[i] + 60, f"{r.coverage_x}x", ha="center", fontweight="bold")
    ax.set_ylabel("INR lakh")
    style(ax, "Pipeline coverage for the next three quarters (goal: 3x)")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(IMG / "04_pipeline_coverage.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    buckets = ["Not due", "1-30", "31-60", "61-90", "90+"]
    colours = [GREY, TEAL, AMBER, "#D9822B", RED]
    left = [0] * len(ageing)
    for b, c in zip(buckets, colours):
        ax.barh(ageing.segment, ageing[b], left=left, color=c, label=b)
        left = [l + v for l, v in zip(left, ageing[b])]
    ax.set_xlabel("Open receivables, INR lakh")
    style(ax, "Receivables ageing by segment (days past due)")
    ax.legend(frameon=False, ncol=5, loc="lower right", fontsize=9)
    fig.tight_layout(); fig.savefig(IMG / "05_receivables_ageing.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.hist(lost_tenders.gap_vs_l1_pct, bins=[0, 2.5, 5, 7.5, 10, 12.5, 15, 20, 25, 30], color=NAVY, edgecolor="white")
    ax.axvline(5, color=AMBER, ls="--"); ax.text(5.3, ax.get_ylim()[1] * 0.9, "lost by 5% or less", color="#555", fontsize=9)
    ax.set_xlabel("Our price above L1 (%)"); ax.set_ylabel("Lost tenders")
    style(ax, "Lost tenders: how far we were from the L1 price")
    fig.tight_layout(); fig.savefig(IMG / "06_tender_price_gap.png", dpi=150); plt.close(fig)


# ---------------------------------------------------------------- excel
def excel(sheets):
    OUT.mkdir(exist_ok=True)
    path = OUT / "Sales_Ops_Pack.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, (df, note) in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False, startrow=2)
    wb = load_workbook(path)
    head = PatternFill("solid", fgColor="1F3A5F")
    for name, (df, note) in sheets.items():
        ws = wb[name]
        ws["A1"] = note
        ws["A1"].font = Font(bold=True, size=12)
        for c in ws[3]:
            c.fill, c.font, c.alignment = head, Font(bold=True, color="FFFFFF"), Alignment(wrap_text=True, vertical="center")
        for i, col in enumerate(df.columns, 1):
            width = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)]) + 2
            ws.column_dimensions[get_column_letter(i)].width = min(max(width, 10), 45)
        ws.freeze_panes = "A4"
    # native Excel charts on two sheets
    ws = wb["Bookings vs Target"]
    n = len(sheets["Bookings vs Target"][0])
    ch = BarChart(); ch.title = "Bookings vs target"; ch.y_axis.title = "INR lakh"
    ch.add_data(Reference(ws, min_col=3, min_row=3, max_row=3 + n), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=4, max_row=3 + n))
    ln = LineChart(); ln.add_data(Reference(ws, min_col=2, min_row=3, max_row=3 + n), titles_from_data=True)
    ch += ln; ch.width, ch.height = 22, 10
    ws.add_chart(ch, "G3")
    ws = wb["Forecast Accuracy"]
    n = len(sheets["Forecast Accuracy"][0])
    lc = LineChart(); lc.title = "Week 4 and week 8 forecast error (%)"
    lc.add_data(Reference(ws, min_col=4, min_row=3, max_row=3 + n), titles_from_data=True)
    lc.add_data(Reference(ws, min_col=6, min_row=3, max_row=3 + n), titles_from_data=True)
    lc.set_categories(Reference(ws, min_col=1, min_row=4, max_row=3 + n)); lc.width, lc.height = 22, 10
    ws.add_chart(lc, "L3")
    wb.save(path)
    return path


# ---------------------------------------------------------------- review pack
def md_table(df):
    df = df.copy()
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r.values) + " |")
    return "\n".join(lines)


def review_pack(opps, bvt, cov, fc, by_am, score, n_open, upcoming, overdue, closure, ageing):
    cur = cov[cov.quarter == CUR_Q].iloc[0]
    latest = fc[fc.quarter == CUR_Q].sort_values("week").iloc[-1]
    open_cur = opps[(opps.close_quarter == CUR_Q) & ~opps.stage.isin(["Won", "Lost"])]
    top = (open_cur.sort_values("value_inr_lakh", ascending=False).head(10)
           [["opp_id", "account", "segment", "account_manager", "stage", "forecast_category", "value_inr_lakh", "close_date"]])
    top["close_date"] = pd.to_datetime(top.close_date).dt.date
    slipped = (opps[(opps.close_date_pushes >= 2) & ~opps.stage.isin(["Won", "Lost"])]
               .sort_values("value_inr_lakh", ascending=False).head(8)
               [["opp_id", "account_manager", "stage", "value_inr_lakh", "close_date_pushes"]])
    over90 = ageing[["segment", "90+"]].sort_values("90+", ascending=False)
    od = overdue[["action_id", "action", "owner", "due_date"]].head(10).copy()
    od["due_date"] = od.due_date.dt.date

    text = f"""# Weekly pipeline review: week of {AS_OF:%d %b %Y}

Data as of {AS_OF:%d %b %Y}. All figures in INR lakh. Synthetic data.

## 1. Where we stand this quarter ({CUR_Q})

| Measure | Value |
|---|---|
| Target | {cur.target:,.0f} |
| Already won | {cur.already_won:,.0f} |
| Gap to target | {cur.gap_to_target:,.0f} |
| Forecast call (latest, week {int(latest.week)}) | {latest.commit_inr_lakh:,.0f} |
| Open pipeline closing this quarter | {cur.open_total:,.0f} |
| Coverage of the gap | {cur.coverage_x}x |

**Read-out:** won plus deals in Commit come to {cur.already_won + cur.commit:,.0f}, or {100 * (cur.already_won + cur.commit) / cur.target:.0f}% of target. The team's latest call is {latest.commit_inr_lakh:,.0f} ({100 * latest.commit_inr_lakh / cur.target:.0f}% of target), so the call depends on Best Case deals converting. The deal-by-deal review below focuses on what moves those to Commit, and on large deals still at early stages with a close date this quarter.

## 2. Top 10 open deals closing this quarter

{md_table(top)}

## 3. Deals that keep slipping (close date pushed 2+ times)

{md_table(slipped)}

Ask for each: what changed, what the customer has confirmed, and whether it stays in this quarter.

## 4. CRM hygiene

{score}% of {n_open} open deals have no hygiene issue (goal: 95%). Issues by account manager:

{md_table(by_am.head(10))}

## 5. Tenders due in the next 30 days

{md_table(upcoming.head(12))}

## 6. Collections: 90+ days past due by segment

{md_table(over90)}

## 7. Actions from previous reviews

Closure rate: {closure}%. Overdue items:

{md_table(od)}

---
Decisions and new actions are recorded in the action log and circulated within 24 hours.
"""
    (OUT / "weekly_pipeline_review.md").write_text(text, encoding="utf-8")


def main():
    opps, fc, tnd, inv, act = load()
    bvt = bookings_vs_target(opps)
    fa = forecast_accuracy(fc)
    by_seg, reasons, vs_comp, by_route = win_loss(opps)
    cov = pipeline_coverage(opps)
    hyg_detail, by_am, score, n_open = hygiene(opps)
    upcoming, gap, lost_tenders = tender_tracker(tnd)
    ageing, dso, _ = receivables(inv)
    act_summary, closure, overdue = actions(act)

    charts(bvt, fa, by_seg, reasons, cov, ageing, lost_tenders)
    path = excel({
        "Bookings vs Target": (bvt, "Quarterly bookings against target"),
        "Forecast Accuracy": (fa, "Commit call at weeks 4, 8 and 12 vs actual bookings"),
        "Pipeline Coverage": (cov, "Open pipeline vs remaining target, by forecast category"),
        "Win Rate by Segment": (by_seg, "Closed deals: win rate and won value by segment"),
        "Loss Reasons": (reasons, "Why deals were lost"),
        "Losses by Competitor": (vs_comp, "Lost deals by main competitor"),
        "Win Rate by Route": (by_route, "Win rate by route to market (tender portal, RFP, direct)"),
        "CRM Hygiene": (hyg_detail, f"Open deals with data issues. Clean-deal score: {score}%"),
        "Hygiene by AM": (by_am, "Hygiene issues by account manager"),
        "Tenders Next 30 Days": (upcoming, "Bid calendar with readiness and EMD risk flags"),
        "Price Gap vs L1": (gap, "Lost tenders: our price vs L1, by winning bidder"),
        "Receivables Ageing": (ageing, "Open receivables by days past due"),
        "Days to Collect": (dso, "Average days from invoice to payment"),
        "Action Log": (act.assign(raised_date=act.raised_date.dt.date, due_date=act.due_date.dt.date),
                       f"Review actions. Closure rate: {closure}%"),
    })
    review_pack(opps, bvt, cov, fc, by_am, score, n_open, upcoming, overdue, closure, ageing)

    print(f"Workbook: {path}")
    print(f"Forecast error, week 4: 2024 avg {fa[fa.quarter < '2025'].week4_error_pct.abs().mean():.1f}%, "
          f"2025 avg {fa[fa.quarter >= '2025'].week4_error_pct.abs().mean():.1f}%")
    print(f"Hygiene score {score}% of {n_open} open deals; action closure {closure}%")
    print(cov.to_string(index=False))


if __name__ == "__main__":
    main()
