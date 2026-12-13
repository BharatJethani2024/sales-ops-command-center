# Sales Ops Command Center

The reports a sales operations team runs every week and month, built end to end in Python, SQL and Excel: bookings vs target, forecast accuracy, pipeline coverage, win/loss, CRM hygiene, a tender tracker with price gap vs L1, receivables ageing, and an action log for review meetings.

I ran this kind of reporting and review cadence for an 80+ member sales team as Sales Operations Leader for IBM Middle East & Africa. This repo rebuilds the method from scratch on **synthetic data**, so it can be shared openly. No real company, customer or deal data is used.

The sample business is a B2B / B2G technology company selling to government, law enforcement, defence and enterprise customers, through public tenders (GeM, CPPP, state portals), RFPs and direct deals. Values are in INR lakh.

## What's inside

| Report | Question it answers | Where |
|---|---|---|
| Bookings vs target | Are we on plan this quarter, and how did past quarters land? | `images/01`, Excel |
| Forecast accuracy | How far was the week-4 and week-8 commit call from what actually closed? | `images/02`, Excel, SQL #4 |
| Win/loss | Where do we win, and why do we lose? | `images/03`, Excel, SQL #2-3 |
| Pipeline coverage | Do we have enough pipeline for the next three quarters? | `images/04`, Excel |
| Receivables ageing | How much cash is stuck, with whom, and for how long? | `images/05`, Excel, SQL #8 |
| Tender price gap | When we lose a tender on price, how close were we to L1? | `images/06`, Excel, SQL #7 |
| CRM hygiene | Which open deals have stale activity, past close dates or no next step? | Excel, SQL #5 |
| Tender tracker | Which bids are due in the next 30 days, and which are at risk? | Excel, SQL #6 |
| Action log | Are actions from the reviews getting closed? | Excel, SQL #9 |
| Weekly review pack | All of the above in the format I'd send before a pipeline review | [`outputs/weekly_pipeline_review.md`](outputs/weekly_pipeline_review.md) |

## Charts

![Bookings vs target](images/01_bookings_vs_target.png)

![Forecast accuracy](images/02_forecast_accuracy.png)

![Win/loss](images/03_win_loss.png)

![Pipeline coverage](images/04_pipeline_coverage.png)

![Receivables ageing](images/05_receivables_ageing.png)

![Tender price gap](images/06_tender_price_gap.png)

## What the sample data shows

These findings come from the synthetic data. They show what the reports are for.

1. **The forecast got tighter once the weekly review started.** Average week-4 error was about 19% in 2024 and about 7.5% in 2025. Most of the 2024 error was optimism early in the quarter.
2. **Q2 2026 is short of pipeline.** Coverage is 0.8x against a 3x rule of thumb, while Q4 2025 and Q1 2026 are near 2x. Pipeline building for Q2 has to start now.
3. **Price is the top loss reason, but many price losses were close.** About a third of lost value is "price (not L1)", and 172 of 586 lost bids (29%) were within 5% of the L1 price. That is a case for reviewing discount authority on competitive bids.
4. **Government collections are the cash risk.** About two thirds of 90+ day receivables sit with government customers, usually waiting on acceptance or paperwork. Enterprise customers pay on time.
5. **CRM data needs work.** Only 63% of open deals pass all hygiene checks, against a 95% goal. The review pack lists the issues by account manager so each one can be fixed in the next week.

## How it's built

```
data/                  synthetic CSVs: opportunities, forecast snapshots, tenders, invoices, action log
src/generate_data.py   creates the synthetic data (fixed seed, so results repeat)
src/build_reports.py   builds the charts, the Excel pack and the weekly review pack
src/run_sql.py         loads the CSVs into SQLite and runs the SQL file
sql/                   the same metrics written in SQL
outputs/               Sales_Ops_Pack.xlsx (14 sheets) and weekly_pipeline_review.md
docs/                  sales process stages, forecasting method, competitor brief template
images/                charts used above
```

To run it yourself:

```bash
pip install -r requirements.txt
python src/generate_data.py
python src/build_reports.py
python src/run_sql.py
```

## Process documents

- [Sales process: stages, exit criteria and CRM fields](docs/sales-process.md)
- [Forecasting method and review cadence](docs/forecasting-method.md)
- [Monthly competitor brief and battle card template](docs/competitor-brief-template.md)

## About me

Bharat Jethani. 10+ years at IBM in Dubai across the Middle East & Africa, as Sales Operations Leader and as Program Manager & Workforce Manager. I owned forecasting, pipeline reviews, sales dashboards, territory and quota planning, commission payouts and Salesforce CRM reporting, and worked as business advisor to the MEA Sales Leader and MEA General Manager.

[LinkedIn](https://www.linkedin.com/in/bharat-jethani/)
