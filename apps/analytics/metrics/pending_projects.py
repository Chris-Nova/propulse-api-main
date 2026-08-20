from typing import Dict, Optional


def compute(projects, milestones) -> Dict[str, Optional[float]]:
    """Return VALUE_RATE_ENTITY for pending projects."""
    total_count = projects.count()

    milestones_by_project = {}
    for milestone in milestones:
        milestones_by_project.setdefault(milestone["project"].uuid, []).append(milestone)

    def project_is_pending(project):
        """A project is pending if it has no milestones or all milestones are not started."""
        project_milestones = milestones_by_project.get(project.uuid, [])
        
        # If no milestones, check status
        if not project_milestones:
            status = (project.status or '').lower() if getattr(project, 'status', None) else ''
            if status == 'pending':
                return True
            # If no status and no milestones, consider it pending
            if not status:
                return True
            return False
        
        # If has milestones, check if any are started (assigned or have subtasks)
        has_started = False
        for milestone in project_milestones:
            # Check if milestone has been assigned or has any subtasks
            if milestone.get("assigned_at") or milestone.get("raw", {}).get("subtasks"):
                has_started = True
                break
        
        # If no milestones have started, project is pending
        return not has_started

    pending_count = sum(1 for project in projects if project_is_pending(project))
    rate = round((pending_count / total_count) * 100, 1) if total_count > 0 else 0

    return {
        "value": pending_count,
        "rate": rate,
    }


