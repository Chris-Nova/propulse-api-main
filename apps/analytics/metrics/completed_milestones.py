from typing import Dict, Tuple, Optional


def compute(milestones, periods: Dict[str, Tuple]) -> Dict[str, Optional[float]]:
    current_start, current_end = periods["current"]
    previous_start, previous_end = periods["previous"]

    # Count ALL completed milestones (total, not period-specific)
    total_completed = []
    
    # Count completions within periods for rate calculation
    current_period_completed = []
    previous_period_completed = []
    
    for milestone in milestones:
        is_completed = milestone.get("is_completed", False)
        
        if is_completed:
            # Add to total completed count
            total_completed.append(milestone)
            
            # Get completion date for period-based rate calculation
            completed_at = milestone.get("completed_at")
            
            # Track completions by period for rate calculation
            if completed_at:
                from ..utils.time import is_within_period
                
                if is_within_period(completed_at, current_start, current_end):
                    current_period_completed.append(milestone)
                
                if is_within_period(completed_at, previous_start, previous_end):
                    previous_period_completed.append(milestone)

    # Total completed milestones (all time)
    completed_count = len(total_completed)
    
    # Calculate rate based on period comparison
    current_period_count = len(current_period_completed)
    previous_period_count = len(previous_period_completed)
    
    rate = 0
    if previous_period_count > 0:
        rate = round(((current_period_count - previous_period_count) / previous_period_count) * 100, 1)
    elif current_period_count > 0:
        rate = 100.0

    return {
        "value": completed_count,
        "rate": rate,
    }