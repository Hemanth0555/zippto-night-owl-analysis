import sys; sys.path.insert(0,'src')
import pandas as pd, plotly.express as px, streamlit as st
from data_cleaning import ROOT, OUT
from experiment import compare

st.set_page_config('Zippto Night Owl','🦉',layout='wide')
st.markdown("<style>[data-testid=stMetric]{background:#14213d;border:1px solid #263a63;border-radius:12px;padding:14px}</style>", unsafe_allow_html=True)

@st.cache_data
def load():
    return pd.read_parquet(OUT/'orders.parquet'), pd.read_parquet(OUT/'customers.parquet')
d, cust = load()

sb = st.sidebar; sb.title('Filters')
cities = sb.multiselect('City', sorted(d.city.unique()))
dates = sb.date_input('Date range', (d.date.min(), d.date.max()), d.date.min(), d.date.max())
weeks = sb.multiselect('Week', sorted(d.week.unique()))
bands = sb.multiselect('Hour band', sorted(d.hour_band.unique()))
groups = sb.multiselect('Experiment group', ['control','free_delivery'])
since = sb.toggle('Since launch only (28 Sep)', True)

f = d[d.since_launch] if since else d
if len(dates)==2: f = f[f.date.between(pd.Timestamp(dates[0]), pd.Timestamp(dates[1]))]
for col,val in [('city',cities),('week',weeks),('hour_band',bands),('experiment_group',groups)]:
    if val: f = f[f[col].isin(val)]
st.title('🦉 Zippto Night Owl'); st.caption('Are late-night (00:00–04:00 IST) grocery orders making or losing money? Delivered orders, cleaned data.')
if f.empty: st.warning('No orders match these filters.'); st.stop()
f = f.assign(period=f.is_night.map({True:'Night',False:'Day'}))

