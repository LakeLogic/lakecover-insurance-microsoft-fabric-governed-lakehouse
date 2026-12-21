"""External-logic hook for the date dimension.

Delegates to LakeLogic core's calendar generator. Its frame replaces the header-only seed rows before the contract
validates them, so the contract's model names exactly these columns. Holidays: bank holidays in England and Wales, with substitute days.
"""
from __future__ import annotations

from datetime import date, timedelta

from lakelogic.core.dim_date import generate_date_dimension, get_uk_bank_holidays


def extra_holidays(first: int, last: int) -> dict:
    """When Christmas, Boxing Day or New Year's Day falls at a weekend, the next free weekday is the bank holiday."""
    out = {}
    for y in range(first, last + 1):
        taken = set(get_uk_bank_holidays(y))
        for d, name in ((date(y, 1, 1), "New Year's Day"), (date(y, 12, 25), "Christmas Day"), (date(y, 12, 26), "Boxing Day")):
            if d.weekday() >= 5:
                sub = d
                while sub.weekday() >= 5 or sub in taken:
                    sub += timedelta(days=1)
                taken.add(sub)
                out[sub.isoformat()] = f"{name} (substitute day)"
    return out


def run(good_df=None, **kwargs):
    start, end = kwargs.get("start_date", "2020-01-01"), kwargs.get("end_date", "2030-12-31")
    frame = generate_date_dimension(
        start_date=start,
        end_date=end,
        fiscal_year_start_month=int(kwargs.get("fiscal_year_start_month", 1)),
        holiday_calendar="uk",
        custom_holidays=extra_holidays(int(str(start)[:4]), int(str(end)[:4])),
        engine="polars",
    )
    # The frame type the step runs on: a Spark step is handed a Spark frame and gets one back.
    spark = getattr(good_df, "sparkSession", None) if good_df is not None else None
    if spark is not None:
        return spark.createDataFrame(frame.to_pandas())
    return frame
