from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.db import transaction
from django.conf import settings
from ..models import TeamInvite, TeamMember
from apps.projects.models import Project
from apps.common.response_builder import ResponseBuilder
from apps.common.email_utils import send_team_invite_email
from apps.billing.utils import check_admin_user_quota, increment_admin_user_usage
from .serializers import FetchInviteSerializer
from apps.common.permissions import  TeamPermissions
from apps.analytics.utils.activities import log_user_added_to_project
import logging
import traceback

logger = logging.getLogger(__name__)

User = get_user_model()


class TeamService:
    
    @staticmethod
    def send_team_invite(data, request):
        """
        Send team invitation to a user by email.
        """
        try:
            project_id = data.get('project')
            email = data.get('email')
            role = data.get('role', 'client')
            
            logger.info(f"Send team invite request - email: {email}, project_id: {project_id}, role: {role}, user: {request.user.email}")
            
            if not project_id or not email:
                logger.warning(f"Validation error - missing project_id or email. project_id: {project_id}, email: {email}")
                return ResponseBuilder.error('validation', 'Project ID and email are required')
            
            project = get_object_or_404(Project, uuid=project_id)

            # Check permission to send invites
            if not TeamPermissions.user_has_permission(request.user, project, TeamPermissions.SEND_INVITE):
                logger.warning(f"Permission denied - user {request.user.email} cannot send invites for project {project.uuid}")
                return ResponseBuilder.error("permission_denied", "You do not have permission to send invites for this project")
            
            # Check if user already exists in the system
            user_exists = User.objects.filter(email=email).exists()
            
            # Check if invitation already exists and is pending (not expired)
            existing_invite = TeamInvite.objects.filter(
                email=email,
                project=project,
                status='pending'
            ).first()
            
            if existing_invite:
                # Mark as expired if needed
                existing_invite.mark_as_expired()
                
                if existing_invite.status == 'pending' and not existing_invite.is_expired():
                    # Return error - invitation already pending
                    logger.info(f"Invite already pending for {email} in project {project.uuid}")
                    return ResponseBuilder.error('invite_already_pending', {
                        'message': f'An invitation is already pending for {email}',
                        'invite_id': str(existing_invite.uuid)
                    })
            
            # Check admin user quota if inviting as admin
            if role == 'admin':
                # Check if this user is already an admin in another project (don't count again)
                company_projects = Project.objects.filter(company=project.company)
                existing_admin_count = TeamMember.objects.filter(
                    user__email=email,
                    project__in=company_projects.exclude(uuid=project.uuid),
                    role='admin',
                    is_active=True
                ).count()
                
                # Only check quota if this is a new admin (not already admin in other projects)
                if existing_admin_count == 0:
                    can_add, quota_error = check_admin_user_quota(request.user)
                    if not can_add:
                        logger.warning(f"Quota exceeded for user {request.user.email}")
                        return ResponseBuilder.error('quota_exceeded', {
                            'message': quota_error or 'Admin user limit reached. Please upgrade your plan.',
                            'upgrade_url': '/subscription/plans'
                        })
            
            # Create new invite
            invite = TeamInvite.objects.create(
                email=email,
                project=project,
                inviter=request.user,
                role=role
            )
            logger.info(f"Created invite {invite.uuid} for {email} in project {project.uuid}")
            
            # Send invitation email
            inviter_email = request.user.email  # Use email instead of name
            company_name = project.company.company_name if project.company else "ProPulse"
            
            # Get frontend URL from request header, fallback to default
            frontend_url = request.META.get('HTTP_FRONTEND_APP_URL', 'https://getpropulse.app')
            accept_url = f"{frontend_url}/teams/accept-invite/{invite.uuid}"
            
            # Send email based on whether user exists or not
            try:
                logger.info(f"Sending invite email to {email}, user_exists: {user_exists}")
                send_team_invite_email(
                    email=email,
                    inviter_name=inviter_email,  # Pass email as inviter identifier
                    project_name=project.name,
                    company_name=company_name,
                    accept_url=accept_url,
                    user_exists=user_exists,
                    role=role
                )
                logger.info(f"Successfully sent invite email to {email}")
            except Exception as email_error:
                logger.error(f"Error sending invite email to {email}: {str(email_error)}")
                logger.error(f"Email error traceback:\n{traceback.format_exc()}")
                # Still return success since invite was created, but log the email error
                return ResponseBuilder.error('email_send_failed', {
                    'message': 'Invitation created but email failed to send',
                    'error': str(email_error)
                })
            
            return ResponseBuilder.success('team_invite_sent', {
                'user_exists': user_exists,
                'invite_id': invite.uuid,
                'message': 'Invitation sent successfully'
            })
            
        except Exception as e:
            logger.error(f"Error in send_team_invite: {str(e)}")
            logger.error(f"Traceback:\n{traceback.format_exc()}")
            logger.error(f"Request data: {data}, User: {request.user.email if request.user.is_authenticated else 'Anonymous'}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def accept_team_invite(data, request):
        """
        Accept a team invitation.
        """
        try:
            invite_id = data.get('invite_id')
            if not invite_id:
                return ResponseBuilder.error('validation', 'Invite ID is required')
            
            invite = get_object_or_404(TeamInvite, uuid=invite_id)
            
            # Mark as expired if needed
            invite.mark_as_expired()
            
            # CRITICAL: Check if logged-in user's email matches the invited email
            if request.user.email != invite.email:
                return ResponseBuilder.error('validation', 
                    f'This invitation is for {invite.email}. Please log in with that email address to accept this invite.')
            
            if not invite.can_accept():
                if invite.is_expired() or invite.status == 'expired':
                    return ResponseBuilder.error('invite_expired')
                elif invite.status == 'accepted':
                    return ResponseBuilder.error('invite_already_accepted')
                elif invite.status == 'cancelled':
                    return ResponseBuilder.error('validation', 'This invitation has been revoked')
                else:
                    return ResponseBuilder.error('validation', 'Invitation cannot be accepted')
            
            # Check if user is already a team member
            if TeamMember.objects.filter(user=request.user, project=invite.project, is_active=True).exists():
                return ResponseBuilder.error('validation', 'You are already a member of this project')
            
            # Check admin user quota if accepting as admin
            from apps.projects.models import Project
            company_projects = Project.objects.filter(company=invite.project.company)
            
            if invite.role == 'admin':
                # Check if this user is already an admin in another project (don't count again)
                existing_admin_count = TeamMember.objects.filter(
                    user=request.user,
                    project__in=company_projects.exclude(uuid=invite.project.uuid),
                    role='admin',
                    is_active=True
                ).count()
                
                # Only check quota if this is a new admin (not already admin in other projects)
                if existing_admin_count == 0:
                    # Check quota for the project owner (inviter), not the user accepting
                    can_add, quota_error = check_admin_user_quota(invite.inviter)
                    if not can_add:
                        return ResponseBuilder.error('quota_exceeded', {
                            'message': quota_error or 'Admin user limit reached for this project. Please contact the project owner.',
                            'upgrade_url': '/subscription/plans'
                        })
            
            with transaction.atomic():
                # Accept the invitation
                invite.accept(request.user)
                
                # Create team membership
                team_member = TeamMember.objects.create(
                    user=request.user,
                    project=invite.project,
                    role=invite.role
                )
                
                # Increment admin user usage if this is a new admin
                if invite.role == 'admin':
                    existing_admin_count = TeamMember.objects.filter(
                        user=request.user,
                        project__in=company_projects.exclude(uuid=invite.project.uuid),
                        role='admin',
                        is_active=True
                    ).count()
                    
                    # Only increment if this is a new admin (not already admin in other projects)
                    if existing_admin_count == 0:
                        success, error = increment_admin_user_usage(invite.inviter)
                        if not success:
                            print(f"Warning: Failed to increment admin user usage: {error}")
            
            # Log activity
            log_user_added_to_project(invite.inviter, invite.project, request.user)
            
            return ResponseBuilder.success('team_invite_accepted', {
                'project_id': invite.project.uuid,
                'project_name': invite.project.name
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def get_user_invites(request):
        """
        Get all team invitations for a user (pending, accepted, expired, etc).
        Filters out invites that should be deleted (7 days after expiry/acceptance).
        Prioritizes pending invites.
        """
        try:
            from django.utils import timezone
            from datetime import timedelta
            
            user = request.user
            email = request.user.email
            now = timezone.now()
            
            # Get invites where user is the recipient (received invites)
            received_invites = TeamInvite.objects.filter(
                email=email
            ).select_related('project', 'inviter')
            
            # Get invites where user is the inviter (sent invites)
            sent_invites = TeamInvite.objects.filter(
                inviter=user
            ).select_related('project', 'inviter')
            
            # Combine both querysets
            all_invites = (received_invites | sent_invites).distinct()
            
            # Mark expired invites
            for invite in all_invites:
                invite.mark_as_expired()
            
            # Filter out invites that should be deleted
            valid_invites = []
            for invite in all_invites:
                if not invite.should_be_deleted():
                    valid_invites.append(invite)
            
            # Sort: pending first, then by created_at descending
            pending_invites = [inv for inv in valid_invites if inv.status == 'pending']
            other_invites = [inv for inv in valid_invites if inv.status != 'pending']
            
            sorted_invites = sorted(pending_invites, key=lambda x: x.created_at, reverse=True) + \
                           sorted(other_invites, key=lambda x: x.created_at, reverse=True)
            
            invites_data = []
            for invite in sorted_invites:
                # Determine if this is a sent or received invite
                is_sent_invite = invite.inviter == user

                invite_data = {
                    'id': invite.uuid,
                    'email': invite.email,
                    'project_id': invite.project.uuid,
                    'project_name': invite.project.name,
                    'role': invite.role,
                    'status': invite.status,
                    'inviter_name': f"{invite.inviter.first_name} {invite.inviter.last_name}",
                    'inviter_email': invite.inviter.email,
                    'created_at': invite.created_at,
                    'expires_at': invite.expires_at,
                    'accepted_at': invite.accepted_at,
                    'invite_type': 'sent' if is_sent_invite else 'received'
                }
                invites_data.append(invite_data)
            
            return ResponseBuilder.success('team_invites_retrieved', {
                'invites': invites_data,
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def get_team_members(project_uuid, request):
        """
        Get all team members for a project.
        """
        try:
            # First get the project using the UUID
            project = get_object_or_404(Project, uuid=project_uuid)
            
            # Then filter team members using the project object
            members = TeamMember.objects.filter(
                project=project,
                is_active=True
            ).select_related('user')
            
            members_data = [
                {
                    'id': str(member.uuid),
                    'user_id': str(member.user.uuid),
                    'user_email': member.user.email,
                    'user_name': f"{member.user.first_name} {member.user.last_name}".strip() or member.user.email,
                    'project_name': member.project.name,
                    'project_uuid': str(member.project.uuid),
                    'role': member.role,
                    'joined_at': member.joined_at,
                    'is_owner': member.project.owner == request.user
                }
                for member in members
            ]
            
            return ResponseBuilder.success('team_members_retrieved', {
                'members': members_data,
                'count': members.count()
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def remove_team_member(member_id, request):
        """
        Remove a team member from a project (only project owner can do this).
        """
        try:
            project_id = request.query_params.get('project_id')
            if not project_id:
                return ResponseBuilder.error('validation', 'Project ID is required')
            
            project = get_object_or_404(Project, uuid=project_id)
            
            # Check if the user removing is the project owner
            if project.owner != request.user:
                return ResponseBuilder.error('permission_denied', 'Only project owners can remove team members')
            
            # Deactivate team membership
            team_member = get_object_or_404(TeamMember, project=project, user_id=member_id)
            team_member.is_active = False
            team_member.save()
            
            return ResponseBuilder.success('team_member_removed')
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))

    @staticmethod
    def fetch_invite_details(invite_id):
        """
        Fetch invite details by invite ID
        """
        try:
            invite = TeamInvite.objects.get(uuid=invite_id)
            serializer = FetchInviteSerializer(invite)
            
            return ResponseBuilder.success('invite_details_fetched', serializer.data)
            
        except TeamInvite.DoesNotExist:
            return ResponseBuilder.error('invite_not_found')
        except Exception as e:
            return ResponseBuilder.error('fetch_invite_failed')

    @staticmethod
    def get_all_team_members(request):
        """
        Get all unique team members across all projects for the authenticated user.
        Returns unique users (deduplicated) - one entry per user, not per project.
        For clients: includes project owners so they can chat with them.
        """
        try:
            user = request.user
            
            # Get projects where user is owner or team member
            owned_projects = Project.objects.filter(owner=user)
            member_projects = Project.objects.filter(team_members__user=user, team_members__is_active=True)
            all_projects = (owned_projects | member_projects).distinct()
            
            # Get all unique users from team members in these projects (excluding logged-in user)
            unique_users = User.objects.filter(
                team_memberships__project__in=all_projects,
                team_memberships__is_active=True
            ).exclude(id=user.id).distinct()
            
            # Build members data - one entry per unique user
            members_data = []
            seen_user_ids = set()
            
            for unique_user in unique_users:
                if str(unique_user.uuid) in seen_user_ids:
                    continue
                seen_user_ids.add(str(unique_user.uuid))
                
                # Get the most recent team membership for this user (for role/joined_at)
                most_recent_membership = TeamMember.objects.filter(
                    user=unique_user,
                    project__in=all_projects,
                    is_active=True
                ).select_related('project').order_by('-joined_at').first()
                
                if most_recent_membership:
                    # Determine who invited this member (if they came via a TeamInvite)
                    invited_by_id = None
                    invited_by_email = None

                    invite = TeamInvite.objects.filter(
                        invited_user=unique_user,
                        project=most_recent_membership.project,
                        status='accepted',
                    ).select_related('inviter').order_by('-accepted_at', '-created_at').first()

                    if invite and invite.inviter:
                        invited_by_id = str(invite.inviter.uuid)
                        invited_by_email = invite.inviter.email

                    members_data.append({
                        'id': str(most_recent_membership.uuid),
                        'user_id': str(unique_user.uuid),
                        'user_email': unique_user.email,
                        'user_name': f"{unique_user.first_name} {unique_user.last_name}".strip() or unique_user.email,
                        'project_name': most_recent_membership.project.name,
                        'project_uuid': str(most_recent_membership.project.uuid),
                        'role': most_recent_membership.role,
                        'joined_at': most_recent_membership.joined_at,
                        # is_owner means: does the *current* user own this member's project?
                        'is_owner': most_recent_membership.project.owner == user,
                        'invited_by_id': invited_by_id,
                        'invited_by_email': invited_by_email,
                    })
            
            # Check if user is a client in any project
            user_is_client = TeamMember.objects.filter(
                user=user,
                project__in=all_projects,
                role='client',
                is_active=True
            ).exists()
            
            if user_is_client:
                # Get all project owners from projects where user is a client
                project_owners = User.objects.filter(
                    projects_owned__in=all_projects
                ).exclude(id=user.id).distinct()
                
                for owner in project_owners:
                    if str(owner.uuid) in seen_user_ids:
                        continue
                    seen_user_ids.add(str(owner.uuid))
                    
                    # Get one of their projects where the logged-in user is a client
                    owner_project = Project.objects.filter(
                        owner=owner,
                        team_members__user=user,
                        team_members__role='client',
                        team_members__is_active=True
                    ).first()
                    
                    if owner_project:
                        # Create a virtual team member entry for the owner
                        members_data.append({
                            'id': str(owner.uuid),  # Use owner UUID as ID since there's no TeamMember record
                            'user_id': str(owner.uuid),
                            'user_email': owner.email,
                            'user_name': f"{owner.first_name} {owner.last_name}".strip() or owner.email,
                            'project_name': owner_project.name,
                            'project_uuid': str(owner_project.uuid),
                            'role': 'admin',  # Project owners are admins
                            'joined_at': owner_project.created_at,  # Use project creation date
                            'is_owner': True
                        })
            
            return ResponseBuilder.success('team_members_retrieved', {
                'members': members_data,
                'count': len(members_data)
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))

    @staticmethod
    def get_team_member(member_id, request):
        """
        Get a single team member by member ID.
        """
        try:
            from django.shortcuts import get_object_or_404
            
            # Get the team member
            try:
                team_member = TeamMember.objects.get(uuid=member_id, is_active=True)
            except TeamMember.DoesNotExist:
                return ResponseBuilder.error("not_found", "Team member not found")
            
            # Check if user has access to this member's project
            user = request.user
            if team_member.project.owner != user and not TeamMember.objects.filter(
                user=user, project=team_member.project, is_active=True
            ).exists():
                return ResponseBuilder.error('permission_denied', 'You do not have access to this team member')
            
            member_data = {
                'id': str(team_member.uuid),
                'user_id': str(team_member.user.uuid),
                'user_email': team_member.user.email,
                'user_name': f"{team_member.user.first_name} {team_member.user.last_name}".strip() or team_member.user.email,
                'project_name': team_member.project.name,
                'project_uuid': str(team_member.project.uuid),
                'role': team_member.role,
                'joined_at': team_member.joined_at,
                'is_owner': team_member.project.owner == user
            }
            
            return ResponseBuilder.success('team_member_retrieved', member_data)
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))

    @staticmethod
    def update_team_member(member_id, data, request):
        """
        Update a team member (e.g., change role).
        """
        try:
            from django.shortcuts import get_object_or_404
            
            # Get the team member
            try:
                team_member = TeamMember.objects.get(uuid=member_id, is_active=True)
            except TeamMember.DoesNotExist:
                return ResponseBuilder.error("not_found", "Team member not found")
            
            # Check if user has permission to update this member
            user = request.user
            if team_member.project.owner != user:
                return ResponseBuilder.error('permission_denied', 'Only project owners can update team members')
            
            # Update role if provided
            if 'role' in data:
                if data['role'] not in ['admin', 'collaborator', 'client']:
                    return ResponseBuilder.error('validation_error', 'Invalid role. Must be admin, collaborator, or client')
                team_member.role = data['role']
                team_member.save()
            
            member_data = {
                'id': str(team_member.uuid),
                'user_id': str(team_member.user.uuid),
                'user_email': team_member.user.email,
                'user_name': f"{team_member.user.first_name} {team_member.user.last_name}".strip() or team_member.user.email,
                'project_name': team_member.project.name,
                'project_uuid': str(team_member.project.uuid),
                'role': team_member.role,
                'joined_at': team_member.joined_at,
                'is_owner': team_member.project.owner == user
            }
            
            return ResponseBuilder.success('team_member_updated', member_data)
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))

    @staticmethod
    def delete_team_member(member_id, request):
        """
        Remove a team member from the project (using member UUID).
        """
        try:
            from django.shortcuts import get_object_or_404
            
            # Get the team member
            try:
                team_member = TeamMember.objects.get(uuid=member_id, is_active=True)
            except TeamMember.DoesNotExist:
                return ResponseBuilder.error("not_found", "Team member not found")
            
            # Check if user has permission to remove this member
            user = request.user
            if team_member.project.owner != user:
                return ResponseBuilder.error('permission_denied', 'Only project owners can remove team members')
            
            # Soft delete (set is_active to False)
            team_member.is_active = False
            team_member.save()
            
            return ResponseBuilder.success('team_member_removed', {
                'message': f'{team_member.user.email} has been removed from {team_member.project.name}'
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def remove_member_from_project(project_uuid, user_id, request):
        """
        Remove a user from a specific project.
        This is project-specific - removing from Project A doesn't affect Project B.
        """
        try:
            # Get the project
            project = get_object_or_404(Project, uuid=project_uuid)
            
            # Check permission
            if project.owner != request.user:
                return ResponseBuilder.error('permission_denied', 'Only project owners can remove team members')
            
            # Get the user to remove
            from apps.users.models import User
            try:
                user_to_remove = User.objects.get(uuid=user_id)
            except User.DoesNotExist:
                return ResponseBuilder.error('not_found', 'User not found')
            
            # Don't allow removing the project owner
            if user_to_remove == project.owner:
                return ResponseBuilder.error('validation', 'Cannot remove project owner from the project')
            
            # Get the team member
            try:
                team_member = TeamMember.objects.get(
                    user=user_to_remove,
                    project=project,
                    is_active=True
                )
            except TeamMember.DoesNotExist:
                return ResponseBuilder.error('not_found', 'User is not a member of this project')
            
            # Soft delete (set is_active to False)
            team_member.is_active = False
            team_member.save()
            
            return ResponseBuilder.success('team_member_removed', {
                'message': f'{user_to_remove.email} has been removed from {project.name}',
                'user_id': str(user_to_remove.uuid),
                'project_id': str(project.uuid)
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))

    @staticmethod
    def get_user_permissions(project_uuid, request):
        """
        Get user's permissions for a specific project.
        Useful for frontend to determine what actions user can perform.
        """
        try:
            from apps.projects.models import Project
            from apps.common.permissions import TeamPermissions
            
            # Get the project
            try:
                project = Project.objects.get(uuid=project_uuid)
            except Project.DoesNotExist:
                return ResponseBuilder.error("not_found", "Project not found")
            
            user = request.user
            
            # Check if user has access to this project
            if not TeamPermissions.user_can_access_project(user, project):
                return ResponseBuilder.error('permission_denied', 'You do not have access to this project')
            
            # Get user's role and permissions
            role = TeamPermissions.get_user_role_in_project(user, project)
            permissions = TeamPermissions.get_user_permissions_in_project(user, project)
            
            # Get team member info if not owner
            member_info = None
            if role != 'owner':
                member = TeamPermissions.get_member_for_project(user, project)
                if member:
                    member_info = {
                        'id': str(member.uuid),
                        'user_id': str(member.user.uuid),
                        'joined_at': member.joined_at,
                        'is_active': member.is_active
                    }
            
            response_data = {
                'project_uuid': str(project.uuid),
                'project_name': project.name,
                'user_role': role,
                'permissions': permissions,
                'member_info': member_info,
                'is_owner': role == 'owner'
            }
            
            return ResponseBuilder.success('user_permissions_retrieved', response_data)
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def resend_invite(invite_id, request):
        """
        Resend a team invitation.
        Cancels the old invite (if pending or expired) and creates a new one.
        """
        try:
            invite = get_object_or_404(TeamInvite, uuid=invite_id)
            
            # Check permission
            if not TeamPermissions.user_has_permission(request.user, invite.project, TeamPermissions.SEND_INVITE):
                return ResponseBuilder.error("permission_denied", "You do not have permission to resend invites for this project")
            
            # Cancel old invite if pending or expired (to clean up before creating new one)
            if invite.status in ['pending', 'expired']:
                invite.cancel()
            
            # Create new invite with fresh expiry (3 days from now)
            new_invite = TeamInvite.objects.create(
                email=invite.email,
                project=invite.project,
                inviter=request.user,
                role=invite.role
            )
            
            # Send invitation email
            user_exists = User.objects.filter(email=invite.email).exists()
            company_name = invite.project.company.company_name if invite.project.company else "ProPulse"
            frontend_url = request.META.get('HTTP_FRONTEND_APP_URL', 'https://getpropulse.app')
            accept_url = f"{frontend_url}/teams/accept-invite/{new_invite.uuid}"
            
            send_team_invite_email(
                email=invite.email,
                inviter_name=request.user.email,
                project_name=invite.project.name,
                company_name=company_name,
                accept_url=accept_url,
                user_exists=user_exists
            )
            
            return ResponseBuilder.success('team_invite_resent', {
                'invite_id': new_invite.uuid,
                'message': 'Invitation resent successfully'
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def revoke_invite(invite_id, request):
        try:
            invite = get_object_or_404(TeamInvite, uuid=invite_id)
            
            # Check permission
            if not TeamPermissions.user_has_permission(request.user, invite.project, TeamPermissions.SEND_INVITE):
                return ResponseBuilder.error("permission_denied", "You do not have permission to revoke invites for this project")
            
            # Revoke the invite
            if invite.status == 'pending':
                invite.cancel()
                return ResponseBuilder.success('team_invite_revoked', {
                    'message': 'Invitation revoked successfully'
                })
            else:
                return ResponseBuilder.error('validation', 'Can only revoke pending invitations')
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def message_invite_recipient(invite_id, data, request):
        """
        Send a custom message/reminder to the invitation recipient.
        """
        try:
            from apps.common.email_utils import send_invite_reminder_email
            
            invite = get_object_or_404(TeamInvite, uuid=invite_id)
            message = data.get('message', '')
            
            if not message:
                return ResponseBuilder.error('validation', 'Message is required')
            
            # Check permission
            if not TeamPermissions.user_has_permission(request.user, invite.project, TeamPermissions.SEND_INVITE):
                return ResponseBuilder.error("permission_denied", "You do not have permission to message invite recipients")
            
            # Get frontend URL and build accept URL
            frontend_url = request.META.get('HTTP_FRONTEND_APP_URL', 'https://getpropulse.app')
            accept_url = f"{frontend_url}/teams/accept-invite/{invite.uuid}"
            
            send_invite_reminder_email(
                email=invite.email,
                inviter_email=request.user.email,
                project_name=invite.project.name,
                custom_message=message,
                accept_url=accept_url
            )
            
            return ResponseBuilder.success('invite_message_sent', {
                'message': 'Message sent successfully'
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def get_company_members(request):
        try:
            from django.db.models import Q
            
            # Get the company from the user
            if not hasattr(request.user, 'company') or not request.user.company:
                return ResponseBuilder.error('validation', 'User does not belong to a company')
            
            company = request.user.company
            
            # Get optional project_uuid from query parameters
            project_uuid = request.query_params.get('project_uuid')
            
            # Get the project if project_uuid is provided (for exclusion)
            project = None
            if project_uuid:
                try:
                    project = Project.objects.get(uuid=project_uuid, company=company)
                    # Check permission if project is specified
                    if not TeamPermissions.user_has_permission(request.user, project, TeamPermissions.SEND_INVITE):
                        return ResponseBuilder.error("permission_denied", "You do not have permission to view company members for this project")
                except Project.DoesNotExist:
                    return ResponseBuilder.error('not_found', 'Project not found in your company')
            
            # Get all projects in this company
            company_projects = Project.objects.filter(company=company)
            
            # Exclude current project if specified
            if project:
                company_projects = company_projects.exclude(uuid=project.uuid)
            
            # Get all users who are team members of any project in this company
            company_members = User.objects.filter(
                Q(team_memberships__project__in=company_projects, team_memberships__is_active=True) |
                Q(projects_owned__in=company_projects)
            ).distinct()
            
            # Exclude users already in the current project if project is specified
            if project:
                company_members = company_members.exclude(
                    Q(team_memberships__project=project, team_memberships__is_active=True) |
                    Q(projects_owned=project)
                )
            
            # Build response with user info and their roles in other projects
            members_data = []
            for user in company_members:
                # Get all projects this user is in (within the company)
                user_projects = []
                
                # Projects where user is owner
                owned_projects = company_projects.filter(owner=user)
                for p in owned_projects:
                    user_projects.append({
                        'project_id': str(p.uuid),
                        'project_name': p.name,
                        'role': 'owner'
                    })
                
                # Projects where user is team member
                team_memberships = TeamMember.objects.filter(
                    user=user,
                    project__in=company_projects,
                    is_active=True
                )
                
                for membership in team_memberships:
                    user_projects.append({
                        'project_id': str(membership.project.uuid),
                        'project_name': membership.project.name,
                        'role': membership.role
                    })
                
                members_data.append({
                    'user_id': str(user.uuid),
                    'user_email': user.email,
                    'user_name': f"{user.first_name} {user.last_name}".strip() or user.email,
                    'projects': user_projects,
                    'total_projects': len(user_projects)
                })
            
            return ResponseBuilder.success('company_members_retrieved', {
                'members': members_data,
                'count': len(members_data),
                'company_name': company.company_name,
                'excluded_project': str(project.uuid) if project else None
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    @transaction.atomic
    def add_company_member_to_project(project_uuid, data, request):
        try:
            user_id = data.get('user_id')
            role = data.get('role')
            
            if not user_id:
                return ResponseBuilder.error('validation', 'User ID is required')
            
            # Validate role if provided
            if role is not None and role not in ['admin', 'collaborator', 'client']:
                return ResponseBuilder.error('validation', 'Invalid role. Must be admin, collaborator, or client')
            
            # Get the project
            project = get_object_or_404(Project, uuid=project_uuid)
            
            # Check permission
            if not TeamPermissions.user_has_permission(request.user, project, TeamPermissions.SEND_INVITE):
                return ResponseBuilder.error("permission_denied", "You do not have permission to add members to this project")
            
            # Get the user to add
            try:
                user_to_add = User.objects.get(uuid=user_id)
            except User.DoesNotExist:
                return ResponseBuilder.error('not_found', 'User not found')
            
            # Check if user is already a team member of this project
            if TeamMember.objects.filter(user=user_to_add, project=project, is_active=True).exists():
                return ResponseBuilder.error('validation', 'User is already a team member of this project')
            
            # Check if user is the project owner
            if project.owner == user_to_add:
                return ResponseBuilder.error('validation', 'User is already the owner of this project')
            
            # Verify user belongs to the same company (either as primary company or through memberships)
            company = project.company
            if not company:
                return ResponseBuilder.error('validation', 'Project does not belong to a company')
            
            # Check if user is in at least one project in this company
            company_projects = Project.objects.filter(company=company)
            user_in_company = (
                company_projects.filter(owner=user_to_add).exists() or
                TeamMember.objects.filter(user=user_to_add, project__in=company_projects, is_active=True).exists()
            )
            
            if not user_in_company:
                return ResponseBuilder.error('validation', 'User is not a member of any project in this company. Please use the invitation system instead.')
            
            # Determine the role that will be assigned
            final_role = role
            if final_role is None:
                # Get the most recent team membership role from other company projects
                recent_membership = TeamMember.objects.filter(
                    user=user_to_add,
                    project__in=company_projects.exclude(uuid=project.uuid),
                    is_active=True
                ).order_by('-joined_at').first()
                
                if recent_membership:
                    # Use the role from their most recent project membership
                    final_role = recent_membership.role
                else:
                    # Check if user owns any company projects
                    owned_project = company_projects.filter(owner=user_to_add).exclude(uuid=project.uuid).first()
                    if owned_project:
                        # If they own projects, default to 'admin', otherwise 'client'
                        final_role = 'admin'
                    else:
                        # Default to 'client' if no previous role found
                        final_role = 'client'
            
            # Check admin user quota if adding an admin user
            # Note: We check quota for the project owner (request.user), not the user being added
            if final_role == 'admin':
                # Check if this user is already an admin in another project (don't count again)
                existing_admin_count = TeamMember.objects.filter(
                    user=user_to_add,
                    project__in=company_projects.exclude(uuid=project.uuid),
                    role='admin',
                    is_active=True
                ).count()
                
                # Only check quota if this is a new admin (not already admin in other projects)
                if existing_admin_count == 0:
                    can_add, quota_error = check_admin_user_quota(request.user)
                    if not can_add:
                        return ResponseBuilder.error('quota_exceeded', {
                            'message': quota_error or 'Admin user limit reached. Please upgrade your plan.',
                            'upgrade_url': '/subscription/plans'
                        })
            
            # Create team membership directly (no invitation needed)
            team_member = TeamMember.objects.create(
                user=user_to_add,
                project=project,
                role=final_role
            )
            
            # Increment admin user usage if this is a new admin
            if final_role == 'admin':
                existing_admin_count = TeamMember.objects.filter(
                    user=user_to_add,
                    project__in=company_projects.exclude(uuid=project.uuid),
                    role='admin',
                    is_active=True
                ).count()
                
                # Only increment if this is a new admin (not already admin in other projects)
                if existing_admin_count == 0:
                    success, error = increment_admin_user_usage(request.user)
                    if not success:
                        print(f"Warning: Failed to increment admin user usage: {error}")
            
            # Log activity
            log_user_added_to_project(request.user, project, user_to_add)
            
            member_data = {
                'id': str(team_member.uuid),
                'user_id': str(team_member.user.uuid),
                'user_email': team_member.user.email,
                'user_name': f"{team_member.user.first_name} {team_member.user.last_name}".strip() or team_member.user.email,
                'project_name': team_member.project.name,
                'project_uuid': str(team_member.project.uuid),
                'role': team_member.role,
                'joined_at': team_member.joined_at,
                'is_owner': False
            }
            
            return ResponseBuilder.success('company_member_added', {
                'message': f'{user_to_add.email} has been added to {project.name} as {final_role}',
                'member': member_data
            })
            
        except Exception as e:
            return ResponseBuilder.error('server_error', str(e))