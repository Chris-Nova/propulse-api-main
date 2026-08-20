from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from drf_spectacular.utils import extend_schema
from .serializers import (
    TeamMemberDetailSerializer, UpdateTeamMemberSerializer, TeamMemberResponseSerializer,
    AllTeamMembersResponseSerializer, 
    CreateTeamInviteSerializer, AcceptTeamInviteSerializer, FetchInviteSerializer,
    MessageInviteRecipientSerializer, AddCompanyMemberSerializer
)
from .service import TeamService
from apps.common.response_utils import server_error_response
import traceback
import logging

logger = logging.getLogger(__name__)


class SendTeamInviteView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CreateTeamInviteSerializer

    def post(self, request):
        try:
            logger.info(f"SendTeamInviteView POST - User: {request.user.email}, Data: {request.data}")
            result = TeamService.send_team_invite(request.data, request)
            response = result.to_response()
            logger.info(f"SendTeamInviteView response status: {response.status_code}")
            return response
        except Exception as e:
            logger.error(f"SendTeamInviteView exception: {str(e)}")
            logger.error(f"SendTeamInviteView traceback:\n{traceback.format_exc()}")
            logger.error(f"Request data: {request.data}, User: {request.user.email if request.user.is_authenticated else 'Anonymous'}")
            return server_error_response()


class AcceptTeamInviteView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AcceptTeamInviteSerializer

    def post(self, request):
        try:
            result = TeamService.accept_team_invite(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Accept team invite error: {traceback.format_exc()}")
            return server_error_response()


class CheckInvitesView(APIView):
    permission_classes = [AllowAny]
    serializer_class = None

    def get(self, request):
        try:
            result = TeamService.get_user_invites(request)
            return result.to_response()
        except Exception:
            print(f"Check pending invites error: {traceback.format_exc()}")
            return server_error_response()


class TeamMembersListView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def get(self, request, project_id):
        try:
            result = TeamService.get_team_members(project_id, request)
            return result.to_response()
        except Exception:
            print(f"List team members error: {traceback.format_exc()}")
            return server_error_response()


class RemoveTeamMemberView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def delete(self, request, member_id):
        try:
            result = TeamService.remove_team_member(member_id, request)
            return result.to_response()
        except Exception:
            print(f"Remove team member error: {traceback.format_exc()}")
            return server_error_response()


class FetchInviteView(APIView):
    permission_classes = [AllowAny]  
    serializer_class = FetchInviteSerializer


    def get(self, request, invite_id):
        try:
            result = TeamService.fetch_invite_details(invite_id)
            return result.to_response()
        except Exception:
            print(f"Fetch invite error: {traceback.format_exc()}")
            return server_error_response()


class AllTeamMembersView(APIView):
    serializer_class = AllTeamMembersResponseSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(operation_id='all_team_members_list')
    def get(self, request):
        try:
            result = TeamService.get_all_team_members(request)
            return result.to_response()
        except Exception:
            print(f"Get all team members error: {traceback.format_exc()}")
            return server_error_response()


class GetTeamMemberView(APIView):
    serializer_class = TeamMemberDetailSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(operation_id='team_member_retrieve')
    def get(self, request, member_id):
        try:
            result = TeamService.get_team_member(member_id, request)
            return result.to_response()
        except Exception:
            print(f"Get team member error: {traceback.format_exc()}")
            return server_error_response()


class UpdateTeamMemberView(APIView):
    serializer_class = UpdateTeamMemberSerializer
    permission_classes = [IsAuthenticated]

    def patch(self, request, member_id):
        try:
            result = TeamService.update_team_member(member_id, request.data, request)
            return result.to_response()
        except Exception:
            print(f"Update team member error: {traceback.format_exc()}")
            return server_error_response()


class DeleteTeamMemberView(APIView):
    serializer_class = None
    permission_classes = [IsAuthenticated]

    def delete(self, request, member_id):
        try:
            result = TeamService.delete_team_member(member_id, request)
            return result.to_response()
        except Exception:
            print(f"Delete team member error: {traceback.format_exc()}")
            return server_error_response()


class RemoveMemberFromProjectView(APIView):
    
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def delete(self, request, project_uuid, user_id):
        try:
            result = TeamService.remove_member_from_project(project_uuid, user_id, request)
            return result.to_response()
        except Exception:
            print(f"Remove member from project error: {traceback.format_exc()}")
            return server_error_response()


class UserPermissionsView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def get(self, request, project_uuid):
        try:
            result = TeamService.get_user_permissions(project_uuid, request)
            return result.to_response()
        except Exception:
            print(f"Get user permissions error: {traceback.format_exc()}")
            return server_error_response()


class ResendInviteView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def post(self, request, invite_id):
        try:
            result = TeamService.resend_invite(invite_id, request)
            return result.to_response()
        except Exception:
            print(f"Resend invite error: {traceback.format_exc()}")
            return server_error_response()


class RevokeInviteView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def post(self, request, invite_id):
        try:
            result = TeamService.revoke_invite(invite_id, request)
            return result.to_response()
        except Exception:
            print(f"Revoke invite error: {traceback.format_exc()}")
            return server_error_response()


class MessageInviteRecipientView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MessageInviteRecipientSerializer

    def post(self, request, invite_id):
        try:
            result = TeamService.message_invite_recipient(invite_id, request.data, request)
            return result.to_response()
        except Exception:
            print(f"Message invite recipient error: {traceback.format_exc()}")
            return server_error_response()


class CompanyMembersView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def get(self, request):
        try:
            result = TeamService.get_company_members(request)
            return result.to_response()
        except Exception:
            print(f"Get company members error: {traceback.format_exc()}")
            return server_error_response()


class AddCompanyMemberView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AddCompanyMemberSerializer

    def post(self, request, project_uuid):
        try:
            result = TeamService.add_company_member_to_project(project_uuid, request.data, request)
            return result.to_response()
        except Exception:
            print(f"Add company member error: {traceback.format_exc()}")
            return server_error_response()
