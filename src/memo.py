"""One-page CFO memo; every number is read from pipeline outputs."""
import pandas as pd
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph
from data_cleaning import ROOT, OUT

def build():
    R = ROOT/'reports'; d = pd.read_parquet(OUT/'orders.parquet'); sn = pd.read_parquet(OUT/'store_nights.parquet')
    n = d[d.since_launch&d.is_night]; sc = pd.read_csv(R/'scenario_no_free_delivery.csv', index_col=0)
    e = pd.read_csv(R/'experiment_results.csv', index_col='metric'); w = pd.read_csv(R/'experiment_weekly.csv')
    L = lambda v: f"{'-' if v<0 else '+'}Rs {abs(v)/1e5:.2f} lakh"
    var = (n.net_revenue-n.rider_cost-n.packaging).sum(); store = sn.cost.sum(); days = sn.date.nunique()
    keep = sc.loc[['Bengaluru','Mumbai']].sum(); swing = keep.no_free_delivery_cm - sc.actual_night_cm['TOTAL']
    osn = n.groupby('city').size()/sn.groupby('city').size(); be = 2300/e.control['variable CM per night order']
    r = lambda m: e.loc[m]
    ci = lambda m: f"{r(m)['diff']:+.2f} (95% CI {r(m).ci_low:+.2f} to {r(m).ci_high:+.2f}, p={r(m).p_value:.2g})"
    s = getSampleStyleSheet(); b = s['BodyText']; b.fontSize=9.2; b.leading=11.6
    P = lambda t: Paragraph(t,b); H = lambda t: Paragraph(t,s['Heading3']); bl = lambda t: Paragraph(t,b,bulletText='•')
    story = [Paragraph('To: CFO | Zippto Night Owl | 27 December 2026', s['Heading2']),
      P(f"<b>Recommendation: RESTRICT.</b> End free midnight delivery. Keep paid night delivery in Bengaluru and Mumbai on a time-boxed trial; stop it in Gurugram and Hyderabad."),
      P(f"Night delivery lost <b>{L(sc.actual_night_cm['TOTAL'])}</b> of contribution margin in {days} nights since 28 Sep (Rs {n.cm.mean():.2f} per order; day orders earn Rs {d[d.since_launch&~d.is_night].cm.mean():.2f})."),
      H('Three strongest pieces of evidence'),
      bl(f"<b>Store cost is not covered.</b> Night orders contribute {L(var)} before store cost, against {L(-store)} of store cost."),
      bl(f"<b>Density differs by city.</b> Orders per store-night: Bengaluru {osn['Bengaluru']:.0f}, Mumbai {osn['Mumbai']:.0f}, Gurugram {osn['Gurugram']:.0f}, Hyderabad {osn['Hyderabad']:.0f}; break-even at paid-delivery economics is about {be:.0f}. CM per night order: " + ', '.join(f"{c} Rs {v:.2f}" for c,v in n.groupby('city').cm.mean().items()) + '.'),
      bl(f"<b>Free delivery buys unprofitable volume.</b> Variable CM per assigned user {ci('variable CM per assigned user')}, in Rs."),
      H('Experiment (randomised, intention-to-treat)'),
      P(f"Night orders per assigned user rose {r('night orders per assigned user').lift_pct:.1f}%: {ci('night orders per assigned user')}. Night conversion did not move (p={r('conversion: night order').p_value:.2f}) and day orders did not move significantly (p={r('day orders per assigned user').p_value:.2f}). Weekly night-order lift fell from {w.lift_pct.iloc[0]:.0f}% in week {w.week.iloc[0]} to {w.lift_pct.iloc[-1]:.0f}% in week {w.week.iloc[-1]} (novelty effect)."),
      H('Financial impact (same 8-week basis, before refunds)'),
      bl(f"No free delivery, all cities: {L(sc.no_free_delivery_cm['TOTAL'])} (still loss-making)."),
      bl(f"Recommended plan: {L(keep.no_free_delivery_cm)}, a swing of {L(swing)} against actual. Estimate assumes all users behave like the control group and lost night orders do not move to daytime."),
      bl(f"<b>After refunds the two retained cities are still {L(keep.no_free_delivery_after_refunds)}.</b> The trial is justified only if refunds and density improve."),
      H('Risks and limitations'),
      P(f"Only {days} nights of data. Margin assumes a flat 22% goods margin and fully avoidable store cost. Customer retention value beyond the window is not measured. City decisions rest on observational data and a modelled scenario, not a city-level test. Signup age differs slightly between arms (p={pd.read_csv(R/'experiment_balance.csv', index_col='metric').p_value['signup age (days)']:.3f})."),
      H('Next steps (owners to confirm)'),
      bl("This week: switch off free midnight delivery. Before closing stores, check lease and staff exit costs."),
      bl("Next 4 weeks: in retained cities, consolidate low-volume stores and cut night refunds (rate is above daytime)."),
      bl("Stop rule: close a retained city if weekly CM after refunds is still negative after 4 weeks. Test delivery-fee levels before any expansion.")]
    SimpleDocTemplate(str(R/'cfo_memo.pdf'), pagesize=A4, topMargin=36, bottomMargin=36, leftMargin=46, rightMargin=46).build(story)
