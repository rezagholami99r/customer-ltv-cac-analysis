"""Transaction policy, acquisition cohorts and contribution economics."""
from __future__ import annotations

import hashlib
from pathlib import Path
import numpy as np
import pandas as pd

WASHOUT = pd.Timestamp("2010-03-01")
END = pd.Timestamp("2011-12-09")  # exclusive: final calendar day may be incomplete
HORIZONS = (30, 60, 90, 120, 150, 180)
BASE_MARGIN = 0.35
ANNUAL_DISCOUNT = 0.10
MONTHLY_BUDGET = 12000.0  # hypothetical fully loaded acquisition expense, GBP/month
FEATURES = ["orders_30d", "active_days_30d", "gross_30d", "refunds_30d",
            "net_30d", "units_30d", "days_since_last_sale", "first_day_gross",
            "outside_uk"]

def load_transactions(path: Path) -> tuple[pd.DataFrame, dict]:
    """Retain identifiable signed transaction lines, including refunds.

    Verified duplicate cross-worksheet copies are removed; ambiguous exact repeated lines within sheets remain.
    Positive cancellation quantities are excluded rather than reinterpreted.
    """
    raw = pd.read_csv(path, low_memory=False)
    raw.columns = raw.columns.str.strip().str.lower().str.replace(" ", "", regex=False)
    raw = raw.rename(columns={"invoiceno":"invoice", "customerid":"customer",
                              "customer":"customer", "unitprice":"price", "invoicedate":"date"})
    required = {"invoice", "customer", "date", "quantity", "price", "country"}
    if not required.issubset(raw.columns):
        raise ValueError(f"Missing columns: {required-set(raw.columns)}; got {list(raw.columns)}")
    input_lines=len(raw)
    cross_sheet_removed=0
    # The published worksheets overlap 1–9 Dec 2010. Remove the earlier-sheet
    # copy only after proving the overlap has the same line multiset (including
    # multiplicities); preserve ambiguous repeated lines inside each worksheet.
    if "sourcesheet" in raw.columns:
        sheets=list(raw.sourcesheet.drop_duplicates())
        if len(sheets)!=2 or raw.sourcesheet.isna().any():
            raise ValueError("Expected the two original worksheets and their provenance.")
        a=raw[raw.sourcesheet.eq(sheets[0])]
        b=raw[raw.sourcesheet.eq(sheets[1])]
        ad=pd.to_datetime(a.date,format="mixed",errors="raise")
        bd=pd.to_datetime(b.date,format="mixed",errors="raise")
        if ad.min()>=bd.min():
            raise ValueError("Unexpected worksheet chronology.")
        h1=pd.util.hash_pandas_object(a.loc[ad.ge(bd.min())].drop(columns="sourcesheet"),index=False).value_counts().sort_index()
        h2=pd.util.hash_pandas_object(b.loc[bd.le(ad.max())].drop(columns="sourcesheet"),index=False).value_counts().sort_index()
        if not h1.equals(h2):
            raise ValueError("Worksheet overlap is not an identical line multiset; investigate source.")
        cross_sheet_removed=int(ad.ge(bd.min()).sum())
        raw=pd.concat([a.loc[ad.lt(bd.min())],b],ignore_index=True).drop(columns="sourcesheet")
    x = raw.copy()
    x["date"] = pd.to_datetime(x.date, format="mixed", errors="coerce").dt.normalize()
    x["price"] = pd.to_numeric(x.price, errors="coerce")
    x["quantity"] = pd.to_numeric(x.quantity, errors="coerce")
    valid_id = pd.to_numeric(x.customer, errors="coerce").notna()
    valid_date = x.date.notna() & (x.date < END)
    valid_value = np.isfinite(x.price) & np.isfinite(x.quantity) & (x.price > 0) & (x.quantity != 0)
    cancel = x.invoice.astype(str).str.upper().str.startswith("C")
    valid_invoice = x.invoice.notna() & ~(cancel & (x.quantity > 0))
    keep = valid_id & valid_date & valid_value & valid_invoice
    qa = {
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "raw_lines": int(input_lines), "confirmed_cross_sheet_copies_removed":cross_sheet_removed,
        "lines_after_overlap_resolution":int(len(x)), "missing_customer_lines": int((~valid_id).sum()),
        "invalid_or_outside_date_lines": int((~valid_date).sum()),
        "invalid_value_lines": int((~valid_value).sum()),
        "invalid_invoice_lines": int((~valid_invoice).sum()),
        "exact_repeat_lines_beyond_first": int(raw.duplicated().sum()),
        "retained_lines": int(keep.sum()), "excluded_lines_after_overlap": int((~keep).sum()),
        "total_excluded_lines":int((~keep).sum())+cross_sheet_removed,
    }
    # Exclusion reason counts overlap; union is reported independently.
    x = x.loc[keep, ["invoice","customer","date","quantity","price","country"]].copy()
    x["customer"] = pd.to_numeric(x.customer).astype("int64").astype(str)
    x["invoice"] = x.invoice.astype(str)
    x["net"] = x.quantity * x.price
    x["gross"] = x.net.clip(lower=0)
    x["refund"] = -x.net.clip(upper=0)
    qa.update({"customers_any_transaction":int(x.customer.nunique()),
               "net_gbp":float(x.net.sum()), "gross_gbp":float(x.gross.sum()),
               "refund_gbp":float(x.refund.sum()),
               "positive_orders":int(x.loc[x.net.gt(0), "invoice"].nunique()),
               "start_date":str(x.date.min().date()), "end_date_exclusive":str(END.date())})
    return x, qa

