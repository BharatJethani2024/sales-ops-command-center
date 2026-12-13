# Sales process: stages, exit criteria and CRM fields

This is the stage model the data in this repo uses. It fits a B2B / B2G technology business that sells both directly and through public tenders.

The rule that makes it work: **a deal only moves to the next stage when the exit criteria are met and recorded in the CRM.** Stage drives probability, probability drives the forecast, so a deal in the wrong stage breaks the forecast.

| # | Stage | Exit criteria (what must be true to move on) | Must be filled in the CRM | Probability |
|---|---|---|---|---|
| 1 | Lead | A named contact and a stated need | Account, contact, source, product line | 5% |
| 2 | Qualified | Budget, decision maker, need and timing confirmed | Estimated value, expected close date, route (tender / RFP / direct) | 10% |
| 3 | Demo / PoC | Demo or PoC done and the customer confirmed it meets the need | PoC result, technical owner, next step | 20% |
| 4 | Proposal | Proposal or quote sent with approved pricing | Quoted value, discount approval reference | 35% |
| 5 | Tender Submitted | Bid submitted before the deadline with EMD paid | Portal, bid due date, EMD status, bid value | 45% |
| 6 | Technical Evaluation | We are technically qualified | Number of qualified bidders, clarifications raised | 55% |
| 7 | Commercial Opening | Commercial bids opened and our rank known | L1 price, L1 bidder, our rank | 70% |
| 8 | Won | PO or award letter received | PO number, PO value, delivery date, billing milestones | 100% |
| 9 | Lost | Award to another bidder, or the customer dropped it | Loss reason, main competitor, L1 price if tender | 0% |

Direct deals skip stages 5 to 7.

## Forecast category

Account managers call each open deal in one of three categories. Stage sets the default and the account manager can override it with a reason.

- **Commit**: I will close it this quarter, and I would bet my number on it. Default for Technical Evaluation and Commercial Opening.
- **Best Case**: It can close this quarter if one or two things go our way. Default for Proposal and Tender Submitted.
- **Pipeline**: Real, but not this quarter, or too early to call.

## Hygiene rules checked every week

1. Every open deal has a next step and a last-activity date in the past 30 days.
2. No open deal has a close date in the past.
3. A close date pushed twice needs a reason in the review.
4. Every lost deal has a loss reason and a main competitor.
5. Every tender has a bid due date and an EMD status.

The weekly review pack (`outputs/weekly_pipeline_review.md`) lists every deal that breaks one of these rules, by account manager.
