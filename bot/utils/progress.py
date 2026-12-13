from datetime import date


def progress_bar(percent: int, width: int = 10) -> str:
    percent = max(0, min(100, percent))
    filled = round(percent * width / 100)
    return "▰" * filled + "▱" * (width - filled)


def percent_change(current: int, previous: int) -> str:
    if previous == 0:
        return "No previous-period comparison available"
    difference = current - previous
    if difference == 0:
        return "Same as the previous period"
    direction = "higher" if difference > 0 else "lower"
    return f"{abs(difference)} percentage point(s) {direction} than the previous period"


def period_bounds(today: date, period: str) -> tuple[date, date, date, date]:
    if period == "today":
        current_start = today
        current_end = today
        previous_start = today.fromordinal(today.toordinal() - 1)
        previous_end = previous_start
    elif period == "week":
        current_start = today.fromordinal(today.toordinal() - today.weekday())
        current_end = today
        previous_end = current_start.fromordinal(current_start.toordinal() - 1)
        previous_start = previous_end.fromordinal(previous_end.toordinal() - 6)
    elif period == "month":
        current_start = today.replace(day=1)
        current_end = today
        if today.month == 1:
            previous_end = today.replace(year=today.year - 1, month=12, day=31)
        else:
            previous_month = today.month - 1
            previous_start = today.replace(month=previous_month, day=1)
            import calendar
            previous_end = previous_start.replace(day=calendar.monthrange(today.year, previous_month)[1])
        previous_start = previous_end.replace(day=1)
    elif period == "year":
        current_start = today.replace(month=1, day=1)
        current_end = today
        previous_start = today.replace(year=today.year - 1, month=1, day=1)
        previous_end = today.replace(year=today.year - 1, month=12, day=31)
    else:
        raise ValueError("Unknown period")
    return current_start, current_end, previous_start, previous_end
