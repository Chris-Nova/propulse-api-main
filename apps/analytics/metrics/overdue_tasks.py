from datetime import timedelta
from typing import Dict, Optional, Tuple
from ..utils.time import now, parse_datetime


def compute(milestones, periods: Dict[str, Tuple] = None, threshold_days=7) -> Dict[str, Optional[float]]:
    """
    Return VALUE_RATE_ENTITY for overdue tasks.
    If periods provided, calculates trend (percentage change) between current and previous periods.
    
    Overdue task definition: Task assigned more than threshold_days ago that is not completed.
    """
    current_time = now()
    current_threshold_time = current_time - timedelta(days=threshold_days)
    
    # Current period overdue count (tasks overdue NOW)
    current_overdue_count = 0
    total_uncompleted_count = 0

    for milestone in milestones:
        assigned_at = milestone.get("assigned_at")
        if not assigned_at:
            continue
        
        assigned_at_dt = parse_datetime(assigned_at)
        if not assigned_at_dt:
            continue
        
        is_completed = milestone.get("is_completed", False)
        completed_at = milestone.get("completed_at")
        completed_at_dt = parse_datetime(completed_at) if completed_at else None
        
        # Task is currently uncompleted
        is_currently_uncompleted = not is_completed
        
        if is_currently_uncompleted:
            total_uncompleted_count += 1
            # Task is overdue if assigned more than threshold_days ago
            if assigned_at_dt < current_threshold_time:
                current_overdue_count += 1
    
    # Calculate rate based on whether we have periods for trend comparison
    if periods:
        # Calculate previous period overdue count (tasks that were overdue at the end of previous period)
        previous_end = periods["previous"][1]  # End of previous period (30 days ago)
        previous_threshold_time = previous_end - timedelta(days=threshold_days)
        previous_overdue_count = 0
        
        for milestone in milestones:
            assigned_at = milestone.get("assigned_at")
            if not assigned_at:
                continue
            
            assigned_at_dt = parse_datetime(assigned_at)
            if not assigned_at_dt:
                continue
            
            # For previous period, task was overdue if:
            # - Assigned before (previous_end - threshold_days)
            # - AND not completed by previous_end
            if assigned_at_dt < previous_threshold_time:
                is_completed = milestone.get("is_completed", False)
                completed_at = milestone.get("completed_at")
                completed_at_dt = parse_datetime(completed_at) if completed_at else None
                
                # Task was not completed by previous_end if:
                # - Not marked as completed, OR
                # - Completed after previous_end
                # Note: If is_completed=True but completed_at is None, we conservatively assume
                # it was completed before previous_end (to avoid false positives)
                was_not_completed_by_previous = (
                    not is_completed or 
                    (completed_at_dt is not None and completed_at_dt > previous_end)
                )
                
                if was_not_completed_by_previous:
                    previous_overdue_count += 1
        
        # Calculate percentage change (trend)
        # Positive rate = increasing overdue tasks (bad)
        # Negative rate = reducing overdue tasks (good)
        rate = 0
        if previous_overdue_count > 0:
            rate = round(((current_overdue_count - previous_overdue_count) / previous_overdue_count) * 100, 1)
        elif current_overdue_count > 0:
            # If previous was 0 but current has overdue tasks, it's a 100% increase
            rate = 100.0
        # If both are 0, rate stays 0 (no change)
    else:
        # Legacy behavior: calculate percentage of uncompleted tasks that are overdue
        rate = round((current_overdue_count / total_uncompleted_count) * 100, 1) if total_uncompleted_count > 0 else 0

    return {
        "value": current_overdue_count,
        "rate": rate,
    }

