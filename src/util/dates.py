from datetime import date
import calendar
from typing import List

WEEKDAY_MAP = {"mon":0, "tue":1, "wed":2, "thu":3, "fri":4, "sat":5, "sun":6}

def dates_in_month_by_weekdays(ym: str, weekdays: List[str]) -> List[str]:
    """ym: 'YYYY-MM', weekdays 예: ['fri'] 또는 ['fri','sat']"""
    y, m = map(int, ym.split("-"))
    _, days_in_month = calendar.monthrange(y, m)
    wanted = {WEEKDAY_MAP[w] for w in weekdays}
    out: List[str] = []
    for d in range(1, days_in_month + 1):
        if date(y, m, d).weekday() in wanted:
            out.append(f"{y:04d}-{m:02d}-{d:02d}")
    return out