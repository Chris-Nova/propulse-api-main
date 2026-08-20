from typing import Dict, Optional
from apps.teams.models import TeamMember
from apps.projects.models import Project
from django.db.models import Q


def compute(user) -> Dict[str, int]:
    """Return unique team members count for all user's projects (excluding the user themselves)."""
    try:
        from apps.users.models import User
        
        # Get all projects where user is owner or team member
        owned_projects = Project.objects.filter(owner=user)
        member_projects = Project.objects.filter(
            team_members__user=user, 
            team_members__is_active=True
        )
        all_projects = (owned_projects | member_projects).distinct()
        
        # Get all unique active team members from these projects (excluding the logged-in user)
        team_member_user_ids = TeamMember.objects.filter(
            project__in=all_projects,
            is_active=True
        ).exclude(user=user).values_list('user_id', flat=True).distinct()
        
        # For clients: also get project owners from their projects (excluding the logged-in user)
        client_projects = TeamMember.objects.filter(
            user=user,
            project__in=all_projects,
            role='client',
            is_active=True
        ).values_list('project', flat=True)
        
        owner_user_ids = []
        if client_projects:
            # Get unique project owners from projects where user is a client (excluding the logged-in user)
            owner_user_ids = list(User.objects.filter(
                projects_owned__in=client_projects
            ).exclude(id=user.id).values_list('id', flat=True).distinct())
        
        # Combine and get unique count (avoiding double-counting)
        all_unique_user_ids = set(list(team_member_user_ids) + owner_user_ids)
        unique_member_count = len(all_unique_user_ids)
        
        return {
            "value": unique_member_count,
        }
    except Exception as e:
        print(f"Error computing team members: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return {
            "value": 0,
        }

