from django.db.models import Q
from apps.projects.models import Project


def get_user_projects(user):
    """Return all projects accessible to the given user."""
    try:
        return Project.objects.filter(
            Q(owner=user) |
            Q(team_members__user=user, team_members__is_active=True)
        ).distinct()
    except Exception as e:
        print(f"Error getting user projects: {str(e)}")
        return Project.objects.none()

