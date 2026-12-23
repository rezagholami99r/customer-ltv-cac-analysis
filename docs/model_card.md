# Model card | Day-30 customer revenue forecast

## Intended use and decision boundary

A retrospective research model for **fictional Cacima Creative Commerce** to rank customers for exploratory CRM planning after they have 30 days of observed buying history. Target: signed net billed revenue in the next 60 days. It does not predict actual CAC, customer profitability, causal response to treatment, pre-acquisition intent, contractual churn, or full lifetime value.

**Status: research only, not authorized for automated targeting or financial decisions.** The training-mean comparator remains an appropriate fallback; the selected model's holdout MAE is almost unchanged, uncertainty is large, and portfolio revenue is underpredicted.

## Data

Historical UK giftware retailer; wholesale and retail customers mixed, missing IDs excluded, overlapping worksheets verified and reconciled. One row per eligible customer at the day-30 landmark. No direct personal identifiers in model features or published outputs. See [source](data_source.md) and [methodology](methodology.md).

## Training and evaluation

- Training: March–August 2010. Selection: December 2010–February 2011. Holdout: June–August 2011. Each earlier label window matures before the next acquisition window opens.
- Candidate algorithms: training-mean benchmark, standardized signed-log-feature Ridge, fixed-capacity Histogram Gradient Boosting.
- Selection metric: RMSE (GBP), no holdout tuning. Output can be negative, as signed future revenue can be negative.
- Evaluate MAE, RMSE, signed bias, WAPE, score-band means and seeded customer bootstrap intervals.
- Published [split summary](../reports/model_splits.csv), [metrics](../reports/model_metrics.csv), [holdout intervals](../reports/bootstrap_intervals.csv), [monthly results](../reports/model_test_by_cohort.csv), [score bands](../reports/score_bands.csv), and [permutation feature importance](../reports/permutation_importance.csv).

## Findings and risk

The selected Histogram Gradient Boosting model improves holdout RMSE relative to the constant training-mean baseline, but the improvement is sensitive to very large buyers and the overall errors remain large. Score-band means broadly rise but are not perfectly calibrated; the lowest predicted band can contain material realized revenue. Recency and purchase value features exhibit useful signal in permutation diagnostics, but this is not causal evidence. Observed buyer type, product margin and treatment responsiveness are absent. Geographic mix is represented only by a UK/non-UK indicator; this is not sufficient for fair or safe automated customer treatment. Do not equate predicted revenue with willingness to buy or incremental campaign response.

## Deployment gates (not completed)

1. Local domain and feature provenance verification; reliable customer identity.
2. Rolling vintage evaluation with outlier-sensitive and robust error metrics, buyer-type disaggregation, segment sample sizes, calibration and interval coverage.
3. Finance reconciled contribution costs and a decision rule based on incremental contribution after incentive cost.
4. Controlled experiment and holdout comparison; privacy and appropriate human review.
5. Periodic drift, forecast bias and outcome monitoring. Revert to approved simple baseline if tolerance gates fail.

This case study neither deploys a model nor makes claims about the real Cacima business.
