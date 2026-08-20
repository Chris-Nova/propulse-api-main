from rest_framework.permissions import BasePermission
from apps.teams.models import TeamMember

class TeamPermissions:
    """Utility class for checking team member permissions"""
    
    # Permission constants
    VIEW = 'view'
    COMMENT = 'comment'
    CHAT_WITH_ADMIN = 'chat_with_admin'
    CHAT_WITH_CLIENT = 'chat_with_client'
    CHAT_WITH_COLLABORATOR = 'chat_with_collaborator'
    SEND_INVITE = 'send_invite'
    CREATE_PROJECT = 'create_project'
    EDIT_PROJECT = 'edit_project'
    EDIT_TASKS = 'edit_tasks'
    UPDATE_MILESTONE = 'update_milestone'
    UPDATE_SUBTASKS = 'update_subtasks'
    DELETE_PROJECT = 'delete_project'
    SEE_CLIENT_DETAILS = 'see_client_details'

    # Static project permissions for each role
    PROJECT_PERMISSIONS = {
        "client": {
            "can_chat_with_collaborator": False,
            "can_view_client_details": True,
            "can_chat_with_client": False,
            "can_update_milestone": False,
            "can_update_subtasks": False,
            "can_send_invite": False,
            "can_comment": True,
            "can_delete": False,
            "can_edit": False,
            "can_view": True,
        },
        "collaborator": {
            "can_chat_with_collaborator": True,
            "can_view_client_details": False,
            "can_chat_with_client": False,
            "can_update_milestone": False,
            "can_update_subtasks": False,
            "can_send_invite": False,
            "can_comment": True,
            "can_delete": False,
            "can_edit": False,
            "can_view": True,
        },
        "admin": {
            "can_chat_with_collaborator": True,
            "can_view_client_details": True,
            "can_chat_with_client": True,
            "can_update_milestone": True,
            "can_update_subtasks": True,
            "can_send_invite": True,
            "can_comment": True,
            "can_delete": True,
            "can_edit": True,
            "can_view": True,
        },
        "owner": {
            "can_chat_with_collaborator": True,
            "can_view_client_details": True,
            "can_chat_with_client": True,
            "can_update_milestone": True,
            "can_update_subtasks": True,
            "can_send_invite": True,
            "can_comment": True,
            "can_delete": True,
            "can_edit": True,
            "can_view": True,
        }
    }

    @staticmethod
    def get_permissions_for_role(role):
        """Get permissions object for a specific role"""
        return TeamPermissions.PROJECT_PERMISSIONS.get(role, {})
    
    @staticmethod
    def get_member_for_project(user, project):
        """Get team member instance for user in a specific project"""
        try:
            return TeamMember.objects.get(user=user, project=project, is_active=True)
        except TeamMember.DoesNotExist:
            return None

    @staticmethod
    def user_can_access_project(user, project):
        """Check if user has access to a project (either as owner or team member)"""
        if project.owner == user:
            return True
        return TeamMember.objects.filter(user=user, project=project, is_active=True).exists()

    @staticmethod
    def user_has_permission(user, project, permission):
        """Check if user has a specific permission in a project"""
        # Project owner has all permissions
        if project.owner == user:
            return True
            
        member = TeamPermissions.get_member_for_project(user, project)
        if member:
            return member.has_permission(permission)
        return False

    @staticmethod
    def can_users_chat(user1, project, user2):
        """Check if two users can chat within a project context"""
        member1 = TeamPermissions.get_member_for_project(user1, project)
        member2 = TeamPermissions.get_member_for_project(user2, project)
        
        if not member1 or not member2:
            return False
            
        return member1.can_chat_with(member2)

    @staticmethod
    def get_user_role_in_project(user, project):
        """Get user's role in a project"""
        if project.owner == user:
            return 'owner'
        
        member = TeamPermissions.get_member_for_project(user, project)
        if member:
            return member.role
        return None

    @staticmethod
    def get_user_permissions_in_project(user, project):
        """Get all permissions a user has in a project"""
        if project.owner == user:
            # Owner has all permissions
            return [
                TeamPermissions.VIEW, TeamPermissions.COMMENT, 
                TeamPermissions.CHAT_WITH_CLIENT, TeamPermissions.CHAT_WITH_COLLABORATOR,
                TeamPermissions.SEND_INVITE, TeamPermissions.CREATE_PROJECT,
                TeamPermissions.EDIT_PROJECT, TeamPermissions.EDIT_TASKS,
                TeamPermissions.UPDATE_MILESTONE, TeamPermissions.UPDATE_SUBTASKS,
                TeamPermissions.DELETE_PROJECT, TeamPermissions.SEE_CLIENT_DETAILS
            ]
        
        member = TeamPermissions.get_member_for_project(user, project)
        if not member:
            return []
            
        all_permissions = [
            TeamPermissions.VIEW, TeamPermissions.COMMENT, 
            TeamPermissions.CHAT_WITH_ADMIN, TeamPermissions.CHAT_WITH_CLIENT, 
            TeamPermissions.CHAT_WITH_COLLABORATOR, TeamPermissions.SEND_INVITE,
            TeamPermissions.CREATE_PROJECT, TeamPermissions.EDIT_PROJECT,
            TeamPermissions.EDIT_TASKS, TeamPermissions.UPDATE_MILESTONE,
            TeamPermissions.UPDATE_SUBTASKS, TeamPermissions.DELETE_PROJECT,
            TeamPermissions.SEE_CLIENT_DETAILS
        ]
        
        return [perm for perm in all_permissions if member.has_permission(perm)]

class IsProjectOwnerOrTeamMember(BasePermission):
    """Permission class to check if user is project owner or team member"""
    
    def has_object_permission(self, request, view, obj):
        user = request.user
        project = obj
        return TeamPermissions.user_can_access_project(user, project)


class HasProjectPermission(BasePermission):
    """Permission class to check specific permissions on a project"""
    
    def __init__(self, permission):
        self.permission = permission
        super().__init__()
    
    def has_object_permission(self, request, view, obj):
        user = request.user
        project = obj
        return TeamPermissions.user_has_permission(user, project, self.permission)


class CanSendInvite(HasProjectPermission):
    """Permission class for sending invites"""
    def __init__(self):
        super().__init__(TeamPermissions.SEND_INVITE)


class CanEditProject(HasProjectPermission):
    """Permission class for editing projects"""
    def __init__(self):
        super().__init__(TeamPermissions.EDIT_PROJECT)


class CanEditTasks(HasProjectPermission):
    """Permission class for editing tasks"""
    def __init__(self):
        super().__init__(TeamPermissions.EDIT_TASKS)


class CanUpdateMilestone(HasProjectPermission):
    """Permission class for updating milestones"""
    def __init__(self):
        super().__init__(TeamPermissions.UPDATE_MILESTONE)


class CanDeleteProject(HasProjectPermission):
    """Permission class for deleting projects"""
    def __init__(self):
        super().__init__(TeamPermissions.DELETE_PROJECT)
