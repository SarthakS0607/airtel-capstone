"""Reconcile selected SQLite answers against pandas and DuckDB.

Rounding note: SQLite ROUND uses half-away-from-zero; pandas uses
half-to-even. Exact halfway values can therefore differ by INR 0.01.
The required comparison allows 0.01 + 1e-9 to absorb that known difference.
"""
from pathlib import Path
import sqlite3, time
import pandas as pd
import numpy as np
import duckdb

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'outputs'; DB=ROOT/'data/care.db'

def close(a,b):
    if pd.isna(a) and pd.isna(b): return True
    if pd.isna(a) or pd.isna(b): return False
    if isinstance(a,(int,float,np.number)) and isinstance(b,(int,float,np.number)):
        return abs(float(a)-float(b)) <= 0.01 + 1e-9
    return a == b

def compare_frames(sql_df, other_df, query, engine):
    sql_df=sql_df.reset_index(drop=True); other_df=other_df.reset_index(drop=True)
    ok=sql_df.shape==other_df.shape and list(sql_df.columns)==list(other_df.columns)
    if ok:
        for c in sql_df.columns:
            if not all(close(a,b) for a,b in zip(sql_df[c],other_df[c])):
                ok=False; break
    return {'query':query,'engine':engine,'rows_sql':len(sql_df),'rows_other':len(other_df),'match':ok}

