from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from cacima.economics import (load_transactions,acquisition_frame,horizon_values,build_cohorts,
                              scenario_grid,feature_frame,BASE_MARGIN,MONTHLY_BUDGET)
from cacima.pipeline import reconcile
from cacima.model import metrics, splits, bootstrap_test, rfm_segments

def rows(tmp_path, records):
    path=tmp_path/"source.csv"
    pd.DataFrame(records,columns=["Invoice","Customer ID","InvoiceDate","Quantity","Price","Country"]).to_csv(path,index=False)
    return load_transactions(path)

@pytest.fixture
def example(tmp_path):
    return rows(tmp_path,[
        ("100",1,"2010-03-01",2,50,"United Kingdom"),
        ("101",1,"2010-03-20",1,30,"United Kingdom"),
        ("C102",1,"2010-04-01",-1,20,"United Kingdom"),
        ("103",1,"2010-04-15",1,100,"United Kingdom"),
        ("104",2,"2010-03-10",1,40,"France"),
        ("105",3,"2010-02-01",1,10,"United Kingdom"),
        ("106",3,"2010-03-20",1,10,"United Kingdom"),
        ("107",4,"2011-07-01",1,40,"United Kingdom"),
        ("108",5,"2011-11-01",1,40,"United Kingdom"),
        ("109",None,"2010-03-01",1,50,"United Kingdom"),
        ("C110",6,"2010-03-01",1,10,"United Kingdom"),
        ("111",7,"2010-03-01",1,0,"United Kingdom"),
    ])

def test_financial_sign_and_exclusion(example):
    lines,qa=example
    assert qa["raw_lines"]==12
    assert qa["retained_lines"]==9
    assert qa["missing_customer_lines"]==1
    assert qa["refund_gbp"]==20
    assert np.isclose(qa["gross_gbp"]-qa["refund_gbp"],qa["net_gbp"])
    assert "C102" in set(lines.invoice)
    assert "C110" not in set(lines.invoice)

def test_washout_first_observed(example):
    x=acquisition_frame(example[0])
    assert "3" not in set(x.customer)
    assert set(x.customer)=={"1","2","4","5"}

def test_horizon_boundaries(example):
    x=acquisition_frame(example[0])
    v=horizon_values(x,180).set_index("customer")
    assert set(v.index)=={"1","2"}
    assert v.loc["1","net"]==210  # 100 + 30 - 20 + 100
    assert v.loc["1","orders"]==3
    assert v.loc["2","orders"]==1

def test_full_cohort_denominator_and_cac(example):
    x=acquisition_frame(example[0]); s,c,r=build_cohorts(x)
    assert len(s)==1 and s.iloc[0].customers==2
    assert s.iloc[0].scenario_cac_gbp==MONTHLY_BUDGET/2
    assert s.iloc[0].repeat_rate==.5
    assert c.customers.nunique()==1
    assert r.customers.nunique()==1
    assert r.iloc[0].purchase_incidence==1

def test_scenario_monotonicity(example):
    s,_,_=build_cohorts(acquisition_frame(example[0]))
    g=scenario_grid(s)
    a=g[g.margin.eq(.35)].sort_values("spend_multiplier")
    assert a.ltv_cac_ratio.is_monotonic_decreasing
    b=g[g.spend_multiplier.eq(1)].sort_values("margin")
    assert b.ltv_cac_ratio.is_monotonic_increasing

def test_landmark_inclusion_exclusion(example):
    f=feature_frame(acquisition_frame(example[0])).set_index("customer")
    assert f.loc["1","net_30d"]==130
    assert f.loc["1","target_net_60d"]==80
    assert f.loc["2","target_net_60d"]==0
    assert f.loc["1","first_day_gross"]==100
    assert f.loc["2","outside_uk"]==1
    assert "5" not in set(f.index)

def test_sql_independent_reconciliation(example):
    lines=example[0]
    s,_,_=build_cohorts(acquisition_frame(lines))
    assert len(reconcile(lines,s,Path("sql/reconcile.sql")))==1
    s.loc[s.index[0],"net_gbp"]+=1
    with pytest.raises(AssertionError):
        reconcile(lines,s,Path("sql/reconcile.sql"))

def test_metrics_zero_and_signed_targets():
    m=metrics([-10,0,20],[-5,3,10])
    assert m["mae_gbp"]==6
    assert m["bias_gbp"]==pytest.approx(-2/3)
    assert m["wape"]==.6
    assert np.isnan(metrics([0],[1])["wape"])

def test_labels_mature_before_next_split():
    f=pd.DataFrame({"customer":["a","b","c"],"acquired":pd.to_datetime(["2010-08-31","2011-02-28","2011-08-31"])})
    s=splits(f)
    for name in s:
        assert len(s[name])==1

def test_bootstrap_determinism():
    a=bootstrap_test([1,2,3],[2,2,3],replicates=25)
    b=bootstrap_test([1,2,3],[2,2,3],replicates=25)
    pd.testing.assert_frame_equal(a,b)
    assert (a.lower_95<=a.upper_95).all()

def test_duplicate_ambiguity_preserve(tmp_path):
    row=("100",1,"2010-03-01",1,10,"France")
    lines,qa=rows(tmp_path,[row,row])
    assert qa["exact_repeat_lines_beyond_first"]==1
    assert lines.net.sum()==20

def test_rfm_as_of_does_not_use_future(example):
    lines=example[0]
    cutoff=pd.Timestamp("2010-04-01")
    a=rfm_segments(lines,cutoff)
    b=rfm_segments(lines[lines.date.lt(cutoff)],cutoff)
    pd.testing.assert_frame_equal(a[["segment","customers","median_recency_days","past_net_gbp"]],
                                  b[["segment","customers","median_recency_days","past_net_gbp"]])

def test_boundary_exact_days(tmp_path):
    lines,_=rows(tmp_path,[("1",1,"2010-03-01",1,10,"France"),
                          ("2",1,"2010-03-31",1,20,"France"),
                          ("3",1,"2010-05-30",1,100,"France")])
    v=feature_frame(acquisition_frame(lines)).iloc[0]
    assert v.net_30d==10
    assert v.target_net_60d==20  # day 90 excluded

def test_refund_before_first_sale_not_attributed(tmp_path):
    lines,_=rows(tmp_path,[("C1",1,"2010-03-01",-1,10,"France"),
                          ("2",1,"2010-03-02",1,20,"France")])
    x=acquisition_frame(lines)
    assert x.net.sum()==20
    assert x.age.min()==0

def test_verified_cross_sheet_overlap(tmp_path):
    p=tmp_path/"source.csv"
    pd.DataFrame([
        ("1",1,"2010-11-30",1,5,"France","A"),
        ("2",1,"2010-12-01",1,10,"France","A"),
        ("2",1,"2010-12-01",1,10,"France","A"),
        ("2",1,"2010-12-01",1,10,"France","B"),
        ("2",1,"2010-12-01",1,10,"France","B"),
        ("3",1,"2010-12-02",1,15,"France","B"),
    ],columns=["Invoice","Customer ID","InvoiceDate","Quantity","Price","Country","Source Sheet"]).to_csv(p,index=False)
    lines,qa=load_transactions(p)
    assert qa["raw_lines"]==6
    assert qa["confirmed_cross_sheet_copies_removed"]==2
    assert qa["exact_repeat_lines_beyond_first"]==1
    assert lines.net.sum()==40
    df=pd.read_csv(p).iloc[:-2].copy()
    df.to_csv(p,index=False)
    with pytest.raises(ValueError,match="not an identical"):
        load_transactions(p)
