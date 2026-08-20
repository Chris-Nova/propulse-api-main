from typing import Iterable, List, Dict, Any
from .time import parse_datetime


def is_milestone_completed(milestone: Dict[str, Any]) -> bool:
    """Check if milestone is completed based on subtasks."""
    if milestone.get('is_completed'):
        return True

    subtasks = milestone.get('subtasks', [])
    if not subtasks:
        return False

    completed_subtasks = [subtask for subtask in subtasks if subtask.get('status') == 'completed']
    return len(completed_subtasks) == len(subtasks)


def get_milestone_completion_percentage(milestone: Dict[str, Any]) -> float:
    """Get milestone completion percentage based on subtasks."""
    subtasks = milestone.get('subtasks', [])
    if not subtasks:
        return 100.0 if milestone.get('is_completed') else 0.0

    completed_subtasks = [subtask for subtask in subtasks if subtask.get('status') == 'completed']
    return (len(completed_subtasks) / len(subtasks)) * 100


def normalize_milestone(project, milestone: Dict[str, Any]) -> Dict[str, Any]:
    """Enrich milestone JSON with parsed datetime helpers.
    
    Falls back to start_date/end_date when timestamp fields don't exist.
    Uses project.created_at and project.updated_at as additional fallbacks.
    """
    # Try to parse timestamp fields (may be None if they don't exist)
    assigned_at = parse_datetime(milestone.get('assigned_at'))
    completed_at = parse_datetime(milestone.get('completed_at'))
    created_at = parse_datetime(milestone.get('created_at'))
    
    # Fallback 1: Use start_date as created_at if timestamp not available
    if not created_at and milestone.get('start_date'):
        created_at = parse_datetime(milestone.get('start_date'))
    
    # Fallback 2: Use project.created_at if still None
    if not created_at and hasattr(project, 'created_at'):
        created_at = project.created_at
    
    # Fallback 3: Use assigned_at or created_at if available
    if not assigned_at:
        assigned_at = created_at
    
    # Fallback 4: For completed milestones without completed_at, use end_date or project.updated_at
    if milestone.get('is_completed') and not completed_at:
        # Try end_date first
        if milestone.get('end_date'):
            completed_at = parse_datetime(milestone.get('end_date'))
        # Then try project.updated_at
        elif hasattr(project, 'updated_at'):
            completed_at = project.updated_at
        # Last resort: use created_at
        else:
            completed_at = created_at

    return {
        "project": project,
        "raw": milestone,
        "assigned_at": assigned_at,
        "completed_at": completed_at,
        "created_at": created_at,
        "assigned_to": str(milestone.get('assigned_to')) if milestone.get('assigned_to') else None,
        "is_completed": is_milestone_completed(milestone),
    }


def collect_project_milestones(projects: Iterable) -> List[Dict[str, Any]]:
    """Return normalized milestone records for projects."""
    milestones = []
    for project in projects:
        for milestone in project.milestones:
            milestones.append(normalize_milestone(project, milestone))
    return milestones