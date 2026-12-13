# Forecasting method and review cadence

## The forecast

Each week, every account manager gives a call for the quarter:

- **Commit**: what they are confident will close
- **Best case**: commit plus the deals that could close if things go well
- **Pipeline**: everything else open with a close date this quarter

The team forecast is the sum of the commit calls, adjusted by the sales leader after the review. A snapshot is saved every week (`data/forecast_snapshots.csv`), so we can compare what we said in week 4 and week 8 with what actually closed.

## How accuracy is measured

```
forecast error % = (commit call - actual bookings) / actual bookings
```

Measured at week 4 and week 8 of each quarter. The target is to land within ±10% at week 4.

Two things to watch, not just the error:

- **Bias**: are we always too high (optimism) or too low (sandbagging)? A forecast that is 15% high every quarter is easier to fix than one that swings.
- **Movement**: when the call moves a lot between week 4 and week 8, the early call was not based on deal-level facts.

## Review cadence

| Review | When | Who | Output |
|---|---|---|---|
| Weekly pipeline review | Every Monday, 60 min | Sales leader, account managers, pre-sales, bid manager | Updated commit call, decisions, action items |
| Monthly business review | First week of the month | Leadership, sales, finance, delivery | Performance vs target, win/loss, collections, competitor update |
| Quarterly planning review | Last two weeks of the quarter | Leadership | Next quarter targets, territory changes, capacity |

Rules that keep the reviews useful:

1. The data pack goes out the day before. Nobody presents slides that were made the same morning.
2. Review deals by exception: large deals, deals that slipped, deals with hygiene issues, tenders due soon.
3. Every decision becomes an action with one owner and a date. Minutes go out within 24 hours.
4. The next review opens with the action log. Overdue actions are discussed first.

In the sample data the weekly cadence starts in 2025. Week-4 forecast error falls from about 19% on average in 2024 to about 7.5% in 2025 (see `images/02_forecast_accuracy.png`). These are synthetic numbers that show what the method measures.

## Pipeline coverage

```
coverage = open pipeline closing in the quarter / (target - already won)
```

The rule of thumb is 3x for quarters that are still two or more quarters away, falling as the quarter gets closer. In the sample data Q2 2026 sits at 0.8x, which is the flag to start building pipeline now, not in April.
