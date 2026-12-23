# Executive decision brief | Cacima Creative Commerce

> **Independent portfolio case study.** Cacima is a fictional creative-goods commerce scenario inspired by creative-industry businesses. All observed transactions come from the historical UK giftware retailer in UCI Online Retail II, not Cacima. No Cacima client data, actual marketing spend, margins or financial results are represented.

## Decision in brief

The analysis answers whether customer acquisition can be supported by measurable repeat purchasing and contribution economics, and how to prioritize retention. It does **not** establish actual marketing ROI or causal channel performance.

| Metric | Result |
|---|---:|
| Source transaction lines | 1,067,371 |
| Confirmed duplicate cross-worksheet rows removed | 22,523 |
| Eligible identified signed lines | 808,866 |
| Full 180-day acquisition cohorts | 15 |
| First-observed buyers in those cohorts | 3,221 |
| Observed 180-day net transaction revenue | £2,823,014 |
| Observed repeat purchase rate (180-day) | 55.5% |
| Median 180-day buyer net revenue | £469.07 |
| Approximate top 1% buyer share of net revenue | 16.0% |
| Assumed fully loaded acquisition spend | £180,000 |
| Scenario CAC (weighted) | £55.88 |
| Scenario discounted 180-day contribution LTV (weighted) | £302.98 |
| Scenario LTV / CAC | 5.42× |
| First observed aggregate payback checkpoint | day 30 |

Base scenario: £12,000 per complete acquisition month; 35% contribution margin on net revenue; 10% annual discount. A ratio above 1 covers assumed acquisition cost over the measured horizon, **not all business costs or future returns**. These figures are illustrative, not the retailer's actual economics.

## 1 | Cohort health

![Cohort economics](figures/cohort_economics.svg)

The lowest scenario ratio is **2010-12 (1.30×)** and the highest is **2010-03 (13.13×)**. The top 1% of buyers account for 16.0% of net revenue, making the mean a poor proxy for a typical customer. Variation includes differences in acquisition volume, repeat orders, revenue, refunds, customer mix and the fixed assumed monthly spend; it is not attribution to advertising efficiency.

![Purchase incidence](figures/retention.svg)

Age-window purchase incidence is not a contractual retention or churn rate. All cells use the same fully observed 180-day population. For a seasonal creative-product business, use anniversary cohorts rather than comparing incomplete calendar months.

## 2 | Budget discipline and break-even CAC

![Payback curve](figures/payback.svg)

![Scenario sensitivity](figures/sensitivity.svg)

At 10% margin and 300% of baseline spend, the ratio is **0.52×**. The baseline break-even CAC is £302.98 per first-observed buyer. A modeled ratio is not a reason to scale without actual account-level cost and contribution data. Hold spend increases to controlled channel experiments and replace assumptions with finance-reconciled expense, product margin and attribution.

## 3 | Historically validated retention priorities

A 30-day observation landmark predicts net revenue over days 30–89. The model was selected by RMSE on a separate time window after training labels matured. Test customers were excluded from training and selection. There is no post-landmark transaction information in features.

| Metric | Held-out model |
|---|---:|
| Selected model | hist_gradient_boosting |
| Test customers | 316 |
| MAE | £358.50 |
| RMSE | £1,758.63 |
| Training-mean comparator RMSE | £1,951.86 |
| Relative RMSE improvement vs comparator | 9.9% |
| Mean prediction minus observed | £-91.86 |

![Holdout value bands](figures/validation.svg)

Net-revenue forecasts are not lifetime value. Holdout MAE is nearly identical to the training-mean baseline, WAPE is 114.8%, and average prediction is £91.86 below observed revenue. RMSE improvement alone does not establish operational usefulness. Large wholesale purchases make errors volatile; do not use point estimates as individual guarantees. Evaluate score-band calibration and uncertainty using the aggregate tables before operational rollout. RFM segments use only past transactions at a separate fixed date; their subsequent 90-day purchase outcomes provide descriptive validation, not treatment uplift.

## 4 | Executive action plan

1. **Finance + Growth:** capture actual spend (paid media, acquisition staff and agency cost), new customer IDs and variable contribution by product. Reconcile monthly cost to the ledger. Track observed vs truly new customers separately.
2. **Growth + Product:** test welcome/second-purchase offers on recent first-time buyers via randomized holdout; measure incremental net contribution after incentives, not just conversions.
3. **CRM:** test reactivation for repeat buyers inactive over 90 days. Separate wholesale from retail buyer types before personalizing or scaling campaigns. Avoid treating high predicted gross sales as high realized profit.
4. **Analytics:** review cohort maturity, refund leakage, changing customer mix and outlier concentration monthly; compare score bands against observed revenue and fall back to a simple baseline if performance drifts.
5. **Leadership:** use a contribution payback target and uncertainty budget, rather than a universal LTV/CAC benchmark.

## Reproducibility and boundaries

[Data policy and methodology](../docs/methodology.md) · [Data quality](data_quality.json) · [Model metrics](model_metrics.csv) · [Model splits](model_splits.csv) · [Holdout uncertainty](bootstrap_intervals.csv) · [Financial reconciliation](sql_reconciliation.csv) · [RFM segments](rfm_segments.csv) · [All aggregate outputs](./)

The overlapping source worksheets were verified and the duplicated cross-sheet rows removed; remaining line repeats are retained because their identity is ambiguous. The source has missing customer IDs, cancellations, repeated invoice lines, wholesale buyers and a limited time window, no causal advertising assignment or actual costs. Revenue is in historical GBP; no conversion to IRR or claim about Iranian demand is made. The 180-day measure excludes the value beyond day 180 and is a finite-horizon proxy only.
