"""Runs the 12 SQL answers, cross-checks them in pandas, and builds unit economics tables."""
import re
import duckdb, numpy as np, pandas as pd
from data_cleaning import ROOT, RAW, OUT

def answers():
    con = duckdb.connect()
    for t in ['orders','store_nights']: con.execute(f"CREATE VIEW {t} AS SELECT * FROM '{OUT/t}.parquet'")
    con.execute(f"CREATE VIEW raw AS SELECT * FROM read_csv_auto('{RAW/'orders.csv'}', all_varchar=true)")
    con.execute(f"CREATE VIEW assignment AS SELECT * FROM read_csv_auto('{RAW/'experiment_assignment.csv'}')")
    out = {}
    for block in (ROOT/'sql/analysis_queries.sql').read_text().split('-- name: ')[1:]:
        head, sql = block.split('\n',1); k, title = head.split(' | ')
        out[k] = (title, sql.strip(), con.execute(sql).df())
    return out

def verify(a):
    """Independent pandas recomputation of the SQL answers."""
    d = pd.read_parquet(OUT/'orders.parquet'); s = d[d.since_launch]; g = s.groupby('is_night')
    sn = pd.read_parquet(OUT/'store_nights.parquet')
    same = lambda x,y: np.testing.assert_allclose(sorted(x), sorted(y), atol=.011)
    assert a['Q1'][2].iat[0,0] == len(d)
    same(a['Q2'][2].net_gmv, (s.gmv-s.refund).groupby(s.city).sum())
    same(a['Q3'][2].night_share_pct, [100*s.is_night.mean()])
    same(a['Q4'][2].aov, g.gmv.mean()); same(a['Q5'][2].on_time_pct, 100*g.on_time.mean())
    same(a['Q6'][2].cm_per_order, g.cm.mean())          # per-order allocation must equal grid-based total
    same(a['Q7'][2].cm_per_night_order, s[s.is_night].groupby('city').cm.mean())
    same(a['Q8'][2].night_repeat_pct, [100*s[s.is_night].customer_id.value_counts().ge(2).mean()])
    same(a['Q9'][2].refund_rate_pct, 100*g.refund.sum()/g.gmv.sum())
    assert abs(s.store_cost.sum() + sn.cost[sn.orders.eq(0)].sum() - sn.cost.sum()) < 1

def economics():
    d = pd.read_parquet(OUT/'orders.parquet'); s = d[d.since_launch]
    def t(key):
        x = s.groupby(key).agg(orders=('order_id','size'), gmv=('gmv','sum'), discount=('discount','sum'), net_revenue=('net_revenue','sum'),
              rider=('rider_cost','sum'), packaging=('packaging','sum'), store=('store_cost','sum'), cm=('cm','sum'), refunds=('refund','sum'))
        x['cm_per_order'] = x.cm/x.orders; x['cm_after_refunds'] = x.cm-x.refunds
        return x.round(2).reset_index()
    res = {'by_period':t(np.where(s.is_night,'night','day')), 'by_hour':t('hour'), 'by_band':t('hour_band'), 'by_city':t('city'),
           'by_city_night':t(['city','is_night']), 'by_store_night':t(['store_id','is_night'])}
    for k,v in res.items(): v.to_csv(ROOT/f'reports/economics_{k}.csv', index=False)
    return res

def scenario():
    """Night CM since launch if every user behaved like the control arm (no free delivery). Store cost unchanged."""
    d = pd.read_parquet(OUT/'orders.parquet'); c = pd.read_parquet(OUT/'customers.parquet'); sn = pd.read_parquet(OUT/'store_nights.parquet')
    n = d[d.since_launch&d.is_night]; scale = len(c)/c.experiment_group.eq('control').sum()
    var = (n.net_revenue-n.rider_cost-n.packaging)[n.experiment_group=='control'].groupby(n.city).sum()*scale
    x = pd.DataFrame({'actual_night_cm': n.groupby('city').cm.sum(), 'no_free_delivery_cm': var-sn.groupby('city').cost.sum()})
    x['no_free_delivery_after_refunds'] = x.no_free_delivery_cm - n[n.experiment_group=='control'].groupby('city').refund.sum()*scale
    x.loc['TOTAL'] = x.sum()
    x.round(0).to_csv(ROOT/'reports/scenario_no_free_delivery.csv'); return x
