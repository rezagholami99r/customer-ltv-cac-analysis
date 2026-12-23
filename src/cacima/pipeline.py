"""Run the end-to-end public case study; write only aggregate outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .economics import (load_transactions, acquisition_frame, build_cohorts, scenario_grid,
                         BASE_MARGIN, MONTHLY_BUDGET, concentration)
from .model import fit_validate, rfm_segments

def reconcile(lines, summary, query):
    with sqlite3.connect(":memory:") as conn:
        x=lines[["customer","date","invoice","net"]].copy()
        x["date"]=x.date.dt.strftime("%Y-%m-%d")
        x.to_sql("transactions",conn,index=False)
        conn.execute("CREATE INDEX idx_customer_date ON transactions(customer,date)")
        sql=pd.read_sql_query(query.read_text(),conn)
    fields=["cohort","customers","net_gbp","gross_gbp","refunds_gbp","repeat_rate"]
    p=summary[fields].sort_values("cohort").reset_index(drop=True)
    s=sql[fields].sort_values("cohort").reset_index(drop=True)
    pd.testing.assert_frame_equal(p,s,check_dtype=False,rtol=1e-10,atol=1e-6)
    return sql

def chart_style():
    plt.rcParams.update({"figure.facecolor":"white","axes.facecolor":"#f8fafc","axes.spines.top":False,
                         "axes.spines.right":False,"font.family":"DejaVu Sans","font.size":10,
                         "axes.titleweight":"bold","axes.titlecolor":"#142b40","svg.fonttype":"none","svg.hashsalt":"cacima-v2"})

def charts(out,summary,curves,retention,grid,comparisons,bands):
    chart_style()
    folder=out/"figures"; folder.mkdir(exist_ok=True)
    def save(fig,name):
        fig.tight_layout()
        fig.savefig(folder/f"{name}.svg",bbox_inches="tight",metadata={"Date":None})
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(11,4.6))
    ix=np.arange(len(summary))
    ax.bar(ix-.2,summary.scenario_ltv_gbp,.4,label="180-day contribution LTV",color="#157f87")
    ax.bar(ix+.2,summary.scenario_cac_gbp,.4,label="Scenario CAC",color="#e2a04b")
    ax.set_xticks(ix,summary.cohort,rotation=45,ha="right"); ax.set_ylabel("GBP / observed new buyer")
    ax.set_title("Acquisition economics by mature cohort | assumed costs and margins")
    ax.legend(frameon=False); ax.grid(axis="y",alpha=.2); save(fig,"cohort_economics")
    mat=retention.pivot(index="cohort",columns="age_month",values="purchase_incidence").sort_index()
    fig,ax=plt.subplots(figsize=(8,6))
    im=ax.imshow(mat,aspect="auto",cmap="YlGnBu",vmin=0,vmax=1)
    ax.set_xticks(range(len(mat.columns)),[f"{a*30}–{a*30+29}" for a in mat.columns])
    ax.set_yticks(range(len(mat)),mat.index); ax.set_xlabel("Age since first observed purchase (days)")
    ax.set_title("Purchase incidence, fixed mature cohort denominators")
    for i in range(len(mat)):
        for j in range(len(mat.columns)):
            v=mat.iloc[i,j]; ax.text(j,i,f"{v:.0%}",ha="center",va="center",color="white" if v>.65 else "#142b40",fontsize=8)
    fig.colorbar(im,ax=ax,label="Share with positive purchase"); save(fig,"retention")
    agg=curves.groupby("horizon_days").agg(n=("customers","sum"),spend=("assumed_spend_gbp","sum"),
                        net=("discounted_net_gbp","sum"))
    fig,ax=plt.subplots(figsize=(8,4))
    ax.plot(agg.index,BASE_MARGIN*agg.net/agg.n,marker="o",color="#157f87",label="Discounted contribution / buyer")
    ax.plot(agg.index,agg.spend/agg.n,ls="--",color="#d08136",label="Scenario CAC / buyer")
    ax.set_title("Discounted contribution recovery | 180-day mature universe");ax.set_ylabel("GBP / buyer")
    ax.set_xlabel("Days since first observed purchase");ax.legend(frameon=False);ax.grid(alpha=.2);save(fig,"payback")
    mat=grid.pivot(index="margin",columns="spend_multiplier",values="ltv_cac_ratio")
    fig,ax=plt.subplots(figsize=(7,3.8))
    im=ax.imshow(mat,aspect="auto",cmap="RdYlGn",norm=matplotlib.colors.TwoSlopeNorm(vmin=0,vcenter=1,vmax=max(2,mat.max().max())))
    ax.set_xticks(range(len(mat.columns)),[f"{v:.0%}" for v in mat.columns])
    ax.set_yticks(range(len(mat)),[f"{v:.0%}" for v in mat.index])
    for i in range(len(mat)):
        for j in range(len(mat.columns)):
            ax.text(j,i,f"{mat.iloc[i,j]:.2f}×",ha="center",va="center",color="#142b40",fontweight="bold")
    ax.set_xlabel("Spend vs baseline");ax.set_ylabel("Assumed contribution margin");ax.set_title("Sensitivity | contribution LTV / scenario CAC")
    save(fig,"sensitivity")
    b=bands.sort_values("predicted_mean_gbp")
    fig,ax=plt.subplots(figsize=(7.5,4))
    xx=np.arange(len(b))
    ax.bar(xx-.2,b.actual_mean_gbp,.4,label="Observed",color="#157f87")
    ax.bar(xx+.2,b.predicted_mean_gbp,.4,label="Predicted",color="#e2a04b")
    ax.set_xticks(xx,[f"Band {i+1}\nn={n}" for i,n in enumerate(b.customers)])
    ax.set_ylabel("Mean future 60-day net revenue (GBP)");ax.set_title("Untouched holdout | score band calibration")
    ax.legend(frameon=False);ax.grid(axis="y",alpha=.2);save(fig,"validation")

def report(out,qa,summary,curves,grid,selected,cmp,split,segments,conc):
    n=summary.customers.sum(); net=summary.net_gbp.sum(); spend=summary.assumed_spend_gbp.sum()
    ltv=BASE_MARGIN*summary.discounted_net_gbp.sum()/n; cac=spend/n
    worst=summary.loc[summary.ltv_cac_ratio.idxmin()]; best=summary.loc[summary.ltv_cac_ratio.idxmax()]
    hold=cmp[cmp.split.eq("test_selected")].iloc[0]; base=cmp[cmp.split.eq("test_baseline")].iloc[0]
    ratio=ltv/cac
    aggregate=curves.groupby("horizon_days")[["discounted_net_gbp","assumed_spend_gbp"]].sum()
    reach=aggregate.index[BASE_MARGIN*aggregate.discounted_net_gbp>=aggregate.assumed_spend_gbp]
    payback=f"day {reach.min()}" if len(reach) else "not reached by day 180"
    pessim=grid[(grid.margin.eq(.10))&(grid.spend_multiplier.eq(3))].iloc[0]
    portfolio=conc[conc.cohort.eq("ALL")].iloc[0]
    test_lift=1-hold.rmse_gbp/base.rmse_gbp
    rep=segments.loc[segments.segment.eq("at_risk_repeat")]
    text=f"""# Executive decision brief | Cacima Creative Commerce