def main():
    OUT.mkdir(exist_ok=True)
    con=sqlite3.connect(DB); con.execute('PRAGMA foreign_keys=ON')
    tables={t:pd.read_sql_query(f'SELECT * FROM {t}',con) for t in ['plans','subscribers','agents','tickets','monthly_usage']}
    subs=tables['subscribers']; plans=tables['plans']; tickets=tables['tickets']; usage=tables['monthly_usage']
    rec=[]; timings=[]
    def sql(name):
        t=time.perf_counter(); d=pd.read_sql_query(f'SELECT * FROM ({(ROOT/"queries.sql").read_text().split("-- name: "+name)[1].split("-- name: ")[0]})',con); timings.append(('SQLite',name,time.perf_counter()-t)); return d
    # Use run_queries output as the exact SQL result, ensuring named query parser conventions are respected.
    for name in ['q02_plan_summary','q03_plan_leftjoin','q05_set_operations','q07_top_per_city','q08_usage_trend']:
        sql_df=pd.read_csv(OUT/f'sql_{name}.csv')
        t0=time.perf_counter()
        if name=='q02_plan_summary':
            other=subs.groupby('plan_id').agg(subscribers=('subscriber_id','count'),avg_charges_inr=('monthly_charges_inr','mean'),churn_count=('churned','sum')).reset_index()
            other['churn_rate_pct']=100.0*other['churn_count']/other['subscribers']; other=other[['plan_id','subscribers','avg_charges_inr','churn_rate_pct']].sort_values('plan_id').reset_index(drop=True)
        elif name=='q03_plan_leftjoin':
            other=plans[['plan_id','plan_name']].merge(subs.groupby('plan_id').subscriber_id.count().rename('subscribers'),on='plan_id',how='left').fillna({'subscribers':0}).sort_values('plan_id').reset_index(drop=True)
            other['subscribers']=other['subscribers'].astype(int)
        elif name=='q05_set_operations':
            billing=set(tickets.loc[tickets.category=='billing','subscriber_id'].dropna().unique())
            router=set(tickets.loc[tickets.category=='router','subscriber_id'].dropna().unique())
            other=pd.DataFrame([{'n_union_all':len(billing)+len(router),'n_union':len(billing|router),'n_intersect':len(billing&router),'n_billing_only':len(billing-router)}])
        elif name=='q07_top_per_city':
            d=subs[['city','subscriber_id','monthly_charges_inr']].copy()
            d['row_num']=d.sort_values(['monthly_charges_inr','subscriber_id'],ascending=[False,True]).groupby('city').cumcount()+1
            d['rnk']=d.groupby('city').monthly_charges_inr.rank(method='min',ascending=False).astype(int)
            d['dense_rnk']=d.groupby('city').monthly_charges_inr.rank(method='dense',ascending=False).astype(int)
            d['city_avg_charges_inr']=d.groupby('city').monthly_charges_inr.transform('mean')
            other=d[d.row_num<=3][['city','subscriber_id','monthly_charges_inr','row_num','rnk','dense_rnk','city_avg_charges_inr']].sort_values(['city','row_num']).reset_index(drop=True)
        else:
            u=usage.copy(); u['month']=pd.to_datetime(u.month)
            u=u.sort_values(['subscriber_id','month'])
            u['usage_sep_gb']=u.groupby('subscriber_id').data_gb.shift(1)
            u['usage_3m_avg_gb']=u.groupby('subscriber_id').data_gb.transform(lambda x:x.rolling(3,min_periods=1).mean())
            other=u[u.month==pd.Timestamp('2026-10-01')].copy()
            other['usage_change_pct']=100*(other.data_gb-other.usage_sep_gb)/other.usage_sep_gb
            other=other.rename(columns={'data_gb':'usage_oct_gb'})[['subscriber_id','usage_oct_gb','usage_sep_gb','usage_change_pct','usage_3m_avg_gb']]
            other['usage_change_pct']=other.usage_change_pct.round(2); other['usage_3m_avg_gb']=other.usage_3m_avg_gb.round(2)
            other=other.sort_values('subscriber_id').reset_index(drop=True)
        
        rec.append(compare_frames(sql_df,other,name,'pandas'))

    # DuckDB independently computes q07 from the in-memory pandas DataFrame.
    t0=time.perf_counter()
    duck=duckdb.sql("""WITH ranked AS (SELECT city, subscriber_id, monthly_charges_inr,
      ROW_NUMBER() OVER(PARTITION BY city ORDER BY monthly_charges_inr DESC, subscriber_id) row_num,
      RANK() OVER(PARTITION BY city ORDER BY monthly_charges_inr DESC) rnk,
      DENSE_RANK() OVER(PARTITION BY city ORDER BY monthly_charges_inr DESC) dense_rnk,
      AVG(monthly_charges_inr) OVER(PARTITION BY city) city_avg_charges_inr FROM subs)
      SELECT city,subscriber_id,monthly_charges_inr,row_num,rnk,dense_rnk,city_avg_charges_inr FROM ranked WHERE row_num<=3 ORDER BY city,row_num""").df()
    
    rec.append(compare_frames(pd.read_csv(OUT/'sql_q07_top_per_city.csv'),duck,'q07_top_per_city','duckdb'))

    # q01 full filtered count before pagination.
    n=con.execute("SELECT COUNT(*) FROM subscribers WHERE city IN ('Delhi','Pune') AND monthly_charges_inr BETWEEN 600 AND 900 AND name LIKE 'A%'").fetchone()[0]
    (OUT/'q01_unpaged_rows.txt').write_text(str(n),encoding='utf-8')

    # Benchmark q07 and q08 in SQLite, pandas and DuckDB. Times are informational.
    for name in ['q07_top_per_city','q08_usage_trend']:
        qtext=(ROOT/'queries.sql').read_text()
        sqltext=qtext.split('-- name: '+name)[1].split('-- name: ')[0].strip()
        t0=time.perf_counter(); con.execute(sqltext).fetchall(); timings.append(('SQLite',name,time.perf_counter()-t0))
        t0=time.perf_counter()
        if name=='q07_top_per_city':
            _=subs.groupby('city').apply(lambda x:x.nlargest(3,'monthly_charges_inr'),include_groups=False)
        else:
            _=usage.sort_values(['subscriber_id','month']).groupby('subscriber_id').data_gb.rolling(3,min_periods=1).mean()
        timings.append(('pandas',name,time.perf_counter()-t0))
        t0=time.perf_counter()
        if name=='q07_top_per_city':
            duckdb.sql("SELECT city,subscriber_id,monthly_charges_inr,ROW_NUMBER() OVER(PARTITION BY city ORDER BY monthly_charges_inr DESC,subscriber_id) rn FROM subs QUALIFY rn<=3").df()
        else:
            duckdb.sql("SELECT subscriber_id, month, data_gb, LAG(data_gb) OVER(PARTITION BY subscriber_id ORDER BY month) AS previous_month_gb, AVG(data_gb) OVER(PARTITION BY subscriber_id ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS usage_3m_avg_gb FROM usage").df()
        timings.append(('duckdb',name,time.perf_counter()-t0))
    pd.DataFrame(rec).to_csv(OUT/'sql_pandas_reconciliation.csv',index=False)
    pd.DataFrame(timings,columns=['engine','query','seconds']).to_csv(OUT/'engine_comparison.csv',index=False)
    # q09 feature table is copied from the SQL query output.
    pd.read_csv(OUT/'sql_q09_features.csv').to_csv(OUT/'subscriber_features.csv',index=False)
    con.close()
    print(pd.DataFrame(rec).to_string(index=False))
    print('q01 unpaged rows:',n)
    print('Feature rows:',len(pd.read_csv(OUT/'subscriber_features.csv')))

if __name__=='__main__': main()
