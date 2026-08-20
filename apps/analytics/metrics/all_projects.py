from typing import Dict, Optional
from ..utils.milestones import get_milestone_completion_percentage


def compute(projects, milestones) -> Dict[str, Optional[float]]:
    """Return all projects metric with completed/incomplete counts and average completion percentage."""
    # Convert to list to ensure we can iterate multiple times
    projects_list = list(projects)
    total_count = len(projects_list)
    
    if total_count == 0:
        return {
            "total": 0,
            "completed": 0,
            "incomplete": 0,
            "completion_percentage": 0.0,
            "incomplete_percentage": 0.0,
            "average_completion_percentage": 0.0,
        }

    milestones_by_project = {}
    for milestone in milestones:
        milestones_by_project.setdefault(milestone["project"].uuid, []).append(milestone)

    def project_is_completed(project):
        """Check if project is completed."""
        project_milestones = milestones_by_project.get(project.uuid, [])
        
        # If project has milestones, check if all are completed
        if project_milestones:
            return all(milestone["is_completed"] for milestone in project_milestones)
        
        # If no milestones, check status
        status = (project.status or '').lower() if getattr(project, 'status', None) else ''
        if status in {'completed', 'archived', 'closed', 'done'}:
            return True
        
        # Default to incomplete if no status and no milestones
        return False

    def get_project_completion_percentage(project):
        """Calculate completion percentage for a single project."""
        project_milestones = milestones_by_project.get(project.uuid, [])
        
        # If project has milestones, calculate average completion of all milestones
        if project_milestones:
            milestone_percentages = []
            for milestone in project_milestones:
                # Use the milestone completion percentage function
                milestone_pct = get_milestone_completion_percentage(milestone["raw"])
                milestone_percentages.append(milestone_pct)
            
            # Average all milestone completion percentages
            if milestone_percentages:
                return sum(milestone_percentages) / len(milestone_percentages)
            else:
                return 0.0
        
        # If no milestones, check status
        status = (project.status or '').lower() if getattr(project, 'status', None) else ''
        if status in {'completed', 'archived', 'closed', 'done'}:
            return 100.0
        
        # Default to 0% if no status and no milestones
        return 0.0

    # Calculate completed/incomplete counts (original logic)
    completed_count = sum(1 for project in projects_list if project_is_completed(project))
    incomplete_count = total_count - completed_count
    
    completion_percentage = round((completed_count / total_count) * 100, 1) if total_count > 0 else 0
    incomplete_percentage = round((incomplete_count / total_count) * 100, 1) if total_count > 0 else 0

    # Calculate completion percentage for each project (for average)
    project_completion_percentages = [
        get_project_completion_percentage(project) 
        for project in projects_list
    ]
    
    # Calculate average completion percentage across all projects
    average_completion_percentage = (
        round(sum(project_completion_percentages) / len(project_completion_percentages), 1)
        if project_completion_percentages else 0.0
    )

    return {
        "total": total_count,
        "completed": completed_count,
        "incomplete": incomplete_count,
        "completion_percentage": completion_percentage,
        "incomplete_percentage": incomplete_percentage,
        "average_completion_percentage": average_completion_percentage,
    }

