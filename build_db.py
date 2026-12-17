"""Build the Part B SQLite database and verify its constraints."""
from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'care.db'
OUT = ROOT / 'outputs'

def connect():
    con = sqlite3.connect(DB)
    con.execute('PRAGMA foreign_keys = ON')
    return con

def main():
    OUT.mkdir(exist_ok=True)
    DB.parent.mkdir(exist_ok=True)
    if DB.exists(): DB.unlink()
    con = connect()
    con.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8'))

    plans = pd.read_csv(ROOT / 'data/plans.csv')
    agents = pd.read_csv(ROOT / 'data/agents.csv')
    subs = pd.read_csv(ROOT / 'data/clean/subscribers.csv')
    tickets = pd.read_csv(ROOT / 'data/clean/tickets.csv')
    usage = pd.read_csv(ROOT / 'data/clean/monthly_usage.csv')

    plans.to_sql('plans', con, if_exists='append', index=False)
    agents.to_sql('agents', con, if_exists='append', index=False)
    sub_cols = ['subscriber_id','name','phone','city','plan_id','contract','tenure_months',
                'monthly_charges_inr','support_calls_30d','autopay','signup_date',
                'cancellation_reason','retention_offer_declined','churned']
    s = subs[sub_cols].copy()
    s['autopay'] = s['autopay'].map({'Yes': 1, 'No': 0}).astype('int64')
    s.to_sql('subscribers', con, if_exists='append', index=False)
    tickets.to_sql('tickets', con, if_exists='append', index=False)
    usage.to_sql('monthly_usage', con, if_exists='append', index=False)

    counts = []
    for table in ['plans','subscribers','agents','tickets','monthly_usage']:
        counts.append({'table': table, 'rows': con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]})
    pd.DataFrame(counts).to_csv(OUT/'db_counts.csv', index=False)

    # Each invalid insert is isolated by a savepoint and rolled back.
    tests = []
    def check(name, sql, params):
        con.execute('SAVEPOINT constraint_check')
        raised, message = False, ''
        try:
            con.execute(sql, params)
        except sqlite3.IntegrityError as exc:
            raised, message = True, str(exc)
        finally:
            con.execute('ROLLBACK TO constraint_check')
            con.execute('RELEASE constraint_check')
        tests.append({'test': name, 'raised': raised, 'message': message})

    base = ('S_TEST','Test User','9000000000','Delhi','P01','month-to-month',12,299.0,0,0,None,None,0,0)
    check('fk_unknown_plan', 'INSERT INTO subscribers (subscriber_id,name,phone,city,plan_id,contract,tenure_months,monthly_charges_inr,support_calls_30d,autopay,signup_date,cancellation_reason,retention_offer_declined,churned) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('S_BADPLAN','Test User','9000000001','Delhi','P99','month-to-month',12,299,0,0,None,None,0,0))
    check('pk_duplicate', 'INSERT INTO subscribers (subscriber_id,name,phone,city,plan_id,contract,tenure_months,monthly_charges_inr,support_calls_30d,autopay,signup_date,cancellation_reason,retention_offer_declined,churned) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('S0001','Duplicate','9000000002','Delhi','P01','month-to-month',12,299,0,0,None,None,0,0))
    existing_phone = con.execute("SELECT phone FROM subscribers LIMIT 1").fetchone()[0]
    check('unique_phone', 'INSERT INTO subscribers (subscriber_id,name,phone,city,plan_id,contract,tenure_months,monthly_charges_inr,support_calls_30d,autopay,signup_date,cancellation_reason,retention_offer_declined,churned) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('S_BADPHONE','Phone Duplicate',existing_phone,'Delhi','P01','month-to-month',12,299,0,0,None,None,0,0))
    check('not_null_name', 'INSERT INTO subscribers (subscriber_id,name,phone,city,plan_id,contract,tenure_months,monthly_charges_inr,support_calls_30d,autopay,signup_date,cancellation_reason,retention_offer_declined,churned) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('S_BADNAME',None,'9000000003','Delhi','P01','month-to-month',12,299,0,0,None,None,0,0))
    check('fk_unknown_subscriber', 'INSERT INTO tickets (ticket_id,subscriber_id,created_at,category,channel,priority,city,agent_id,resolution_hours,text) VALUES (?,?,?,?,?,?,?,?,?,?)', ('T_BADSUB','S9999','2026-10-01T00:00:00','billing','call','Low','Delhi','A01',1.0,'test'))

    con.execute('SAVEPOINT defaults_check')
    con.execute("INSERT INTO subscribers (subscriber_id,name,phone,city,plan_id,contract,tenure_months,monthly_charges_inr,autopay,signup_date,cancellation_reason,retention_offer_declined,churned) VALUES ('S_DEFAULT','Default Test','9000000004','Delhi','P01','month-to-month',1,299,0,NULL,NULL,0,0)")
    country, support = con.execute("SELECT country,support_calls_30d FROM subscribers WHERE subscriber_id='S_DEFAULT'").fetchone()
    con.execute('ROLLBACK TO defaults_check'); con.execute('RELEASE defaults_check')
    tests.append({'test':'defaults','raised':False,'message':f'country={country};support_calls_30d={support}'})
    pd.DataFrame(tests).to_csv(OUT/'constraint_tests.csv', index=False)
    con.commit(); con.close()
    print('Database built:', DB)
    print(pd.DataFrame(counts).to_string(index=False))
    print(pd.DataFrame(tests).to_string(index=False))

if __name__ == '__main__': main()
