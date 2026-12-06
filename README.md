# LinkedIn scheduling candidate

This is a standalone candidate for the currently empty
`hzam9900/linkedin-publish-analytics-studio` repository. It has not been
committed or published.

## Rule

Compute a 30-day collection date as the publication's **local calendar date**
plus `timedelta(days=30)`. Do not use month arithmetic, the previous snapshot
date, elapsed UTC hours, or a corresponding day in the next month. The caller
must supply the publication date in the publisher's local calendar.

For example, a publication local date of 2026-11-26 yields 2026-12-26.

## Files

- `scheduling.py`: the date helper.
- `tests/test_scheduling.py`: synthetic month-end, year-end, leap-year, and
  validation cases.

All examples are synthetic. No LinkedIn records or private analytics are
included.

Run the tests from this directory with `python -m unittest discover -s tests`.