> **Independent portfolio case study.** Cacima is a fictional creative-goods commerce scenario inspired by creative-industry businesses. All observed transactions come from the historical UK giftware retailer in UCI Online Retail II, not Cacima. No Cacima client data, actual marketing spend, margins or financial results are represented.

## Decision in brief

The analysis answers whether customer acquisition can be supported by measurable repeat purchasing and contribution economics, and how to prioritize retention. It does **not** establish actual marketing ROI or causal channel performance.

| Metric | Result |
|---|---:|
| Source transaction lines | {qa['raw_lines']:,} |
| Confirmed duplicate cross-worksheet rows removed | {qa['confirmed_cross_sheet_copies_removed']:,} |
| Eligible identified signed lines | {qa['retained_lines']:,} |
| Full 180-day acquisition cohorts | {len(summary)} |
| First-observed buyers in those cohorts | {n:,} |
| Observed 180-day net transaction revenue | £{net:,.0f} |
| Observed repeat purchase rate (180-day) | {portfolio.repeat_rate:.1%} |
| Median 180-day buyer net revenue | £{portfolio.net_median_gbp:,.2f} |
| Approximate top 1% buyer share of net revenue | {portfolio.top_1pct_net_share:.1%} |
| Assumed fully loaded acquisition spend | £{spend:,.0f} |
| Scenario CAC (weighted) | £{cac:,.2f} |
| Scenario discounted 180-day contribution LTV (weighted) | £{ltv:,.2f} |
| Scenario LTV / CAC | {ratio:.2f}× |
| First observed aggregate payback checkpoint | {payback} |

