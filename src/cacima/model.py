"""Time-ordered, label-mature 30-to-90-day net-revenue forecasting."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, FunctionTransformer
from .economics import FEATURES

WINDOWS = {
    "train": ("2010-03-01", "2010-09-01"),
    "selection": ("2010-12-01", "2011-03-01"),
    "test": ("2011-06-01", "2011-09-01"),
}
TARGET = "target_net_60d"

def splits(frame):
    result={name:frame[frame.acquired.ge(start)&frame.acquired.lt(end)].copy()
            for name,(start,end) in WINDOWS.items()}
    for previous,next_ in [("train","selection"),("selection","test")]:
        assert result[previous].acquired.max()+pd.Timedelta(days=90)<=result[next_].acquired.min()
    assert sum(len(v) for v in result.values())==len(set().union(*(set(v.customer) for v in result.values())))
    if any(v.empty for v in result.values()):
        raise ValueError("Empty split: require full public study data.")
    return result

def signed_log(x):
    return np.sign(x)*np.log1p(np.abs(x))

def metrics(y,p):
    y,p=np.asarray(y),np.asarray(p)
    e=p-y
    return {"n":int(len(y)),"mae_gbp":float(np.abs(e).mean()),
            "rmse_gbp":float(np.sqrt(np.mean(e**2))),
            "mean_actual_gbp":float(y.mean()),"mean_predicted_gbp":float(p.mean()),
            "bias_gbp":float(e.mean()),"wape":float(np.abs(e).sum()/np.abs(y).sum()) if np.abs(y).sum() else np.nan}

def bootstrap_test(y,p,seed=42,replicates=500):
    """Customer bootstrap, conditional on test window and fitted model; not time-shift uncertainty."""
    rng=np.random.default_rng(seed)
    y,p=np.asarray(y),np.asarray(p)
    vals=[]
    for _ in range(replicates):
        i=rng.integers(0,len(y),len(y))
        m=metrics(y[i],p[i])
        vals.append([m["mae_gbp"],m["rmse_gbp"],m["bias_gbp"]])
    lo,hi=np.percentile(vals,[2.5,97.5],axis=0)
    return pd.DataFrame({"metric":["mae_gbp","rmse_gbp","bias_gbp"],"lower_95":lo,"upper_95":hi,
                         "replicates":replicates})

def fit_validate(frame):
    s=splits(frame)
    train,val,test=(s[k] for k in ("train","selection","test"))
    models={
        "training_mean":DummyRegressor(strategy="mean"),
        "ridge_signed_log_features":make_pipeline(FunctionTransformer(signed_log),StandardScaler(),Ridge(alpha=10.0)),
        "hist_gradient_boosting":HistGradientBoostingRegressor(max_iter=150,max_leaf_nodes=15,min_samples_leaf=30,
                                                              l2_regularization=10,random_state=42,early_stopping=False),
    }
    comparisons=[]
    for name,m in models.items():
        m.fit(train[FEATURES],train[TARGET])
        comparisons.append({"model":name,"split":"selection",**metrics(val[TARGET],m.predict(val[FEATURES]))})
    selected=min(comparisons,key=lambda r:r["rmse_gbp"])["model"]
    # Holdout is evaluated only after selection; no refit/retuning using test.
    prediction=models[selected].predict(test[FEATURES])
    baseline=models["training_mean"].predict(test[FEATURES])
    comparisons.extend([{"model":selected,"split":"test_selected",**metrics(test[TARGET],prediction)},
                        {"model":"training_mean","split":"test_baseline",**metrics(test[TARGET],baseline)}])
    detail=test[["cohort",TARGET]].copy()
    detail["prediction"]=prediction
    ranked=detail.sort_values("prediction",kind="stable").copy()
    ranked["score_band"]=pd.qcut(ranked.prediction,5,duplicates="drop").astype(str) if ranked.prediction.nunique()>1 else "single"
    bands=ranked.groupby("score_band",observed=True).agg(customers=(TARGET,"size"),actual_mean_gbp=(TARGET,"mean"),
                                                      predicted_mean_gbp=("prediction","mean")).reset_index()
    by_cohort=detail.groupby("cohort").agg(customers=(TARGET,"size"),actual_mean_gbp=(TARGET,"mean"),
                                         predicted_mean_gbp=("prediction","mean")).reset_index()
    imp=permutation_importance(models[selected],test[FEATURES],test[TARGET],scoring="neg_root_mean_squared_error",
                               n_repeats=12,random_state=42,n_jobs=1)
    importance=pd.DataFrame({"feature":FEATURES,"rmse_increase_mean_gbp":imp.importances_mean,
                             "rmse_increase_sd_gbp":imp.importances_std}).sort_values("rmse_increase_mean_gbp",ascending=False)
    split_summary=pd.DataFrame([{"split":k,"customers":len(v),"first_acquired":str(v.acquired.min().date()),
                                "last_acquired":str(v.acquired.max().date()),
                                "last_label_matures":str((v.acquired.max()+pd.Timedelta(days=90)).date()),
                                "target_mean_gbp":v[TARGET].mean()} for k,v in s.items()])
    return selected,pd.DataFrame(comparisons),bands,by_cohort,importance,bootstrap_test(test[TARGET],prediction),split_summary

def rfm_segments(lines,cutoff=pd.Timestamp("2011-06-01")):
    """As-of segmentation; uses only prior 180 days and fixed operational rules.
    
    Thresholds are descriptive pre-cutoff quantiles, not supervised predictions.
    """
    w=lines[lines.date.ge(cutoff-pd.Timedelta(days=180))&lines.date.lt(cutoff)]
    sales=w[w.net.gt(0)]
    g=sales.groupby("customer").agg(last_sale=("date","max"),frequency=("invoice","nunique"))
    g["recency_days"]=(cutoff-g.last_sale).dt.days
    g["net_gbp"]=w.groupby("customer").net.sum().reindex(g.index)
    q=g.net_gbp.quantile(.75)
    g["segment"]=np.select([(g.recency_days<=45)&(g.frequency>=3)&(g.net_gbp>=q),
                           (g.recency_days>90)&(g.frequency>=2),
                           g.frequency.eq(1)&g.recency_days.le(45),
                           g.frequency.eq(1)],
                           ["high_value_active","at_risk_repeat","recent_one_time","older_one_time"],default="other_active_repeat")
    future=lines[lines.date.ge(cutoff)&lines.date.lt(cutoff+pd.Timedelta(days=90))]
    g["future_net_gbp"]=future.groupby("customer").net.sum().reindex(g.index,fill_value=0)
    g["future_purchase"]=g.index.isin(future.loc[future.net.gt(0),"customer"])
    return g.groupby("segment").agg(customers=("net_gbp","size"),median_recency_days=("recency_days","median"),
                past_net_gbp=("net_gbp","sum"),future_90d_net_gbp=("future_net_gbp","sum"),
                future_90d_purchase_rate=("future_purchase","mean")).reset_index()