def show(fig): st.plotly_chart(fig.update_layout(template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)'), width='stretch')
def table(x,name):
    st.dataframe(x, hide_index=True, width='stretch'); st.download_button(f'Download {name}.csv', x.to_csv(index=False), f'{name}.csv', key=name)
def summary(key):
    x = f.groupby(key).agg(orders=('order_id','size'), gmv=('gmv','sum'), refunds=('refund','sum'), cm=('cm','sum'), aov=('gmv','mean'), on_time_pct=('on_time','mean')).reset_index()
    x['cm_per_order']=x.cm/x.orders; x['on_time_pct']*=100; x['refund_rate_pct']=100*x.refunds/x.gmv
    return x.round(2)

tabs = st.tabs(['Executive','Night vs Day','Cities','Customers','Experiment','Data Quality'])
with tabs[0]:
    per_cust = f.customer_id.value_counts()
    k = [('Delivered orders',f'{len(f):,}'),('GMV',f'₹{f.gmv.sum():,.0f}'),('Net GMV',f'₹{(f.gmv-f.refund).sum():,.0f}'),('AOV',f'₹{f.gmv.mean():,.2f}'),
         ('Contribution margin',f'₹{f.cm.sum():,.0f}'),('CM per order',f'₹{f.cm.mean():,.2f}'),('Night order share',f'{100*f.is_night.mean():.2f}%'),('Repeat rate',f'{100*per_cust.ge(2).mean():.2f}%')]
    for row in (k[:4],k[4:]):
        for c,(a,b) in zip(st.columns(4),row): c.metric(a,b)
    st.caption('CM = 22% × (GMV − discount) + delivery fee − rider − packaging − allocated night store cost. Refunds are not deducted from CM.')
    show(px.bar(f.groupby(['week','period']).cm.sum().reset_index(), x='week', y='cm', color='period', title='Weekly contribution margin'))
with tabs[1]:
    show(px.bar(f.groupby(['hour','period']).size().reset_index(name='orders'), x='hour', y='orders', color='period', title='Orders by hour'))
    show(px.bar(f.groupby('hour').cm.mean().reset_index(), x='hour', y='cm', title='CM per order by hour'))
    x = summary('period'); cols = st.columns(2)
    for i,(m,t) in enumerate([('gmv','GMV'),('cm_per_order','CM per order'),('on_time_pct','On-time %'),('refund_rate_pct','Refund rate %')]):
        with cols[i%2]: show(px.bar(x, x='period', y=m, title=t, color='period'))
    table(x,'night_vs_day'); table(summary('hour'),'by_hour')
with tabs[2]:
    x = summary('city').sort_values('cm',ascending=False); x.insert(0,'cm_rank',range(1,len(x)+1))
    show(px.bar(x, x='city', y=['gmv','cm'], barmode='group', title='GMV and contribution margin'))
    y = summary(['city','period']); show(px.bar(y, x='city', y='cm_per_order', color='period', barmode='group', title='CM per order: night vs day'))
    table(x,'city_ranking')
    city = st.selectbox('Drill down: city', x.city)
    z = f[f.city==city].groupby(['store_id','period']).agg(orders=('order_id','size'), cm=('cm','sum')).reset_index()
    show(px.bar(z, x='store_id', y='cm', color='period', barmode='group', title=f'Store CM in {city}')); table(z.round(2),'store_drilldown')
with tabs[3]:
    night = f[f.is_night].customer_id.value_counts()
    u = f.groupby('customer_id').agg(orders=('order_id','size'), night=('is_night','sum')); u['day']=u.orders-u.night
    u['type']=u.night.gt(0).map({True:'Ordered at night',False:'Day only'})
    a,b,c = st.columns(3)
    a.metric('Night customers', f'{len(night):,}'); b.metric('Night repeat rate', f'{100*night.ge(2).mean():.2f}%' if len(night) else 'n/a'); c.metric('Orders per customer', f'{u.orders.mean():.2f}')
    show(px.histogram(u, x='orders', color='type', barmode='overlay', title='Customer order frequency'))
    table(u.groupby('type').agg(customers=('orders','size'), day_orders_per_customer=('day','mean')).round(2).reset_index(),'day_ordering')
    st.caption('Descriptive only: night users are self-selected, so this is not a causal effect.')
with tabs[4]:
    st.info('Intention-to-treat, post-launch. City and Week filters apply; date, hour band and group filters do not, to keep the arms comparable.')
    users = cust[cust.city.str.lower().isin([c for c,v in __import__('data_cleaning').CITY.items() if not cities or v in cities])].set_index('customer_id')
    s = d[d.since_launch & d.customer_id.isin(users.index)]
    if weeks: s = s[s.week.isin(weeks)]
    if s.empty: st.warning('Experiment data starts in week 9.')
    else:
        T = users.experiment_group=='free_delivery'; n = s[s.is_night]; rows=[]
        per = lambda x,v=None: (x.groupby('customer_id').size() if v is None else x.groupby('customer_id')[v].sum()).reindex(users.index, fill_value=0)
        for name,v in [('Conversion (any order)',per(s).gt(0).astype(int)),('Conversion (night)',per(n).gt(0).astype(int)),('Orders / assigned user',per(s)),
                       ('Night orders / assigned user',per(n)),('GMV / assigned user',per(s,'gmv')),('CM / assigned user (incl. store cost)',per(s,'cm'))]:
            rows.append(compare(name, v[T], v[~T], 'two-proportion z-test' if 'Conversion' in name else 'Welch t-test'))
        x = pd.DataFrame(rows); table(x,'experiment_filtered')
        x['err'] = 100*(x.ci_high-x['diff'])/x.control; 
        show(px.scatter(x, x='lift_pct', y='metric', error_x='err', title='Lift vs control (%) with 95% CI').add_vline(x=0))
    st.subheader('Full-sample results (all cities, all weeks)')
    table(pd.read_csv(ROOT/'reports/experiment_results.csv'),'experiment_full')
    w = pd.read_csv(ROOT/'reports/experiment_weekly.csv'); w['err']=1.96*(w.ci_high-w.ci_low)/3.92
    show(px.line(w, x='week', y='diff', error_y='err', markers=True, title='Novelty check: extra night orders per user, by week'))
with tabs[5]:
    st.markdown((ROOT/'reports/data_quality_report.md').read_text()); st.caption('Full-dataset figures; filters do not apply.')
    table(pd.read_csv(ROOT/'reports/answer_table.csv'),'answer_table')
