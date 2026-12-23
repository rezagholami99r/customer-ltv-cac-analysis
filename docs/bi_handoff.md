# BI semantic model handoff (Power BI / SQL)

The repo publishes aggregate tables so dashboards can be rebuilt without loading customer identifiers. This is a specification and CSV export, **not** a shipped Power BI .pbix file.

## Grains and relationships

- Dimension Cohort: unique `cohort` strings as month-start dates.
- FactCohort180: one complete acquisition cohort; financial KPIs and counts.
- FactCurve: one cohort × horizon_days; the same mature population repeated across horizons.
- FactRetention: one cohort × age_month; customers and active_customers.
- FactScenario: one margin × spend_multiplier; portfolio-level, no cohort relationship.
- FactModelMetrics: model × split; not additive.
- FactRFM: one segment, fixed cutoff; no relationship to acquisition cohorts.

One-to-many single-direction Cohort relationships to the first three facts; disconnected scenario and model facts. Do not join facts to one another; doing so creates many-to-many fan-out. A separate time/horizon dimension can filter FactCurve; require a single horizon in financial measures. Do not sum repeated customer counts across horizons or age windows.

## Example Power BI measures

Import CSVs from reports/. Use appropriate types: currency GBP, percentage, integer and cohort date. Sample DAX using the 180-day fact:

```dax
Observed Buyers = SUM(FactCohort180[customers])
Observed Net GBP = SUM(FactCohort180[net_gbp])
Scenario Spend GBP = SUM(FactCohort180[assumed_spend_gbp])
Scenario CAC GBP = DIVIDE([Scenario Spend GBP], [Observed Buyers])
Discounted Contribution GBP =
    SUMX(FactCohort180, FactCohort180[discounted_net_gbp] * 0.35)
Scenario LTV GBP = DIVIDE([Discounted Contribution GBP], [Observed Buyers])
Scenario Ratio = DIVIDE([Discounted Contribution GBP], [Scenario Spend GBP])
Weighted Repeat Rate =
    DIVIDE(SUMX(FactCohort180,
       FactCohort180[customers] * FactCohort180[repeat_rate]), [Observed Buyers])
Purchase Incidence =
    IF(HASONEVALUE(FactRetention[age_month]),
        DIVIDE(SUM(FactRetention[active_customers]), SUM(FactRetention[customers])))
```

DAX above is illustrative handoff logic rather than an executed semantic model. The reported Python and SQL outputs reconcile.

## Dashboard layout

1. **Executive unit economics:** weighted scenario CAC, LTV, LTV/CAC, payback; conspicuous "hypothetical margin and spend" annotation.
2. **Cohort and retention:** curve, purchase-incidence matrix, gross/refund bridge, drillthrough to cohort aggregates.
3. **Sensitivity and decision thresholds:** disconnected margin/spend grid, break-even CAC, contribution.
4. **CRM and predictive quality:** segment sizes, model selection/holdout metrics, predicted vs observed score bands, uncertainty intervals, and date coverage.

Use these tables as a single source of aggregate truth. For a live implementation, retain transaction-line IDs, customer acquisition dimension, actual marketing-spend fact at date × channel × campaign grain, product cost and attribution policy; never sum campaign spend after joining to buyer-grain transactions.

The separate concentration export is one cohort plus an ALL summary row; filter out ALL when aggregating cohort charts. Top-1%-share and median are nonadditive and cannot be summed.
