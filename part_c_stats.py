"""Part C statistical analysis for the Airtel customer-care capstone."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'outputs'
OUT.mkdir(exist_ok=True)
SEED = 42
METRO = ['Bengaluru', 'Delhi', 'Hyderabad', 'Mumbai']

def load_inputs():
    tickets = pd.read_csv(ROOT / 'data/clean/tickets.csv')
    agents = pd.read_csv(ROOT / 'data/agents.csv')
    feat_path = OUT / 'subscriber_features.csv'
    if not feat_path.exists():
        feat_path = OUT / 'sql_q09_features.csv'
    features = pd.read_csv(feat_path)
    tickets['resolution_hours'] = pd.to_numeric(tickets['resolution_hours'], errors='coerce')
    closed = tickets.loc[tickets['resolution_hours'].notna()].copy()
    closed['created_at'] = pd.to_datetime(closed['created_at'], errors='coerce')
    return tickets, closed, agents, features

def tvd(sample, population):
    a = sample['city'].value_counts(normalize=True)
    b = population['city'].value_counts(normalize=True)
    return float((a.sub(b, fill_value=0).abs().sum()) / 2)

def main():
    tickets, df, agents, features = load_inputs()
    x = df['resolution_hours'].astype(float)
    desc = pd.DataFrame([{
        'n': len(x), 'mean': x.mean(), 'median': x.median(),
        'std_sample': x.std(ddof=1), 'std_population': x.std(ddof=0),
        'skew': x.skew(), 'q1': x.quantile(.25), 'q3': x.quantile(.75)
    }])
    desc.to_csv(OUT/'descriptives.csv', index=False)

    q1, q3 = x.quantile(.25), x.quantile(.75); iqr = q3-q1
    outliers = [{'method':'IQR','multiplier':m,'count':int((x > q3+m*iqr).sum())} for m in [1.0,1.5,3.0]]
    outliers.append({'method':'z_score','multiplier':3.0,'count':int((((x-x.mean())/x.std(ddof=0)).abs()>3).sum())})
    pd.DataFrame(outliers).to_csv(OUT/'outliers.csv',index=False)

    pop_mean = x.mean()
    srs = df.sample(n=400, random_state=7)
    strat = df.groupby('city',group_keys=False).sample(frac=400/len(df),random_state=7)
    convenience = df.sort_values(['city','ticket_id']).head(400)
    rows=[]
    for name,s in [('srs',srs),('stratified',strat),('convenience',convenience)]:
        rows.append({'method':name,'n':len(s),'mean_error':abs(s.resolution_hours.mean()-pop_mean),'city_tvd':tvd(s,df)})
    pd.DataFrame(rows).to_csv(OUT/'sampling.csv',index=False)

    rng=np.random.default_rng(42); vals=x.to_numpy(); means=np.array([rng.choice(vals,size=50,replace=True).mean() for _ in range(500)])
    theoretical=float(x.std(ddof=0)/np.sqrt(50)); empirical=float(means.std(ddof=1))
    clt={'empirical_sd_of_means':empirical,'theoretical_se':theoretical,'ratio':empirical/theoretical,'skew_of_means':float(stats.skew(means)),'skew_of_population':float(stats.skew(vals))}
    (OUT/'clt.json').write_text(json.dumps(clt,indent=2),encoding='utf-8')

    # T1: one-sample t test against 24 hours.
    t1=stats.ttest_1samp(x,24)
    # T2: weekday (Mon-Fri) versus weekend. Use assignment's pooled df but Welch-style SE.
    weekday=df.loc[df.created_at.dt.dayofweek < 5,'resolution_hours'].dropna().astype(float)
    weekend=df.loc[df.created_at.dt.dayofweek >= 5,'resolution_hours'].dropna().astype(float)
    t2stat=(weekday.mean()-weekend.mean())/np.sqrt(weekday.var(ddof=1)/len(weekday)+weekend.var(ddof=1)/len(weekend))
    df2=len(weekday)+len(weekend)-2; p2=2*stats.t.sf(abs(t2stat),df2)
    # T3 paired before/after agent resolution hours.
    diff=agents.hours_before.astype(float)-agents.hours_after.astype(float); t3=stats.ttest_1samp(diff,0)
    # T4 one-way ANOVA for the four metro cities.
    groups=[df.loc[df.city.eq(c),'resolution_hours'].dropna().astype(float) for c in METRO]
    f4,p4=stats.f_oneway(*groups)
    # T5 city x channel chi-square for the same four cities.
    ct=pd.crosstab(df.loc[df.city.isin(METRO),'city'],df.loc[df.city.isin(METRO),'channel'])
    chi5,p5,df5,_=stats.chi2_contingency(ct)
    tests=[
      ('T1','One-sample mean against 24 hours',float(t1.statistic),len(x)-1,float(t1.pvalue)),
      ('T2','Weekday versus weekend mean resolution hours',float(t2stat),df2,float(p2)),
      ('T3','Paired agent hours before versus after',float(t3.statistic),len(diff)-1,float(t3.pvalue)),
      ('T4','ANOVA across four metro cities',float(f4),len(METRO)-1,float(p4)),
      ('T5','Chi-square: metro city versus channel',float(chi5),int(df5),float(p5)),
    ]
    pd.DataFrame([{'test_id':a,'description':b,'statistic':c,'df':d,'p_value':e,'decision':'reject_H0' if e<.05 else 'fail_to_reject_H0'} for a,b,c,d,e in tests]).to_csv(OUT/'hypothesis_tests.csv',index=False)

    cis=[]
    for city in METRO:
        a=df.loc[df.city.eq(city),'resolution_hours'].dropna().astype(float); n=len(a); mean=a.mean(); half=stats.t.ppf(.975,n-1)*stats.sem(a)
        cis.append({'city':city,'n':n,'mean':mean,'ci_low':mean-half,'ci_high':mean+half})
    pd.DataFrame(cis).to_csv(OUT/'confidence_intervals.csv',index=False)

    # 2,000 studies per scenario; create a fresh seed-11 generator for each scenario.
    err=[]; population=vals
    for true_mean,n in [(24,40),(28,40),(24,160),(28,160)]:
        shifted=population+(true_mean-population.mean()); rng=np.random.default_rng(11); reject=0
        crit=stats.t.ppf(.975,n-1)
        for _ in range(2000):
            sample=rng.choice(shifted,size=n,replace=True)
            stat=(sample.mean()-24)/(sample.std(ddof=1)/np.sqrt(n))
            reject += abs(stat)>crit
        err.append({'true_mean':true_mean,'sample_size':n,'rejection_rate':reject/2000})
    pd.DataFrame(err).to_csv(OUT/'error_rates.csv',index=False)

    print('Part C statistics complete')
    print(desc.to_string(index=False))
    print(pd.DataFrame(outliers).to_string(index=False))
    print(pd.DataFrame(rows).to_string(index=False))
    print(pd.DataFrame(tests,columns=['test_id','description','statistic','df','p_value']).to_string(index=False))
    print(pd.DataFrame(cis).to_string(index=False))
    print(pd.DataFrame(err).to_string(index=False))

if __name__=='__main__': main()
