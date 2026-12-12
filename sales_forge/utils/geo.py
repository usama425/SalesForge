"""Geography with no Frappe imports: distances, geo-fences, route optimisation and GPS mileage."""

from itertools import pairwise
from math import asin, cos, radians, sin, sqrt

EARTH_KM = 6371.0088


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
	"""Great-circle distance in km between (lat, lng) points."""
	lat1, lng1 = map(radians, a)
	lat2, lng2 = map(radians, b)
	h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
	return 2 * EARTH_KM * asin(min(1.0, sqrt(h)))


def valid(point) -> bool:
	if not point or point[0] is None or point[1] is None:
		return False
	lat, lng = float(point[0]), float(point[1])
	return -90 <= lat <= 90 and -180 <= lng <= 180 and not (lat == 0 and lng == 0)


def within(point, centre, radius_m: float) -> tuple[bool, float]:
	"""(inside the geo-fence, distance in metres)."""
	metres = haversine(point, centre) * 1000
	return metres <= radius_m, round(metres, 1)


def route_length(points: list, start=None, end=None) -> float:
	path = ([start] if start else []) + list(points) + ([end] if end else [])
	return round(sum(haversine(a, b) for a, b in pairwise(path)), 3)


def nearest_neighbour(points: list, start=None) -> list[int]:
	"""Visiting order (indexes) that always goes to the closest unvisited point."""
	if not points:
		return []
	left = list(range(len(points)))
	if start is None:
		order = [left.pop(0)]
	else:
		first = min(left, key=lambda i: haversine(start, points[i]))
		left.remove(first)
		order = [first]
	while left:
		here = points[order[-1]]
		nxt = min(left, key=lambda i: haversine(here, points[i]))
		left.remove(nxt)
		order.append(nxt)
	return order


def two_opt(points: list, order: list[int], start=None, end=None, rounds: int = 50) -> list[int]:
	"""Improve an order by reversing segments while that shortens the route."""

	def length(o):
		return route_length([points[i] for i in o], start, end)

	best = list(order)
	best_len = length(best)
	for _round in range(rounds):
		improved = False
		for i in range(len(best) - 1):
			for j in range(i + 2, len(best) + 1):
				candidate = best[:i] + best[i:j][::-1] + best[j:]
				cand_len = length(candidate)
				if cand_len + 1e-9 < best_len:
					best, best_len, improved = candidate, cand_len, True
		if not improved:
			break
	return best


def optimise(points: list, start=None, end=None) -> tuple[list[int], float]:
	"""Nearest neighbour then 2-opt. Returns (order, km)."""
	if len(points) < 2:
		return list(range(len(points))), route_length(points, start, end)
	order = two_opt(points, nearest_neighbour(points, start), start, end)
	return order, route_length([points[i] for i in order], start, end)


def track_km(points: list, max_kmh: float = 150.0) -> float:
	"""Distance along a GPS track [(lat, lng, timestamp_seconds)], skipping jumps faster than max_kmh
	(bad fixes) so they do not inflate mileage."""
	total = 0.0
	last = None
	for p in points:
		if not valid(p[:2]):
			continue
		if last is not None:
			km = haversine(last[:2], p[:2])
			hours = max((p[2] - last[2]) / 3600.0, 1 / 3600.0) if len(p) > 2 and len(last) > 2 else None
			if hours is not None and km / hours > max_kmh:
				continue
			total += km
		last = p
	return round(total, 2)


def centre(points: list) -> tuple[float, float] | None:
	good = [p for p in points if valid(p)]
	if not good:
		return None
	return (sum(p[0] for p in good) / len(good), sum(p[1] for p in good) / len(good))
