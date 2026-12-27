"""Raw CSVs -> clean parquet + data quality report. Raw files are never modified."""
import json
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT/'data/raw', ROOT/'data/processed'
LAUNCH = pd.Timestamp('2026-09-28')
CITY = {'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai',
        'gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}

def clean():
    o = pd.read_csv(RAW/'orders.csv'); raw = o.copy(); n = len(o)
    utc = o.source_system.eq('legacy_pos')              # legacy_pos stamps end in Z (UTC); app stamps are IST
    assert (utc == o.created_at.str.endswith('Z')).all()
    o['ts'] = pd.to_datetime(o.created_at.str.rstrip('Z'), format='mixed') + pd.to_timedelta(np.where(utc,330,0), unit='min')
    bad_city = ~o.city.isin(CITY.values())
    o['city'] = o.city.str.strip().str.lower().map(CITY); assert o.city.notna().all()

    # 1) duplicates: one row per order_id (refund ids carry an -R suffix, so they never collide with orders)
    cols = ['customer_id','store_id','ts','status','gmv','discount','delivery_fee','delivered_minutes']
    assert not o.drop_duplicates(['order_id',*cols]).order_id.duplicated().any(), 'conflicting duplicates'
    dup = o.order_id.duplicated(); removed = o[dup].assign(reason='duplicate'); o = o[~dup]
    # 2) test orders
    test = o.is_test | o.customer_id.eq('C_TEST_QA')
    removed = pd.concat([removed, o[test].assign(reason='test_order')]); o = o[~test]
    # 3) refunds: keep separately and attach to the ORIGINAL order (so night/day follows the order, not the refund time)
    ref = o[o.status.eq('REFUNDED')].copy(); ref['base_id'] = ref.order_id.str.removesuffix('-R')
    ref['refund_amount'] = -ref.gmv
    o = o[~o.status.eq('REFUNDED')].copy()
    amt = ref.groupby('base_id').refund_amount.sum()
    o['refund'] = o.order_id.map(amt).fillna(0)
    orphan = int((~ref.base_id.isin(o.order_id[o.status.eq('DELIVERED')])).sum())
    invalid = int(((o.gmv<=0)|(o.discount<0)|(o.discount>o.gmv)).sum() + (ref.refund_amount<=0).sum() + (o.refund>o.gmv+.01).sum())
    missing_del = int((o.status.eq('DELIVERED') & o.delivered_minutes.isna()).sum())
    assert orphan == 0 and invalid == 0

    # derived fields
    cost = json.loads((RAW/'cost_sheet.json').read_text())
    rider = pd.read_csv(RAW/'cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
    d = o[o.status.eq('DELIVERED')].copy()
    d['hour'] = d.ts.dt.hour; d['date'] = d.ts.dt.normalize()
    d['is_night'] = d.hour < 4; d['since_launch'] = d.ts >= LAUNCH
    d['week'] = (d.date - d.date.min()).dt.days//7 + 1
    d['hour_band'] = pd.cut(d.hour,[-1,3,11,16,23],labels=['Night 00-04','Morning 04-12','Afternoon 12-17','Evening 17-24']).astype(str)
    d['on_time'] = d.delivered_minutes <= d.promised_minutes
    d['net_revenue'] = cost['gross_margin_on_goods']*(d.gmv-d.discount) + d.delivery_fee
    d['rider_cost'] = d.hour.map(rider); d['packaging'] = cost['packaging_cost_per_order']

    # night store cost on the FULL store x night grid since launch, including zero-order nights
    stores = pd.read_csv(RAW/'stores.csv')
    grid = pd.MultiIndex.from_product([stores[stores.night_enabled].store_id, pd.date_range(LAUNCH, d.date.max())], names=['store_id','date']).to_frame(index=False)
    night = d[d.is_night & d.since_launch]
    assert night.store_id.isin(grid.store_id).all()
    grid = grid.merge(night.groupby(['store_id','date']).size().rename('orders').reset_index(), how='left').fillna({'orders':0})
    grid['cost'] = cost['night_store_cost_per_store_per_night_inr']
    grid = grid.merge(stores[['store_id','city']])
    d = d.merge(grid[['store_id','date','orders']], how='left', on=['store_id','date'])
    d['store_cost'] = np.where(d.is_night & d.since_launch, cost['night_store_cost_per_store_per_night_inr']/d.orders, 0)
    d['cm'] = d.net_revenue - d.rider_cost - d.packaging - d.store_cost

    cust = pd.read_csv(RAW/'customers.csv', parse_dates=['signup_date']).merge(pd.read_csv(RAW/'experiment_assignment.csv')[['customer_id','experiment_group']], validate='1:1')
    d = d.merge(cust[['customer_id','experiment_group']], how='left', validate='m:1')
    d.drop(columns=['created_at','orders','is_test','status']).to_parquet(OUT/'orders.parquet', index=False)
    grid.to_parquet(OUT/'store_nights.parquet', index=False); cust.to_parquet(OUT/'customers.parquet', index=False)
    removed.drop(columns='ts').to_csv(OUT/'removed_rows.csv', index=False)
    ref.drop(columns='ts').to_csv(OUT/'refunds.csv', index=False)

    q = dict(raw_rows=n, duplicate_rows_removed=int(dup.sum()), exact_duplicate_rows=int(raw.duplicated().sum()),
             utc_raw_rows=int(utc.sum()), bad_city_rows=int(bad_city.sum()), test_rows_raw=int((raw.is_test|raw.customer_id.eq('C_TEST_QA')).sum()),
             test_rows_removed=int(test.sum()), refund_rows_raw=int(raw.status.eq('REFUNDED').sum()), refunds_linked=len(ref),
             orphan_refunds=orphan, invalid_records=invalid, cancelled_excluded=int(o.status.eq('CANCELLED').sum()),
             missing_promo_code=int(raw.promo_code.isna().sum()), missing_delivered_minutes=int(raw.delivered_minutes.isna().sum()),
             missing_delivered_minutes_on_delivered=missing_del, delivered_final=len(d),
             store_nights=len(grid), zero_order_store_nights=int(grid.orders.eq(0).sum()))
    assert n == q['duplicate_rows_removed']+q['test_rows_removed']+q['refunds_linked']+q['cancelled_excluded']+len(d)
    (OUT/'quality.json').write_text(json.dumps(q, indent=1))
    rows = [('Duplicate rows (same order_id)','duplicate_rows_removed','Removed; copies identical after IST conversion; logged in removed_rows.csv'),
      ('City spelling variants','bad_city_rows','Mapped to 4 canonical names'),('UTC timestamps (legacy_pos)','utc_raw_rows','Added 5h30m'),
      ('Test orders (raw rows)','test_rows_raw','Removed (is_test / C_TEST_QA, GMV Rs 1)'),('Refund negative rows (raw)','refund_rows_raw','Moved to refunds.csv; linked by order_id'),
      ('Cancelled orders','cancelled_excluded','Excluded (not delivered)'),('Missing promo_code','missing_promo_code','Valid: no promo used'),
      ('Missing delivered_minutes','missing_delivered_minutes','Cancelled/refund rows only; no imputation'),('Invalid amounts','invalid_records','Checked; none'),('Orphan refunds','orphan_refunds','Checked; none')]
    md = '# Data quality report\n\n| Issue | Rows affected | Method |\n|---|---:|---|\n' + ''.join(f'| {a} | {q[b]:,} | {c} |\n' for a,b,c in rows)
    md += f"\n## Reconciliation (before vs after)\n\n| Step | Rows |\n|---|---:|\n| Raw orders.csv | {n:,} |\n| less duplicates | -{q['duplicate_rows_removed']:,} |\n| less test orders | -{q['test_rows_removed']:,} |\n| less refunds (kept separately) | -{q['refunds_linked']:,} |\n| less cancelled | -{q['cancelled_excluded']:,} |\n| **Final delivered orders** | **{len(d):,}** |\n\n"
    md += f"Raw city spellings: {raw.city.nunique()} → 4. Raw delivered rows: {raw.status.eq('DELIVERED').sum():,} → {len(d):,}. Store-nights: {len(grid)}, of which zero-order: {q['zero_order_store_nights']}.\n"
    (ROOT/'reports/data_quality_report.md').write_text(md)
    return q

if __name__ == '__main__': print(clean())
