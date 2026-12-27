"""Intention-to-treat analysis: every assigned user counts, including those with zero orders."""
import numpy as np, pandas as pd, statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest
from data_cleaning import ROOT, OUT, LAUNCH

def compare(name, t, c, kind='Welch t-test'):
    """t, c: one value per assigned user."""
    diff = t.mean()-c.mean(); se = np.sqrt(t.var()/len(t)+c.var()/len(c))
    p = proportions_ztest([t.sum(),c.sum()],[len(t),len(c)])[1] if kind=='two-proportion z-test' else stats.ttest_ind(t,c,equal_var=False).pvalue
    return dict(metric=name, control=c.mean(), free_delivery=t.mean(), diff=diff, ci_low=diff-1.96*se, ci_high=diff+1.96*se,
                lift_pct=100*diff/c.mean() if c.mean() else np.nan, p_value=p, test=kind)

def ratio(name, df, col):
    """Per-order metric: orders from one user are correlated, so cluster standard errors by user."""
    m = smf.ols(f'{col} ~ treat', df).fit(cov_type='cluster', cov_kwds={'groups':pd.factorize(df.customer_id)[0]})
    lo, hi = m.conf_int().loc['treat']; c, b = m.params['Intercept'], m.params['treat']
    return dict(metric=name, control=c, free_delivery=c+b, diff=b, ci_low=lo, ci_high=hi, lift_pct=100*b/abs(c), p_value=m.pvalues['treat'], test='OLS, user-clustered SE')

def run():
    d = pd.read_parquet(OUT/'orders.parquet'); u = pd.read_parquet(OUT/'customers.parquet').set_index('customer_id')
    s = d[d.since_launch].copy(); s['treat'] = (s.experiment_group=='free_delivery').astype(int)
    s['var_cm'] = s.net_revenue-s.rider_cost-s.packaging      # before fixed store cost
    s['cm_refunds'] = s.var_cm-s.refund
    n = s[s.is_night]; T = u.experiment_group=='free_delivery'
    per = lambda x,col=None: (x.groupby('customer_id').size() if col is None else x.groupby('customer_id')[col].sum()).reindex(u.index, fill_value=0)
    add = lambda name,v,*k: compare(name, v[T], v[~T], *k)
    pre = d[~d.since_launch]
    bal = [add('pre-launch orders per user', per(pre)), add('pre-launch GMV per user', per(pre,'gmv')),
           add('signup age (days)', (LAUNCH-u.signup_date).dt.days)]
    bal += [add(f'share in {c}', (u.city.str.lower().isin({'Bengaluru':['bengaluru','bangalore','blr'],'Mumbai':['mumbai','bombay'],'Gurugram':['gurugram','gurgaon'],'Hyderabad':['hyderabad','hyd']}[c])).astype(int), 'two-proportion z-test') for c in ['Bengaluru','Mumbai','Gurugram','Hyderabad']]
    res = [add('conversion: any order', (per(s)>0).astype(int), 'two-proportion z-test'),
           add('conversion: night order', (per(n)>0).astype(int), 'two-proportion z-test'),
           add('orders per assigned user', per(s)), add('night orders per assigned user', per(n)), add('day orders per assigned user', per(s[~s.is_night])),
           add('GMV per assigned user', per(s,'gmv')),
           add('variable CM per assigned user', per(s,'var_cm')), add('CM after refunds per user (before store cost)', per(s,'cm_refunds')),
           add('fully loaded CM per assigned user', per(s,'cm')),
           ratio('AOV (all orders)', s, 'gmv'), ratio('AOV (night)', n, 'gmv'), ratio('variable CM per order', s, 'var_cm'),
           ratio('variable CM per night order', n, 'var_cm'), ratio('fully loaded CM per night order', n, 'cm')]
    f = per(s); res.append(compare('order frequency among ordering users', f[T&(f>0)], f[~T&(f>0)]))
    weeks = []
    for w,x in n.groupby('week'):
        v = per(x); weeks.append(dict(week=w, **compare('night orders per user', v[T], v[~T])))
    weeks = pd.DataFrame(weeks); first = sorted(n.week.unique())[:4]
    change = per(n[~n.week.isin(first)])-per(n[n.week.isin(first)])
    nov = compare('novelty: change in night orders/user, last 4 vs first 4 weeks', change[T], change[~T]); nov['lift_pct']=np.nan
    res = pd.DataFrame(res+[nov]); bal = pd.DataFrame(bal)
    res.to_csv(ROOT/'reports/experiment_results.csv', index=False); bal.to_csv(ROOT/'reports/experiment_balance.csv', index=False)
    weeks.to_csv(ROOT/'reports/experiment_weekly.csv', index=False)
    return res, bal, weeks, T.value_counts()
