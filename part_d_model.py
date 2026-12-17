"""Part D: leakage-aware churn modelling and outreach economics."""
from pathlib import Path
import json, time
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from sklearn.metrics import confusion_matrix
from sklearn.base import clone
from imblearn.over_sampling import SMOTE

ROOT=Path(".")
OUT=ROOT/"outputs"
DATA=OUT/"subscriber_features.csv"
NUMERIC=["tenure_months","monthly_charges_inr","support_calls_30d","autopay","tickets_90d",
         "avg_resolution_hours","high_priority_tickets","usage_change_pct","usage_3m_avg_gb"]
CATEGORICAL=["line","contract"]
LEAKS=["retention_offer_declined","cancellation_reason"]
def save_json(path,obj):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(obj,indent=2,allow_nan=False),encoding="utf-8")
def pipeline(model):
    return Pipeline([("imputer",SimpleImputer(strategy="median")),("scaler",StandardScaler()),("model",model)])
def metric_row(y,prob,threshold=.5):
    pred=(np.asarray(prob)>=threshold).astype(int)
    return dict(accuracy=accuracy_score(y,pred),precision=precision_score(y,pred,zero_division=0),
                recall=recall_score(y,pred,zero_division=0),f1=f1_score(y,pred,zero_division=0),
                roc_auc=roc_auc_score(y,prob))
