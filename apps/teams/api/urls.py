from django.urls import path
from .views import (
    AllTeamMembersView,
    SendTeamInviteView, AcceptTeamInviteView, CheckInvitesView,
    TeamMembersListView, RemoveTeamMemberView, FetchInviteView,
    GetTeamMemberView, UpdateTeamMemberView, DeleteTeamMemberView,
    UserPermissionsView, ResendInviteView, RevokeInviteView, MessageInviteRecipientView,
    CompanyMembersView, AddCompanyMemberView, RemoveMemberFromProjectView
)

urlpatterns = [
    path('send-invite', SendTeamInviteView.as_view(), name='send-team-invite'),
    path('accept-invite', AcceptTeamInviteView.as_view(), name='accept-team-invite'),
    path('invites', CheckInvitesView.as_view(), name='check-pending-invites'),
    path('invite/<uuid:invite_id>', FetchInviteView.as_view(), name='fetch-invite'),
    path('invite/<uuid:invite_id>/resend', ResendInviteView.as_view(), name='resend-invite'),
    path('invite/<uuid:invite_id>/revoke', RevokeInviteView.as_view(), name='revoke-invite'),
    path('invite/<uuid:invite_id>/message', MessageInviteRecipientView.as_view(), name='message-invite-recipient'),
    path('projects/<uuid:project_id>/members', TeamMembersListView.as_view(), name='list-team-members'),
    path('<uuid:project_uuid>/members/<uuid:user_id>', RemoveMemberFromProjectView.as_view(), name='remove-member-from-project'),
    path('company-members', CompanyMembersView.as_view(), name='company-members'),
    path('add-member/<uuid:project_uuid>', AddCompanyMemberView.as_view(), name='add-company-member'),
    path('members/<uuid:member_id>/update', UpdateTeamMemberView.as_view(), name='update-team-member'),
    path('members/<uuid:member_id>/delete', DeleteTeamMemberView.as_view(), name='delete-team-member'),
    path('members/<uuid:member_id>', GetTeamMemberView.as_view(), name='get-team-member'),
    path('members', AllTeamMembersView.as_view(), name='all-team-members'),
    path('permissions/<uuid:project_uuid>', UserPermissionsView.as_view(), name='user-permissions'),
]