Base scenario: £{MONTHLY_BUDGET:,.0f} per complete acquisition month; {BASE_MARGIN:.0%} contribution margin on net revenue; 10% annual discount. A ratio above 1 covers assumed acquisition cost over the measured horizon, **not all business costs or future returns**. These figures are illustrative, not the retailer's actual economics.

## 1 | Cohort health

![Cohort economics](figures/cohort_economics.svg)

The lowest scenario ratio is **{worst.cohort} ({worst.ltv_cac_ratio:.2f}×)** and the highest is **{best.cohort} ({best.ltv_cac_ratio:.2f}×)**. The top 1% of buyers account for {portfolio.top_1pct_net_share:.1%} of net revenue, making the mean a poor proxy for a typical customer. Variation includes differences in acquisition volume, repeat orders, revenue, refunds, customer mix and the fixed assumed monthly spend; it is not attribution to advertising efficiency.

![Purchase incidence](figures/retention.svg)

Age-window purchase incidence is not a contractual retention or churn rate. All cells use the same fully observed 180-day population. For a seasonal creative-product business, use anniversary cohorts rather than comparing incomplete calendar months.

## 2 | Budget discipline and break-even CAC

![Payback curve](figures/payback.svg)

![Scenario sensitivity](figures/sensitivity.svg)

At 10% margin and 300% of baseline spend, the ratio is **{pessim.ltv_cac_ratio:.2f}×**. The baseline break-even CAC is £{ltv:,.2f} per first-observed buyer. A modeled ratio is not a reason to scale without actual account-level cost and contribution data. Hold spend increases to controlled channel experiments and replace assumptions with finance-reconciled expense, product margin and attribution.

## 3 | Historically validated retention priorities

A 30-day observation landmark predicts net revenue over days 30–89. The model was selected by RMSE on a separate time window after training labels matured. Test customers were excluded from training and selection. There is no post-landmark transaction information in features.

| Metric | Held-out model |
|---|---:|
| Selected model | {selected} |
| Test customers | {int(hold.n):,} |
| MAE | £{hold.mae_gbp:,.2f} |
| RMSE | £{hold.rmse_gbp:,.2f} |
| Training-mean comparator RMSE | £{base.rmse_gbp:,.2f} |
| Relative RMSE improvement vs comparator | {test_lift:.1%} |
| Mean prediction minus observed | £{hold.bias_gbp:,.2f} |

![Holdout value bands](figures/validation.svg)

Net-revenue forecasts are not lifetime value. Holdout MAE is nearly identical to the training-mean baseline, WAPE is {hold.wape:.1%}, and average prediction is £{abs(hold.bias_gbp):,.2f} {"below" if hold.bias_gbp<0 else "above"} observed revenue. RMSE improvement alone does not establish operational usefulness. Large wholesale purchases make errors volatile; do not use point estimates as individual guarantees. Evaluate score-band calibration and uncertainty using the aggregate tables before operational rollout. RFM segments use only past transactions at a separate fixed date; their subsequent 90-day purchase outcomes provide descriptive validation, not treatment uplift.

