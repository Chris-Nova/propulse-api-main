from typing import Dict, Optional, Tuple
from ..utils.time import parse_datetime


def compute(projects, milestones, periods: Dict[str, Tuple] = None) -> Dict[str, Optional[float]]:
    """
    Return VALUE_RATE_ENTITY for active projects.
    If periods provided, calculates trend (percentage change) between current and previous periods.
    
    Active project definition: Project with incomplete milestones OR not marked as completed/archived.
    """
    # Convert to list to iterate multiple times
    projects_list = list(projects)
    total_count = len(projects_list)

    milestones_by_project = {}
    for milestone in milestones:
        milestones_by_project.setdefault(milestone["project"].uuid, []).append(milestone)

    def project_is_active_now(project):
        """Check if project is currently active."""
        project_milestones = milestones_by_project.get(project.uuid, [])
        if project_milestones:
            return any(not milestone["is_completed"] for milestone in project_milestones)

        status = (project.status or '').lower() if getattr(project, 'status', None) else ''
        if status in {'completed', 'archived', 'closed', 'done'}:
            return False
        return True

    # Count currently active projects
    current_active_count = sum(1 for project in projects_list if project_is_active_now(project))

    # Calculate rate based on whether we have periods for trend comparison
    if periods:
        previous_end = periods["previous"][1]  # End of previous period
        
        def project_was_active_at(project, at_time):
            """Check if project was active at a specific point in time."""
            # Project must have existed at that time
            if project.created_at > at_time:
                return False
            
            project_milestones = milestones_by_project.get(project.uuid, [])
            
            if project_milestones:
                # Check if any milestone was incomplete at that time
                for milestone in project_milestones:
                    is_completed = milestone.get("is_completed", False)
                    completed_at = milestone.get("completed_at")
                    completed_at_dt = parse_datetime(completed_at) if completed_at else None
                    
                    # Milestone was incomplete at that time if:
                    # - Not completed now, OR
                    # - Completed after that time
                    was_incomplete = (
                        not is_completed or 
                        (completed_at_dt is not None and completed_at_dt > at_time)
                    )
                    
                    if was_incomplete:
                        return True
                
                # All milestones were completed by that time
                return False
            
            # No milestones - check status (status doesn't have historical tracking,
            # so we assume current status was the same)
            status = (project.status or '').lower() if getattr(project, 'status', None) else ''
            if status in {'completed', 'archived', 'closed', 'done'}:
                return False
            return True
        
        # Count projects that were active at the end of the previous period
        previous_active_count = sum(
            1 for project in projects_list 
            if project_was_active_at(project, previous_end)
        )
        
        # Calculate percentage change (trend)
        # Positive rate = active projects increasing (could be good - more work)
        # Negative rate = active projects reducing (could be good - completing projects)
        rate = 0
        if previous_active_count > 0:
            rate = round(((current_active_count - previous_active_count) / previous_active_count) * 100, 1)
        elif current_active_count > 0:
            # If previous was 0 but current has active projects, it's a 100% increase
            rate = 100.0
        # If both are 0, rate stays 0 (no change)
    else:
        # Legacy behavior: calculate percentage of total projects that are active
        rate = round((current_active_count / total_count) * 100, 1) if total_count > 0 else 0

    return {
        "value": current_active_count,
        "rate": rate,
    }

