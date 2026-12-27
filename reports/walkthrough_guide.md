# 20-minute walkthrough
| Min | Topic |
|---|---|
|0–2|Question, verdict: Restrict|
|2–6|Data and cleaning|
|6–10|Unit economics|
|10–14|Experiment|
|14–17|Dashboard demo|
|17–20|Recommendation, limitations|

## Cleaning decisions
- `legacy_pos` rows end in Z (UTC): add 5h30. `app` rows are IST. Done before de-duplicating so copies match.
- Duplicates: one row per `order_id`; the code first asserts that no copies conflict. Only 1,133 are exact raw duplicates, the rest are cross-system copies.
- City: lowercase, then map to four names; unknown spellings fail the run.
- Test orders: `is_test` or `C_TEST_QA` (Rs 1 GMV).
- Refunds: id `X-R` links to `X`; logged 6 hours later, so attributed to the original order's time.
- Missing values are structural (no promo; no delivery time on cancelled/refund rows), so nothing is imputed.

## Formula
CM = 0.22 × (GMV − discount) + delivery fee − rider cost (by IST hour) − Rs 7 packaging − store share.
Store share = Rs 2,300 / orders in that store-night, night orders since launch only. The grid is 16 stores × 56 nights = 896; none had zero orders, but the code keeps them if they occur.

## SQL (sql/analysis_queries.sql)
Q1 count; Q2 sum(GMV−refund) with RANK; Q3 average of a boolean; Q4–Q5 grouped averages; Q6–Q7 subtract store cost from the store-night table, not from orders, so empty nights count; Q8 count per customer then share with ≥2; Q9 ratio of sums; Q10 rows minus distinct ids; Q11 source filter; Q12 LEFT JOIN from assignment so zero-order users stay.

## Key lines of code
- `ts = stamp + 330 min if legacy_pos`: timezone fix.
- `dup = o.order_id.duplicated()`: keeps the first copy.
- `reindex(u.index, fill_value=0)`: the intention-to-treat step.
- `cov_type='cluster'`: repeat orders from one user are not independent.
- `scale = all users / control users`: projects the control arm to everyone.

## Experiment method and interpretation
Welch t-test (unequal variances) for per-user means, two-proportion z-test for conversion, user-clustered OLS for per-order metrics, 95% normal intervals. A p-value is the chance of a gap this large if there were no true effect; it is not the chance the result is wrong. Many metrics are tested: the headline effects survive a Bonferroni correction, but variable CM per user (p≈0.02) would not. Its sign agrees with the fully loaded figure.

## Hard questions
1. **Why not stop entirely?** Bengaluru is positive before refunds without free delivery and Mumbai is near zero. After refunds both are negative, hence a trial with a stop rule.
2. **Orders rose 14.9%, why remove free delivery?** Night conversion was flat, contribution per user fell and the lift faded.
3. **Is store cost fair to allocate to orders?** Allocation is for per-order reporting. Decisions use store-night totals.
4. **Would closed-city customers order by day?** Unknown. Day orders did not significantly change with free night delivery, but that does not show what closure would do.
5. **Fully loaded CM per user in the experiment?** It splits a shared fixed cost by order count, so variable CM is the cleaner causal measure.

## Limitations
8 weeks; flat margin; store cost assumed avoidable; no lifetime value; city scenario is modelled; dashboard filtered views carry each order's original store share.
