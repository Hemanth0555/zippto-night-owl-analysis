# AI judgment
**Where AI helped:** Claude profiled the files and wrote the pipeline, SQL, statistics, dashboard and first drafts of the reports.

**Verification:** `verify()` in `src/analysis.py` recomputes Q1–Q9 in pandas and fails the run on any mismatch; the row reconciliation is asserted; duplicate copies are asserted identical after IST conversion; store cost per order is reconciled with the full store-night grid. Q10–Q12 are single SQL computations checked against pipeline counts and the experiment table, not independently re-implemented in full.

**A real AI mistake:** the first draft of `experiment.py` labelled a metric "orders per ordering user" while passing every assigned user, including those with zero orders. That is just orders per assigned user under the wrong name. It was caught on reading the code and replaced with a filter on users with at least one order. That filtered metric is conditioned on post-treatment behaviour, so it is labelled descriptive and is not used for the decision.

**Brief vs data:** the project brief defined net revenue as GMV minus discounts. `cost_sheet.json` defines it as 22% of (GMV − discount) plus delivery fee. The official file was followed; the other formula would badly overstate margin.

**Human judgment needed:** refunds are shown beside contribution margin rather than inside it (question 6 does not list them); the recommendation to restrict rather than stop; treating store cost as avoidable if a city closes; the 4-week stop rule. Confirm you agree with each before submitting.
