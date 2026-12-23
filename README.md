# Cacima Creative Commerce | Customer Economics & Growth Analytics

**V2.0 · End-to-end customer analytics · Python, SQL, BI-ready reporting**

A portfolio case study by **Reza Gholami** on how a fictional creative-goods commerce business can evaluate customer acquisition economics, repeat purchasing, contribution value and retention priorities.

> **Data and brand disclosure:** Cacima is a fictional case-study scenario inspired by creative-industry businesses. The observed data come from UCI's historical UK giftware retailer; this is not actual Cacima company data, a client engagement, or actual marketing/financial performance. CAC, contribution margins and cash recovery are explicitly modeled scenarios. No actual spend or cost data are available.

## Explore the project without running code

| Deliverable | What it answers |
|---|---|
| [Executive decision brief](reports/executive_brief.md) | What does the evidence mean for growth, finance and CRM? |
| [Methodology & KPI contract](docs/methodology.md) · [Model card](docs/model_card.md) | How are cohorts, refunds, CAC, LTV and time splits defined? |
| [Data quality and provenance](reports/data_quality.json) | Which transactions were retained and why? |
| [Cohort economics](reports/cohort_180d.csv) & [sensitivity](reports/scenario_grid.csv) | How do contribution and assumed costs change break-even? |
| [Customer forecast evaluation](reports/model_metrics.csv) & [uncertainty](reports/bootstrap_intervals.csv) | How well does the predictive model generalize? |
| [RFM segments](reports/rfm_segments.csv) | Which retention hypotheses deserve experimental validation? |
| [SQL reconciliation](sql/reconcile.sql) & [output](reports/sql_reconciliation.csv) | Can a second calculation reconcile financial metrics? |
| [Power BI handoff](docs/bi_handoff.md) | What are the grains, measures and dashboard design? |

## Selected results

| Evidence | Finding |
|---|---:|
| Original transaction lines | 1,067,371 |
| Proven cross-worksheet duplicate copies removed | 22,523 |
| Retained identifiable signed lines | 808,866 |
| Complete acquisition cohorts, 180-day maturity | 15 |
| First-observed buyers in those cohorts | 3,221 |
| Observed net transaction revenue over 180 days | £2.82m |
| **Scenario CAC / observed new buyer** | £55.88 |
| **Scenario discounted 180-day contribution LTV / buyer** | £302.98 |
| **Scenario LTV/CAC** | 5.42× |
| Holdout selected forecast model | Histogram Gradient Boosting |
| Holdout RMSE relative improvement vs training-mean comparator | 9.9% |

The acquisition scenario assumes £12,000 per full month, a 35% contribution margin and 10% annual discount. These ratios are **not observed business performance**, and finite-horizon contribution is **not** unrestricted lifetime value. The forecast's mean absolute error is almost unchanged versus the simple baseline, with substantial uncertainty and underprediction of mean revenue; it is not ready for automated decisions.

![Cohort economics](reports/figures/cohort_economics.svg)

![Mature customer purchase incidence](reports/figures/retention.svg)

## Analytical architecture

```text
UCI workbook (2 years)
  └── Local ingestion and source checksum
      └── Data quality + signed invoice-line ledger
          ├── First-observed buyer → fixed 180-day cohort panel
          │   ├── Net revenue, returns, repeat rate and value concentration
          │   ├── Scenario CAC, contribution LTV, payback, stress tests
          │   └── Independent SQLite reconciliation
          ├── Day-30 features → time-ordered train / selection / holdout
          │   └── Mean comparator, Ridge, HistGradientBoosting; uncertainty
          └── As-of RFM segmentation → subsequent outcome validation
              └── Aggregate CSVs, executive report, SVGs, BI specification
```

[Acquisition payback](reports/figures/payback.svg) · [Cost/margin sensitivity](reports/figures/sensitivity.svg) · [Forecast holdout calibration](reports/figures/validation.svg)

## Run locally

Requires Python 3.11 or 3.12. Clone this repository, then from its root:

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

python -m pip install ".[test]"
python -m cacima.download --sha256 572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb
python -m cacima.pipeline --out reports_reproduced
python -m pytest -q
```

The public dataset archive is approximately 44 MB; reading the workbook and processing the dataset can take several minutes. Only aggregate outputs are published. To regenerate without downloading, keep the converted source under data/ locally and run the pipeline.

[![CI](https://github.com/rezagholami99r/customer-ltv-cac-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/rezagholami99r/customer-ltv-cac-analysis/actions/workflows/ci.yml)

CI runs deterministic unit tests on Python 3.11 and 3.12. A manually triggered reproduction job downloads the pinned archive, runs the full analytical pipeline and uploads regenerated aggregate results.

## Data attribution and limitations

Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. [DOI](https://doi.org/10.24432/C5CG6D). Licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Source and transformation documentation](docs/data_source.md).

The original data are UK giftware transactions (2009–2011), including wholesalers and missing customer IDs. Acquisition refers to first observation after a washout, not verified new-to-business customers. Actual marketing spend, margins, channel exposure and causal campaign outcomes are unavailable. Results cannot be generalized to Iranian creative businesses without local data and validation. See [methodology](docs/methodology.md) for precise definitions and boundaries.
