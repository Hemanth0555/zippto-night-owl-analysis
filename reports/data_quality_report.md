# Data quality report

| Issue | Rows affected | Method |
|---|---:|---|
| Duplicate rows (same order_id) | 3,702 | Removed; copies identical after IST conversion; logged in removed_rows.csv |
| City spelling variants | 102,359 | Mapped to 4 canonical names |
| UTC timestamps (legacy_pos) | 102,224 | Added 5h30m |
| Test orders (raw rows) | 917 | Removed (is_test / C_TEST_QA, GMV Rs 1) |
| Refund negative rows (raw) | 10,128 | Moved to refunds.csv; linked by order_id |
| Cancelled orders | 8,661 | Excluded (not delivered) |
| Missing promo_code | 280,899 | Valid: no promo used |
| Missing delivered_minutes | 18,921 | Cancelled/refund rows only; no imputation |
| Invalid amounts | 0 | Checked; none |
| Orphan refunds | 0 | Checked; none |

## Reconciliation (before vs after)

| Step | Rows |
|---|---:|
| Raw orders.csv | 340,249 |
| less duplicates | -3,702 |
| less test orders | -900 |
| less refunds (kept separately) | -10,005 |
| less cancelled | -8,661 |
| **Final delivered orders** | **316,981** |

Raw city spellings: 13 → 4. Raw delivered rows: 321,328 → 316,981. Store-nights: 896, of which zero-order: 0.
