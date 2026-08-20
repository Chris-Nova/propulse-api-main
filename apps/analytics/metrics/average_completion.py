from statistics import mean
from typing import Dict, Tuple, Optional
from ..utils.time import duration_days, is_within_period


def _average_completion_time_value(milestones, period_start, period_end) -> float:
    completion_times = []

    for milestone in milestones:
        assigned_at = milestone["assigned_at"]
        completed_at = milestone["completed_at"]

        if not assigned_at or not completed_at or not milestone["is_completed"]:
            continue

        if period_start and period_end and not is_within_period(completed_at, period_start, period_end):
            continue

        duration = duration_days(assigned_at, completed_at)
        if duration is not None:
            completion_times.append(duration)

    return round(mean(completion_times), 1) if completion_times else 0


def compute(milestones, periods: Dict[str, Tuple]) -> Tuple[Dict[str, Optional[float]], float]:
    """Return VALUE_RATE_ENTITY for average completion time and current average."""
    current_start, current_end = periods["current"]
    previous_start, previous_end = periods["previous"]

    current_avg = _average_completion_time_value(milestones, current_start, current_end)
    previous_avg = _average_completion_time_value(milestones, previous_start, previous_end)

    rate = 0
    if previous_avg:
        rate = round(((previous_avg - current_avg) / previous_avg) * 100, 1)

    return {
        "value": current_avg,
        "rate": rate,
    }, current_avg

