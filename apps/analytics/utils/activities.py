"""Utility functions for activity logging and retrieval"""
from apps.analytics.models import Activity
from apps.users.models import User
from apps.projects.models import Project
from django.utils import timezone


def log_activity(user, activity_type, description, project=None, metadata=None):
    """
    Log a user activity.
    
    Args:
        user: User instance
        activity_type: One of 'project_created', 'project_updated', 'user_added_to_project', 'user_logged_in'
        description: Human-readable description of the activity
        project: Optional Project instance
        metadata: Optional dict with additional activity data
    """
    try:
        Activity.objects.create(
            user=user,
            activity_type=activity_type,
            project=project,
            description=description,
            metadata=metadata or {}
        )
    except Exception as e:
        print(f"Error logging activity: {str(e)}")
        import traceback
        print(traceback.format_exc())


def log_project_created(user, project):
    """Log when a project is created"""
    log_activity(
        user=user,
        activity_type='project_created',
        description=f"Created project {project.name}",
        project=project,
        metadata={
            'project_id': str(project.uuid),
            'project_name': project.name
        }
    )


def log_project_updated(user, project):
    """Log when a project is updated"""
    log_activity(
        user=user,
        activity_type='project_updated',
        description=f"Updated project {project.name}",
        project=project,
        metadata={
            'project_id': str(project.uuid),
            'project_name': project.name
        }
    )


def log_user_added_to_project(user, project, added_user=None):
    """Log when a user is added to a project"""
    if added_user:
        description = f"Added to project {project.name}"
        target_user = added_user
    else:
        description = f"Added to project {project.name}"
        target_user = user
    
    log_activity(
        user=target_user,
        activity_type='user_added_to_project',
        description=description,
        project=project,
        metadata={
            'project_id': str(project.uuid),
            'project_name': project.name,
            'added_by': user.email if user != target_user else None
        }
    )


def log_user_login(user):
    """Log when a user logs in"""
    log_activity(
        user=user,
        activity_type='user_logged_in',
        description="Logged in",
        project=None,
        metadata={}
    )


def get_recent_activities(user, limit=10):
    """
    Get recent activities for a user.
    
    Args:
        user: User instance
        limit: Maximum number of activities to return (default: 10)
    
    Returns:
        List of activity dictionaries formatted for the dashboard
    """
    try:
        # Get activities for projects the user has access to
        from apps.teams.models import TeamMember
        from django.db.models import Q
        
        # Get projects user owns or is a team member of
        user_projects = Project.objects.filter(
            Q(owner=user) | 
            Q(team_members__user=user, team_members__is_active=True)
        ).distinct()
        
        # Get activities for the user or for their projects
        activities = Activity.objects.filter(
            Q(user=user) | Q(project__in=user_projects)
        ).select_related('user', 'project').order_by('-created_at')[:limit]
        
        # Format activities for response
        formatted_activities = []
        for activity in activities:
            # Format timestamp as "YYYY-MM-DD HH:MMam/pm" (matching dashboard format)
            timestamp = activity.created_at
            # Convert to user's timezone if needed, or use UTC
            formatted_time = timestamp.strftime("%Y-%m-%d %I:%M%p").lower()
            
            formatted_activities.append({
                'id': str(activity.uuid),
                'timestamp': formatted_time,
                'description': activity.description,
                'activity_type': activity.activity_type,
                'project_id': str(activity.project.uuid) if activity.project else None,
                'project_name': activity.project.name if activity.project else None,
                'created_at': activity.created_at.isoformat(),
            })
        
        return formatted_activities
    except Exception as e:
        print(f"Error getting recent activities: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return []

