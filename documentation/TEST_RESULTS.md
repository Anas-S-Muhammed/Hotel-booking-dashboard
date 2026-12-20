# Verification record and remaining evaluation

## Executed tests

Command: `python -m pytest -q --disable-warnings`

Result: **16 passed**. Syntax compilation of `app.py` and `analytics.py` also passed. Environment: pandas 2.2.3, Plotly 6.5.2, NumPy 2.3.5, openpyxl 3.1.5. All 30 chart panels serialized successfully using both the full dataset and a single-record subset. This is a programmatic chart-generation test, not visual inspection of a live application.

| Check | Verified result |
|---|---|
| Dataset shape | 119,208 × 86 |
| Missing cells | 0 |
| Surrogate booking ID uniqueness | 119,208 |
| Arrival date bounds | 2015-07-01 to 2017-08-31 |
| Canceled bookings | 44,198 |
| Cancellation rate | 37.08% (rounded) |
| City Hotel filter | 79,162 |
| Deduplicated view | 87,228, cancellation rate 27.52% (rounded) |
| Standard quality view | 118,298 |
| Gross booking value | EUR 42,708,813.15 |
| Estimated realized value | EUR 25,986,976.03 |
| Canceled booking value | EUR 16,721,837.12 |
| Combined filters / empty data | Passed |

## Not yet executed: live browser checks

Streamlit was unavailable and installation failed in the authoring runtime. The team must run these tests locally and record actual results, screenshots and performance measurements. No usability feedback has been fabricated.

- [ ] Start application; verify all six navigation sections render without errors.
- [ ] Check default KPI figures against the table above.
- [ ] Select City Hotel and confirm 79,162 records; change multiple filters and verify chart values.
- [ ] Toggle duplicate exclusion with other filters cleared; confirm 87,228 and 27.52%.
- [ ] Toggle standard quality only with other filters cleared; confirm 118,298.
- [ ] Reset all filters and confirm original counts.
- [ ] Select an impossible combination (2015 and January) and verify empty-state message.
- [ ] Inspect chart labels, tooltips, legends, axes, chronological sorting and map rendering.
- [ ] Inspect the browser at typical laptop and smaller viewport widths.
- [ ] Export filtered data and confirm the exported row count and filters.
- [ ] Record cold-start and filter-response times on the actual laptop.
- [ ] Ask several consenting users to answer basic business questions using the dashboard; record task completion, clarity and feedback.
- [ ] Record changes made by the team and capture final screenshots after testing.