def main():
    OUT.mkdir(exist_ok=True)
    df=pd.read_csv(DATA)
    # Preserve source row order. Only the two empty count fields are filled with zero.
    Xraw=df[NUMERIC+CATEGORICAL].copy()
    Xraw["tickets_90d"]=Xraw["tickets_90d"].fillna(0)
    Xraw["high_priority_tickets"]=Xraw["high_priority_tickets"].fillna(0)
    X=pd.get_dummies(Xraw,columns=CATEGORICAL,drop_first=True).astype(float)
    y=df["churned"].astype(int)
    X_train,X_test,y_train,y_test,idx_train,idx_test=train_test_split(
        X,y,np.arange(len(y)),test_size=.2,random_state=42,stratify=y)
    lazy_pred=np.zeros(len(y_test),dtype=int)
    base={"train_rows":len(X_train),"test_rows":len(X_test),
          "train_churners":int(y_train.sum()),"test_churners":int(y_test.sum()),
          "lazy_accuracy":float(accuracy_score(y_test,lazy_pred)),
          "lazy_recall":float(recall_score(y_test,lazy_pred,zero_division=0))}
    # Leakage scan across all rows, direction-free AUC.
    leak_frame=df[NUMERIC].copy()
    leak_frame["tickets_90d"]=leak_frame["tickets_90d"].fillna(0)
    leak_frame["high_priority_tickets"]=leak_frame["high_priority_tickets"].fillna(0)
    leak_frame["avg_resolution_hours"]=leak_frame["avg_resolution_hours"].fillna(leak_frame["avg_resolution_hours"].median())
    leak_frame["retention_offer_declined"]=df["retention_offer_declined"].fillna(0).astype(float)
    leak_frame["cancellation_reason"]=df["cancellation_reason"].notna().astype(int)
    leak_rows=[]
    for col in NUMERIC+LEAKS:
        vals=leak_frame[col].astype(float)
        auc=roc_auc_score(y,vals)
        auc=max(auc,1-auc)
        leak_rows.append({"feature":col,"single_feature_auc":auc,"flagged":bool(auc>=.90)})
    pd.DataFrame(leak_rows).to_csv(OUT/"leakage_scan.csv",index=False)
    # Logistic leakage comparison: one-hot encode categorical fields; compare only this diagnostic.
    leakX=pd.get_dummies(pd.concat([Xraw[NUMERIC+CATEGORICAL],df[LEAKS[:1]],df[LEAKS[1]].notna().astype(int).rename(LEAKS[1])],axis=1),
                         columns=CATEGORICAL,drop_first=True).astype(float)
    leakX=leakX.drop(columns=["cancellation_reason"],errors="ignore")
    leakX["cancellation_reason"]=df["cancellation_reason"].notna().astype(int)
    lx_train,lx_test,ly_train,ly_test=train_test_split(leakX,y,test_size=.2,random_state=42,stratify=y)
    leak_comps=[]
    for name,cols in [("clean",list(X.columns)),("with_leaks",list(leakX.columns))]:
        xx=X if name=="clean" else leakX
        a,b,c,d=train_test_split(xx,y,test_size=.2,random_state=42,stratify=y)
        m=pipeline(LogisticRegression(max_iter=1000,random_state=42))
        m.fit(a,c); pr=m.predict_proba(b)[:,1]
        co=np.abs(m.named_steps["model"].coef_[0])
        leak_comps.append({"variant":name,"test_auc":roc_auc_score(d,pr),
                           "largest_abs_coefficient":float(co.max()),
                           "median_abs_other_coefficients":float(np.median(np.sort(co)[:-1]))})
    pd.DataFrame(leak_comps).to_csv(OUT/"leakage_model_comparison.csv",index=False)
    # Sixteen prescribed model configurations.
    models=[("lr",LogisticRegression(max_iter=1000,random_state=42))]
    for k in [3,5,7,9,11]: models.append((f"knn_k{k}",KNeighborsClassifier(n_neighbors=k)))
    models.append(("knn_k7_manhattan",KNeighborsClassifier(n_neighbors=7,p=1)))
    models += [("dt_entropy",DecisionTreeClassifier(criterion="entropy",random_state=42)),
               ("dt_gini",DecisionTreeClassifier(criterion="gini",random_state=42)),
               ("dt_entropy_d4",DecisionTreeClassifier(criterion="entropy",max_depth=4,random_state=42))]
    for n in [10,20,50,100]: models.append((f"rf_{n}",RandomForestClassifier(n_estimators=n,random_state=42,n_jobs=-1)))
    for lr in [.1,.5]: models.append((f"gb_lr{lr}",GradientBoostingClassifier(learning_rate=lr,max_depth=3,n_estimators=100,random_state=42)))
    cv=StratifiedKFold(n_splits=5,shuffle=True,random_state=42)
    model_rows=[]
    for name,est in models:
        p=pipeline(clone(est))
        t=time.perf_counter()
        scores=cross_validate(p,X_train,y_train,cv=cv,scoring={"f1":"f1","roc_auc":"roc_auc","accuracy":"accuracy"},
                              return_train_score=True,n_jobs=1)
        elapsed=(time.perf_counter()-t)/5
        aucm=float(scores["test_roc_auc"].mean()); aucs=float(scores["test_roc_auc"].std(ddof=1))
        model_rows.append({"model":name,"cv_f1_mean":scores["test_f1"].mean(),"cv_f1_std":scores["test_f1"].std(ddof=1),
          "cv_auc_mean":aucm,"cv_auc_std":aucs,"cv_auc_low":aucm-2*aucs,"cv_auc_high":aucm+2*aucs,
          "cv_accuracy_mean":scores["test_accuracy"].mean(),"train_accuracy_mean":scores["train_accuracy"].mean(),
          "fit_seconds_mean":elapsed})
    pd.DataFrame(model_rows).to_csv(OUT/"model_comparison.csv",index=False)
    # Imbalance approaches: imputer/scaler are fitted only on train.
    imp=SimpleImputer(strategy="median"); scl=StandardScaler()
    xt=imp.fit_transform(X_train); xv=imp.transform(X_test)
    xt=scl.fit_transform(xt); xv=scl.transform(xv)
    imbalance=[]
    for strategy in ["none","class_weight_balanced","smote"]:
        if strategy=="smote":
            xx,yy=SMOTE(random_state=42).fit_resample(xt,y_train)
            model=LogisticRegression(max_iter=1000,random_state=42)
        else:
            xx,yy=xt,y_train
            model=LogisticRegression(max_iter=1000,random_state=42,
                    class_weight="balanced" if strategy=="class_weight_balanced" else None)
        model.fit(xx,yy); probs=model.predict_proba(xv)[:,1]
        imbalance.append({"strategy":strategy,**metric_row(y_test,probs)})
        if strategy=="smote":
            base["smote_train_rows"]=len(yy); base["smote_train_churners"]=int(np.sum(yy))
    pd.DataFrame(imbalance).to_csv(OUT/"imbalance_comparison.csv",index=False)
    save_json(OUT/"split_and_baseline.json",base)
    # Plain logistic regression; economics on the fixed test split.
    lrpipe=pipeline(LogisticRegression(max_iter=1000,random_state=42))
    lrpipe.fit(X_train,y_train)
    prob=lrpipe.predict_proba(X_test)[:,1]
    thresholds=np.round(np.arange(.10,.701,.05),2)
    trs=[]
    for th in thresholds:
        pred=(prob>=th).astype(int)
        tn,fp,fn,tp=confusion_matrix(y_test,pred,labels=[0,1]).ravel()
        precision=precision_score(y_test,pred,zero_division=0)
        recall=recall_score(y_test,pred,zero_division=0)
        f1=f1_score(y_test,pred,zero_division=0)
        net=tp*.35*4800-(tp+fp)*500
        trs.append({"threshold":th,"tp":tp,"fp":fp,"fn":fn,"precision":precision,"recall":recall,"f1":f1,"net_value_inr":net})
    tdf=pd.DataFrame(trs); tdf.to_csv(OUT/"threshold_table.csv",index=False)
    best=tdf.loc[tdf.net_value_inr.idxmax()]
    bestf=tdf.loc[tdf.f1.idxmax()] # sorted grid means first/lower threshold on tie
    tdf["net_value_doubled_contact_cost_inr"]=tdf.tp*.35*4800-(tdf.tp+tdf.fp)*1000
    best_double=tdf.loc[tdf.net_value_doubled_contact_cost_inr.idxmax()]
    save_json(OUT/"chosen_threshold.json",{"threshold":float(best.threshold),"net_value_inr":float(best.net_value_inr),
        "f1_optimal_threshold":float(bestf.threshold),"net_value_at_f1_optimal_inr":float(bestf.net_value_inr),
        "doubled_contact_cost_threshold":float(best_double.threshold),
        "net_value_at_doubled_contact_cost_inr":float(best_double.net_value_doubled_contact_cost_inr)})
    # Coefficients on standardised feature columns from training fit.
    coef=lrpipe.named_steps["model"].coef_[0]
    pd.DataFrame({"feature":X.columns,"coefficient":coef}).to_csv(OUT/"lr_coefficients.csv",index=False)
    # Out-of-fold probability for every row; no row is scored by a model trained on itself.
    oof=cross_val_predict(pipeline(LogisticRegression(max_iter=1000,random_state=42)),X,y,
        cv=StratifiedKFold(5,shuffle=True,random_state=42),method="predict_proba",n_jobs=1)[:,1]
    T=float(best.threshold)
    bands=np.where(oof>=T,"High",np.where(oof>=T/2,"Medium","Low"))
    scores=pd.DataFrame({"subscriber_id":df.subscriber_id,"churn_probability":np.round(oof,4),"risk_band":bands})
    scores.to_csv(OUT/"churn_scores.csv",index=False)
    summary={"oof_roc_auc":float(roc_auc_score(y,oof)),"threshold":T,
             "rows_per_band":{},"churn_rate_per_band":{}}
    for band in ["High","Medium","Low"]:
        mask=bands==band
        summary["rows_per_band"][band]=int(mask.sum())
        summary["churn_rate_per_band"][band]=float(y[mask].mean()) if mask.any() else 0.0
    save_json(OUT/"churn_scores_summary.json",summary)
    print("Part D complete. Key outputs:")
    print(json.dumps({"split":base,"chosen_threshold":json.loads((OUT/"chosen_threshold.json").read_text()),
                      "oof_summary":summary},indent=2))
if __name__=="__main__":
    main()