## 4 | Executive action plan

1. **Finance + Growth:** capture actual spend (paid media, acquisition staff and agency cost), new customer IDs and variable contribution by product. Reconcile monthly cost to the ledger. Track observed vs truly new customers separately.
2. **Growth + Product:** test welcome/second-purchase offers on recent first-time buyers via randomized holdout; measure incremental net contribution after incentives, not just conversions.
3. **CRM:** test reactivation for repeat buyers inactive over 90 days. Separate wholesale from retail buyer types before personalizing or scaling campaigns. Avoid treating high predicted gross sales as high realized profit.
4. **Analytics:** review cohort maturity, refund leakage, changing customer mix and outlier concentration monthly; compare score bands against observed revenue and fall back to a simple baseline if performance drifts.
5. **Leadership:** use a contribution payback target and uncertainty budget, rather than a universal LTV/CAC benchmark.

## Reproducibility and boundaries

[Data policy and methodology](../docs/methodology.md) · [Data quality](data_quality.json) · [Model metrics](model_metrics.csv) · [Model splits](model_splits.csv) · [Holdout uncertainty](bootstrap_intervals.csv) · [Financial reconciliation](sql_reconciliation.csv) · [RFM segments](rfm_segments.csv) · [All aggregate outputs](./)

The overlapping source worksheets were verified and the duplicated cross-sheet rows removed; remaining line repeats are retained because their identity is ambiguous. The source has missing customer IDs, cancellations, repeated invoice lines, wholesale buyers and a limited time window, no causal advertising assignment or actual costs. Revenue is in historical GBP; no conversion to IRR or claim about Iranian demand is made. The 180-day measure excludes the value beyond day 180 and is a finite-horizon proxy only.
"""
    (out/"executive_brief.md").write_text(text,encoding="utf-8")

def run(data,out,query):
    out.mkdir(parents=True,exist_ok=True)
    lines,qa=load_transactions(data)
    x=acquisition_frame(lines)
    qa["first_observed_buyers_after_washout"]=int(x.customer.nunique())
    summary,curves,retention=build_cohorts(x)
    grid=scenario_grid(summary)
    conc=concentration(x,summary)
    from .economics import feature_frame
    frame=feature_frame(x)
    selected,cmp,bands,coh,imp,ci,split=fit_validate(frame)
    seg=rfm_segments(lines)
    sql=reconcile(lines,summary,query)
    qa["sql_reconciliation"]="PASS"
    qa["model_selected"]=selected
    for name,obj in {"cohort_180d":summary,"cohort_curves":curves,"retention":retention,"scenario_grid":grid,
                     "concentration":conc,"model_metrics":cmp,"score_bands":bands,"model_test_by_cohort":coh,"permutation_importance":imp,
                     "bootstrap_intervals":ci,"model_splits":split,"rfm_segments":seg,"sql_reconciliation":sql}.items():
        obj.to_csv(out/f"{name}.csv",index=False,float_format="%.8f")
    (out/"data_quality.json").write_text(json.dumps(qa,indent=2)+"\n")
    charts(out,summary,curves,retention,grid,cmp,bands)
    report(out,qa,summary,curves,grid,selected,cmp,split,seg,conc)
    print(f"Completed: {len(lines):,} retained lines; {len(summary)} mature cohorts; {selected}; SQL PASS")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=Path("data/online_retail_II.csv"))
    p.add_argument("--out",type=Path,default=Path("reports"))
    p.add_argument("--sql",type=Path,default=Path("sql/reconcile.sql"))
    a=p.parse_args()
    run(a.data,a.out,a.sql)

if __name__=="__main__":
    main()