def acquisition_frame(lines: pd.DataFrame) -> pd.DataFrame:
    """First *observed* purchase; 90-day history burn-in does not prove true acquisition."""
    sales = lines[lines.net.gt(0)]
    first = sales.groupby("customer").date.min().rename("acquired")
    first = first[first.ge(WASHOUT)]
    x = lines.merge(first, on="customer", how="inner", validate="many_to_one")
    x["age"] = (x.date - x.acquired).dt.days
    x = x[x.age.ge(0)].copy()
    x["cohort"] = x.acquired.dt.to_period("M").astype(str)
    return x

def horizon_values(x: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Only customers observed for the full horizon; include zero-activity periods."""
    base = x[["customer","acquired","cohort"]].drop_duplicates()
    base = base[base.acquired + pd.to_timedelta(horizon, unit="D") <= END]
    w = x[x.age.lt(horizon)]
    vals = w.groupby("customer")[["net","gross","refund"]].sum()
    orders = w[w.net.gt(0)].groupby("customer").invoice.nunique().rename("orders")
    out = base.join(vals, on="customer").join(orders, on="customer")
    out["orders"] = out.orders.fillna(0).astype(int)
    # Discount each line at its age. Margin is applied later, not inferred from sales.
    discounted = (w.net / (1 + ANNUAL_DISCOUNT)**(w.age/365)).groupby(w.customer).sum()
    return out.join(discounted.rename("discounted_net"), on="customer")

def build_cohorts(x: pd.DataFrame) -> tuple[pd.DataFrame,pd.DataFrame,pd.DataFrame]:
    """Use exactly the same mature customers for all horizons and CAC denominators."""
    eligible = horizon_values(x, 180)
    # Only complete acquisition calendar months; no partial month budget allocation.
    cohort_end = pd.PeriodIndex(eligible.cohort, freq="M").to_timestamp(how="end").normalize()
    eligible = eligible[(cohort_end + pd.Timedelta(days=180)) <= END]
    ids = set(eligible.customer)
    z = x[x.customer.isin(ids)]
    curves = []
    for h in HORIZONS:
        v = horizon_values(z, h)
        g = v.groupby("cohort").agg(customers=("customer","size"), net_gbp=("net","sum"),
            discounted_net_gbp=("discounted_net","sum"), gross_gbp=("gross","sum"),
            refunds_gbp=("refund","sum"), repeat_rate=("orders",lambda s: (s>=2).mean()))
        g["horizon_days"] = h
        g["assumed_spend_gbp"] = MONTHLY_BUDGET
        g["scenario_cac_gbp"] = g.assumed_spend_gbp/g.customers
        g["scenario_ltv_gbp"] = BASE_MARGIN*g.discounted_net_gbp/g.customers
        g["ltv_cac_ratio"] = g.scenario_ltv_gbp/g.scenario_cac_gbp
        g["net_contribution_after_cac_gbp"] = BASE_MARGIN*g.discounted_net_gbp-g.assumed_spend_gbp
        curves.append(g.reset_index())
    curves = pd.concat(curves,ignore_index=True)
    summary = curves[curves.horizon_days.eq(180)].copy()
    for i,row in summary.iterrows():
        c = curves[curves.cohort.eq(row.cohort)].sort_values("horizon_days")
        hits = c[c.net_contribution_after_cac_gbp.ge(0)]
        summary.loc[i,"first_observed_payback_checkpoint_days"] = hits.horizon_days.min() if len(hits) else np.nan
    summary["break_even_cac_gbp"] = summary.scenario_ltv_gbp
    # Retention is age-window purchase incidence, not contractual survival.
    months = []
    for m in range(6):
        active = z[z.age.between(m*30,(m+1)*30-1) & z.net.gt(0)].groupby("cohort").customer.nunique()
        counts = eligible.groupby("cohort").customer.nunique()
        months.append(pd.DataFrame({"cohort":counts.index,"age_month":m,"customers":counts.values,
                    "active_customers":active.reindex(counts.index,fill_value=0).values}))
    retention=pd.concat(months,ignore_index=True)
    retention["purchase_incidence"]=retention.active_customers/retention.customers
    return summary, curves, retention

def scenario_grid(summary: pd.DataFrame) -> pd.DataFrame:
    rows=[]
    for margin in (.10,.20,.35,.50):
        for spend_mult in (.75,1,1.5,3,6):
            n=int(summary.customers.sum())
            cost=summary.assumed_spend_gbp.sum()*spend_mult
            contribution=margin*summary.discounted_net_gbp.sum()
            rows.append({"margin":margin,"spend_multiplier":spend_mult,"customers":n,
                         "assumed_spend_gbp":cost,"scenario_cac_gbp":cost/n,
                         "discounted_contribution_gbp":contribution,
                         "scenario_ltv_gbp":contribution/n,"ltv_cac_ratio":contribution/cost,
                         "net_contribution_after_cac_gbp":contribution-cost})
    return pd.DataFrame(rows)

def feature_frame(x: pd.DataFrame) -> pd.DataFrame:
    """Landmark at day 30; forecast net transaction value over days 30–89."""
    base = horizon_values(x,90)[["customer","acquired","cohort"]]
    w=x[x.age.lt(30)&x.customer.isin(base.customer)]
    sales=w[w.net.gt(0)]
    g=w.groupby("customer").agg(gross_30d=("gross","sum"),refunds_30d=("refund","sum"),
                                net_30d=("net","sum"))
    s=sales.groupby("customer").agg(orders_30d=("invoice","nunique"), active_days_30d=("date","nunique"),
                                    units_30d=("quantity","sum"), last_sale_age=("age","max"))
    first_invoice=sales.sort_values(["date","invoice"],kind="stable").drop_duplicates("customer")
    first_gross=sales[sales.age.eq(0)].groupby("customer").gross.sum()
    first_invoice=first_invoice.set_index("customer")
    s["first_day_gross"]=first_gross.reindex(s.index)
    s["outside_uk"]=(first_invoice.country.reindex(s.index)!="United Kingdom").astype(int)
    s["days_since_last_sale"]=29-s.last_sale_age
    target=x[x.age.between(30,89)].groupby("customer").net.sum()
    out=base.join(g,on="customer").join(s.drop(columns="last_sale_age"),on="customer")
    out["target_net_60d"]=out.customer.map(target).fillna(0.)
    return out

def concentration(x: pd.DataFrame, summary: pd.DataFrame) -> pd.DataFrame:
    """Expose concentration and observed repeat value without releasing individual rows."""
    v=horizon_values(x,180)
    v=v[v.cohort.isin(summary.cohort)]
    rows=[]
    for label, g in [(c,g) for c,g in v.groupby("cohort")]+[("ALL",v)]:
        top=max(1,int(np.ceil(.01*len(g))))
        rows.append({"cohort":label, "customers":len(g),
                     "net_total_gbp":g.net.sum(), "net_median_gbp":g.net.median(),
                     "net_p90_gbp":g.net.quantile(.9), "net_p99_gbp":g.net.quantile(.99),
                     "top_1pct_net_share":g.net.nlargest(top).sum()/g.net.sum() if g.net.sum()>0 else np.nan,
                     "refund_to_gross":g.refund.sum()/g.gross.sum(),
                     "repeat_rate":g.orders.ge(2).mean()})
    return pd.DataFrame(rows)
