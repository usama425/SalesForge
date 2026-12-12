"""Beat schedules and coverage with no Frappe imports."""

from datetime import date, timedelta

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def week_start(day: date) -> date:
	return day - timedelta(days=day.weekday())


def nth_weekday_of_month(day: date) -> int:
	return (day.day - 1) // 7 + 1


def occurs_on(
	day: date, frequency: str, weekday: str, anchor: date | None = None, week_of_month: int = 1
) -> bool:
	"""Whether a beat runs on a day.

	Weekly: every `weekday`. Fortnightly: every other week counted from the anchor date's week.
	Monthly: the n-th `weekday` of the month (week_of_month 1-4).
	"""
	if WEEKDAYS[day.weekday()] != weekday:
		return False
	if frequency == "Weekly":
		return True
	if frequency == "Fortnightly":
		anchor = anchor or day
		weeks = (week_start(day) - week_start(anchor)).days // 7
		return weeks % 2 == 0
	if frequency == "Monthly":
		return nth_weekday_of_month(day) == max(1, min(4, int(week_of_month or 1)))
	return False


def dates_in_range(
	start: date, end: date, frequency: str, weekday: str, anchor=None, week_of_month: int = 1
) -> list[date]:
	out, day = [], start
	while day <= end:
		if occurs_on(day, frequency, weekday, anchor, week_of_month):
			out.append(day)
		day += timedelta(days=1)
	return out


def visits_per_month(frequency: str) -> float:
	return {"Weekly": 52 / 12, "Fortnightly": 26 / 12, "Monthly": 1.0}.get(frequency, 0.0)


def compliance(visits: int, required: float) -> float | None:
	"""Visits made against visits the outlet class needs, in percent (capped at 100)."""
	if not required:
		return None
	return round(min(100.0, 100.0 * visits / required), 1)


def coverage(planned: int, visited: int) -> float | None:
	return round(100.0 * visited / planned, 1) if planned else None


def days_since(last: date | None, today: date) -> int | None:
	return (today - last).days if last else None


def overdue(last: date | None, today: date, every_days: int) -> bool:
	"""An outlet that should be seen every N days and was not (or never)."""
	return last is None or (today - last).days > every_days
