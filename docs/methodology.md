# Methodology and KPI contract

## Scope and provenance

This is an independent, fictional **Cacima Creative Commerce** strategy case, not an analysis of actual Cacima operations or an employer-endorsed project. The observed data describe a UK-based online retailer of all-occasion giftware with many wholesale customers, making it a useful analog for a creative-product marketplace or commerce business. Neither the scenario company nor its costs appear in the source.

**Source:** Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. [DOI: 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D). [Repository documentation](https://archive.ics.uci.edu/dataset/502/online+retail+ii). CC BY 4.0. [License](https://creativecommons.org/licenses/by/4.0/).

Original archive: https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip

SHA-256 of archive: `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`.

Download the workbook, concatenate both sheets with a Source Sheet provenance marker, retain original column names and locally convert to CSV; no customer records are committed. The converted CSV hash in the QA output identifies the actual analytical input. CSV serialization may vary by software version; the original ZIP hash is the portable source check. Results are GBP, not converted to IRR.

## 1. Data contract

| Raw field | Role |
|---|---|
| Invoice | Invoice identifier; a C prefix indicates cancellation |
| StockCode, Description | Product identifier and description; not used for attribution |
| Quantity | Signed line quantity |
| InvoiceDate | Transaction timestamp; normalized to calendar date |
| Price | Unit price in GBP |
| Customer ID | Source customer ID; local join key only |
| Country | Reported geography; used only as UK/non-UK feature |

Grain: raw transaction **line**, not customer or order. Retained analytical population requires a customer ID, parseable date before the exclusive study end 2011-12-09, valid invoice, positive finite unit price, finite nonzero quantity, and no positive-quantity cancellation. Negative lines are treated as monetary refunds/adjustments, not as purchases. Positive gross and absolute negative adjustments reconcile to signed net revenue. All qualifying billed lines, including any shipping or other invoice adjustments, are included rather than claiming product-only revenue. The final day is excluded because coverage may be partial.

The two worksheets overlap during 1–9 December 2010. The overlapping 22,523 rows in each sheet have identical hashed line multisets including multiplicities. The pipeline verifies this before removing the earlier-sheet copy, eliminating a known duplication mechanism. Remaining identical lines within the resulting ledger are retained rather than arbitrarily deduplicated because the source has no unique line ID. Remaining repeated-line count is reported for audit. Missing-customer and invalid-line reason counts are measured after overlap resolution and can overlap; the final excluded union is distinct. Use the downloader-converted CSV with its Source Sheet marker for exact study recreation. Unidentified sales are not allocated to known buyers. Invoice count is positive-invoice distinct within each customer/horizon, not line count. First observed acquisition requires a positive sale; negative adjustments recorded before that first sale are not assigned to its acquisition cohort.

## 2. Cohort definitions

Let a customer's first observed positive purchase date be t0. Exclude customers first seen during the 90-day history burn-in (December 2009–February 2010). This reduces, but does not remove, left truncation; first observed is not proven first-ever acquisition. The study ends at the beginning of 9 Dec 2011. For a fixed 180-day study, include only entire calendar acquisition months whose final day is at least 180 days before study end. All 30/60/90/120/150/180-day curves and purchase-incidence windows use the **same eligible buyers**.

| KPI | Definition |
|---|---|
| Observed acquisition count | Distinct customers first observed purchasing in a complete eligible cohort month |
| Gross billed revenue | Sum of positive line amounts (quantity × price) |
| Refund / adjustment amount | Absolute sum of negative line amounts |
| Net transaction revenue | Gross minus refunds/adjustments |
| Repeat purchase rate | Customers with ≥2 distinct positive invoices in horizon / eligible buyers |
| Age-month purchase incidence | Buyers with ≥1 positive line in [30m, 30(m+1)) / same mature cohort denominator |
| Discounted net revenue | Σ net line amount / (1 + annual discount)^(days since acquisition/365) |
| Scenario CAC | Hypothetical fully loaded acquisition spend / first-observed buyers |
| Scenario contribution LTV(h) | Assumed contribution margin × discounted net revenue through age h / eligible buyers |
| LTV/CAC | Scenario contribution LTV / scenario CAC |
| Net contribution after CAC | Discounted scenario contribution − hypothetical acquisition spend |
| Break-even CAC | Scenario contribution LTV at selected horizon |
| Payback checkpoint | First 30-day checkpoint at which cumulative discounted contribution covers scenario acquisition spend; later refunds can reverse the crossing |

CAC has one acquisition cohort denominator, not number of orders or website visitors. LTV is a discounted, finite 180-day contribution **proxy**, not infinite-horizon CLV. The margin is a single illustrative net-revenue contribution factor, not accounting gross margin; it implicitly treats all revenue/refunds alike and excludes non-variable corporate overhead, tax, inventory timing and working capital. Assumptions: £12,000/month, 35% base contribution margin, 10% annual discount. £12,000 is a transparent illustrative budget, not estimated from the source. Sensitivity varies spend 0.75–6× and margin 10–50%; no causal elasticity in customer volume is assumed. Weighted portfolio ratio = total discounted contribution / total spend, not mean of cohort ratios.

Do not infer channels, attribution, actual CAC, return on ad spend, customer conversion rate, or actual profitability: the dataset has no spend, impression, visit, margin, attribution or campaign records. For live implementation, join a finance-approved acquisition cost ledger by date/channel and cohort attribution; reconcile spend and customer counts before reporting.

## 3. Forecast validation protocol

Objective: predict **signed net revenue in days 30–89** for a first-observed buyer, after observing days 0–29. This permits 30-day post-acquisition prioritization; it is not a pre-acquisition scoring model. Features are transaction counts, active days, gross and refunds, signed net, positive units, days since last purchase, first-day gross, and a binary non-UK indicator (first positive invoice, ties resolved by invoice ordering). Negative future revenue is allowed. No later transactions, cohort label, or total lifetime spending enter model inputs.

Intervening embargo windows allow full 90-day outcome maturity before the next period starts:

| Split | Acquisition dates (start inclusive, end exclusive) |
|---|---|
| Train | 2010-03-01 to 2010-09-01 |
| Model selection | 2010-12-01 to 2011-03-01 |
| Untouched test | 2011-06-01 to 2011-09-01 |

Window bounds are fixed in the implementation. The training-mean comparator, ridge regression on standardized signed-log features and shallow histogram gradient boosting are fitted on train only. Select the lowest RMSE on model-selection customers; RMSE emphasizes large forecast errors in financial planning. Report MAE, RMSE, signed mean bias, WAPE = sum absolute errors / sum absolute realized net revenue, score-band means and holdout comparison; never claim that a complex model must win. No retraining on test data. Report 500 seeded customer bootstrap intervals (conditional on fitted model and holdout period; not confidence about seasonality, causal effects or time shifts). Permutation importance on the fixed holdout is descriptive, not causal, and correlated features can mask relative importance. Score bands are quantile-derived on holdout predictions and preserve ties; use for retrospective descriptive calibration, not fixed production cutoffs.

The cohort-based test is held out from fitting, but the public dataset is historical; this is a backtest, not evidence of live Iranian performance. The source population likely combines retail and wholesale; large buyers and seasonality can dominate aggregates. Future work: pre-registered rolling-origin windows, separate validated buyer types, a temporal stress test, and margin/cost-aware random experiments.

## 4. RFM and CRM

Fixed cutoff 2011-06-01, previous 180 days of positive purchases, signed net revenue, distinct invoice count and recency. Define high-value active as recency ≤45 days, ≥3 invoices and monetary ≥75th percentile; at-risk repeat as recency >90 days and ≥2 invoices; recent one-time as one invoice and recency ≤45; older one-time as remaining one-invoice customers; others as other active repeat. Evaluate their subsequent 90-day purchase incidence and net revenue only after assigning segments. These are operationally interpretable illustrative thresholds; no claim of uplift, customer intent or causal churn.

## 5. Engineering and privacy

Pandas constructs the panel, SQLite independently derives first observed acquisition and mature signed revenue/repeat metrics from retained transaction lines. The pipeline requires cohort-level exact count and numerical reconciliation, otherwise it fails. Unit tests cover boundaries, no future information in features, refunds, acquisition washout, missing IDs, duplicate ambiguity, weighted scenario mechanics, and SQL mismatches. Output is aggregate CSVs, plots, metadata and a public executive report. Raw data and any customer-level predictions remain local. See [BI handoff](bi_handoff.md).
