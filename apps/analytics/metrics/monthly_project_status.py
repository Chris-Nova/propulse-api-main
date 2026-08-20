from typing import Dict, List
from datetime import datetime, timedelta
from calendar import monthrange, month_name
from ..utils.time import parse_datetime, now


def _compute_weeks_for_month(milestones, year: int, month: int, current_time) -> List[Dict]:
    """Compute weeks data for a specific month."""
    from django.utils import timezone
    
    # Get first and last day of the month
    first_day = datetime(year, month, 1)
    last_day_num = monthrange(year, month)[1]
    last_day = datetime(year, month, last_day_num, 23, 59, 59)
    
    # Make timezone aware
    if current_time.tzinfo:
        if timezone.is_naive(first_day):
            first_day = timezone.make_aware(first_day, current_time.tzinfo)
        if timezone.is_naive(last_day):
            last_day = timezone.make_aware(last_day, current_time.tzinfo)
    
    # Calculate week boundaries (4 weeks)
    weeks = []
    days_in_month = last_day_num
    days_per_week = days_in_month / 4
    
    for week_num in range(1, 5):
        # Calculate week start and end
        week_start_day = int((week_num - 1) * days_per_week) + 1
        week_end_day = int(week_num * days_per_week)
        
        # Ensure we don't exceed month boundaries
        if week_num == 4:
            week_end_day = last_day_num
        
        week_start = datetime(year, month, week_start_day)
        week_end = datetime(year, month, week_end_day, 23, 59, 59)
        
        # Make timezone aware
        if current_time.tzinfo:
            if timezone.is_naive(week_start):
                week_start = timezone.make_aware(week_start, current_time.tzinfo)
            if timezone.is_naive(week_end):
                week_end = timezone.make_aware(week_end, current_time.tzinfo)
        
        completed_count = 0
        uncompleted_count = 0
        
        for milestone in milestones:
            raw_milestone = milestone.get("raw", {})
            subtasks = raw_milestone.get("subtasks", [])
            
            completed_at = milestone.get("completed_at")
            created_at = milestone.get("created_at")
            assigned_at = milestone.get("assigned_at")
            is_completed = milestone.get("is_completed", False)
            
            # Determine when task was created/started
            task_start = assigned_at or created_at
            if not task_start:
                continue
            
            # Ensure dates are timezone-aware for comparison
            if task_start and not task_start.tzinfo and current_time.tzinfo:
                task_start = timezone.make_aware(task_start, current_time.tzinfo)
            if completed_at and not completed_at.tzinfo and current_time.tzinfo:
                completed_at = timezone.make_aware(completed_at, current_time.tzinfo)
            
            # If no subtasks, treat milestone as a single task
            if not subtasks:
                if is_completed and completed_at:
                    # Check if completed within this week
                    if week_start <= completed_at <= week_end:
                        completed_count += 1
                else:
                    # For uncompleted tasks, count them in the week when they were created
                    if week_start <= task_start <= week_end:
                        uncompleted_count += 1
            else:
                # Count subtasks - each subtask is a task
                for subtask in subtasks:
                    subtask_status = subtask.get("status", "").lower()
                    is_subtask_completed = subtask_status == "completed"
                    
                    if is_subtask_completed and completed_at:
                        # Check if completed within this week
                        if week_start <= completed_at <= week_end:
                            completed_count += 1
                    else:
                        # For uncompleted subtasks, count them when the milestone was created/started
                        if week_start <= task_start <= week_end:
                            uncompleted_count += 1
        
        # Calculate total tasks for this week
        total_tasks = completed_count + uncompleted_count
        
        # Calculate percentages (for chart display)
        completed_percentage = round((completed_count / total_tasks * 100), 1) if total_tasks > 0 else 0
        uncompleted_percentage = round((uncompleted_count / total_tasks * 100), 1) if total_tasks > 0 else 0
        
        weeks.append({
            "week": f"Week {week_num}",
            "completed": completed_count,
            "uncompleted": uncompleted_count,
            "completed_percentage": completed_percentage,
            "uncompleted_percentage": uncompleted_percentage,
            "total": total_tasks,
        })
    
    return weeks


def compute(milestones, month: int = None, year: int = None) -> List[Dict]:
    """Compute monthly project status for all 12 months of the year. """
    current_time = now()
    
    if year is None:
        year = current_time.year
    
    # Compute data for all 12 months of the year
    monthly_data = []
    
    for month_num in range(1, 13):
        weeks = _compute_weeks_for_month(milestones, year, month_num, current_time)
        
        monthly_data.append({
            "month": month_num,
            "month_name": month_name[month_num],
            "year": year,
            "weeks": weeks,
        })
    
    return monthly_data