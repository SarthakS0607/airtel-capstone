from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'outputs'
DB = ROOT / 'data' / 'care.db'

def test_database_counts():
    con = sqlite3.connect(DB)
    expected = {'plans':8,'subscribers':2388,'agents':30,'tickets':3568,'monthly_usage':14328}
    actual = {t:con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in expected}
    con.close()
    assert actual == expected

def test_constraint_checks():
    d = pd.read_csv(OUT/'constraint_tests.csv')
    failed = d[d.test != 'defaults']
    assert len(failed) == 5 and failed.raised.astype(bool).all()
    assert d.loc[d.test=='defaults','message'].iloc[0] == 'country=India;support_calls_30d=0'

def test_query_outputs():
    expected = {'q01_filter':10,'q02_plan_summary':7,'q03_plan_leftjoin':8,
                'q04_idle_agents':1,'q05_set_operations':1,'q06_slow_billing_subscribers':5,
                'q07_top_per_city':24,'q08_usage_trend':2388,'q09_features':2388}
    for name, rows in expected.items():
        d = pd.read_csv(OUT/f'sql_{name}.csv')
        assert len(d) == rows

def test_feature_table():
    d = pd.read_csv(OUT/'subscriber_features.csv')
    expected = ['subscriber_id','line','contract','tenure_months','monthly_charges_inr',
                'support_calls_30d','autopay','tickets_90d','avg_resolution_hours',
                'high_priority_tickets','usage_change_pct','usage_3m_avg_gb',
                'cancellation_reason','retention_offer_declined','churned']
    assert list(d.columns) == expected
    assert len(d) == 2388
    assert d.subscriber_id.is_monotonic_increasing
    assert d.tickets_90d.sum() == 3568
    assert d.high_priority_tickets.sum() == 725
    assert d.churned.sum() == 331

def test_reconciliation_outputs():
    d = pd.read_csv(OUT/'sql_pandas_reconciliation.csv')
    assert len(d) == 6
    assert d.match.astype(bool).all()
    assert (OUT/'q01_unpaged_rows.txt').read_text().strip() == '31'
    assert len(pd.read_csv(OUT/'engine_comparison.csv')) == 6
