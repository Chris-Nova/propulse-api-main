from rest_framework import serializers
from ..models import TeamInvite, TeamMember
from apps.users.api.serializers import UserSerializer
from apps.projects.api.serializers import ProjectSerializer


class TeamInviteSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    project_id = serializers.UUIDField(source='project.uuid', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    inviter_name = serializers.CharField(source='inviter.first_name', read_only=True)
    expires_in_days = serializers.SerializerMethodField()

    class Meta:
        model = TeamInvite
        fields = [
            'id', 'email', 'project', 'project_id', 'project_name', 'inviter', 'inviter_name',
            'role', 'status', 'created_at', 'expires_at', 'expires_in_days'
        ]
        read_only_fields = ['id', 'project_id', 'project_name', 'inviter_name', 'status', 'created_at', 'expires_at', 'expires_in_days']

    def get_expires_in_days(self, obj):
        from django.utils import timezone
        if obj.expires_at:
            delta = obj.expires_at - timezone.now()
            return max(0, delta.days)
        return 0


class CreateTeamInviteSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    project = serializers.UUIDField()  

    class Meta:
        model = TeamInvite
        fields = ['id', 'email', 'project', 'role']
        read_only_fields = ['id']

    def validate_email(self, value):
        """Check if user is already a team member, has pending invite, or is trying to invite themselves"""
        # Check if user is trying to invite themselves
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            if value.lower() == request.user.email.lower():
                raise serializers.ValidationError("You cannot send an invitation to your own account.")
        
        project_uuid = self.initial_data.get('project')
        if project_uuid:
            try:
                from apps.projects.models import Project
                project = Project.objects.get(uuid=project_uuid)
                
                # Check if user is already a team member
                if TeamMember.objects.filter(user__email=value, project=project, is_active=True).exists():
                    raise serializers.ValidationError("This user is already a team member of this project.")
                
            except Project.DoesNotExist:
                raise serializers.ValidationError("Invalid project.")
        
        return value


class AcceptTeamInviteSerializer(serializers.Serializer):
    invite_id = serializers.UUIDField()


class FetchInviteSerializer(serializers.ModelSerializer):
    """Serializer for fetching invite details without authentication"""
    id = serializers.UUIDField(source='uuid', read_only=True)
    project_id = serializers.UUIDField(source='project.uuid', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    project_company = serializers.SerializerMethodField()
    inviter_name = serializers.SerializerMethodField()
    inviter_email = serializers.CharField(source='inviter.email', read_only=True)
    is_expired = serializers.SerializerMethodField()
    can_accept = serializers.SerializerMethodField()
    expires_in_days = serializers.SerializerMethodField()

    class Meta:
        model = TeamInvite
        fields = [
            'id', 'email', 'project_id', 'project_name', 'project_company', 'inviter_name', 
            'inviter_email', 'role', 'status', 'is_expired', 'can_accept',
            'created_at', 'expires_at', 'expires_in_days'
        ]
        read_only_fields = [
            'id', 'email', 'project_id', 'project_name', 'project_company', 'inviter_name', 
            'inviter_email', 'role', 'status', 'is_expired', 'can_accept',
            'created_at', 'expires_at', 'expires_in_days'
        ]

    def get_project_company(self, obj) -> str:
        """Get project company name, handle null company"""
        if obj.project.company:
            return obj.project.company.company_name
        return "ProPulse"  # Default company name

    def get_inviter_name(self, obj) -> str:
        """Get inviter's full name or email if name not available"""
        if obj.inviter.first_name and obj.inviter.last_name:
            return f"{obj.inviter.first_name} {obj.inviter.last_name}"
        elif obj.inviter.first_name:
            return obj.inviter.first_name
        return obj.inviter.email

    def get_is_expired(self, obj) -> bool:
        return obj.is_expired()

    def get_can_accept(self, obj) -> bool:
        return obj.can_accept()

    def get_expires_in_days(self, obj) -> int:
        from django.utils import timezone
        if obj.expires_at:
            delta = obj.expires_at - timezone.now()
            return max(0, delta.days)
        return 0


class TeamMemberSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    user_id = serializers.UUIDField(source='user.uuid', read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)
    user_name = serializers.CharField(source='user.first_name', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)

    class Meta:
        model = TeamMember
        fields = [
            'id', 'user_id', 'user', 'user_email', 'user_name', 'project', 'project_name',
            'role', 'joined_at', 'is_active'
        ]
        read_only_fields = ['id', 'user_id', 'user_email', 'user_name', 'project_name', 'joined_at'] 

class AllTeamMembersSerializer(serializers.Serializer):
    """Serializer for all team members response"""
    id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    user_email = serializers.EmailField()
    user_name = serializers.CharField()
    project_name = serializers.CharField()
    project_uuid = serializers.UUIDField()
    role = serializers.ChoiceField(choices=[('admin', 'Admin'), ('collaborator', 'Collaborator'), ('client', 'Client')])
    joined_at = serializers.DateTimeField()
    is_owner = serializers.BooleanField()
    invited_by_id = serializers.UUIDField(allow_null=True, required=False)
    invited_by_email = serializers.EmailField(allow_null=True, required=False)


class AllTeamMembersResponseSerializer(serializers.Serializer):
    """Serializer for the complete all team members response"""
    members = AllTeamMembersSerializer(many=True)
    count = serializers.IntegerField()


class TeamMemberDetailSerializer(serializers.Serializer):
    """Serializer for single team member details"""
    id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    user_email = serializers.EmailField()
    user_name = serializers.CharField()
    project_name = serializers.CharField()
    project_uuid = serializers.UUIDField()
    role = serializers.ChoiceField(choices=[('admin', 'Admin'), ('collaborator', 'Collaborator'), ('client', 'Client')])
    joined_at = serializers.DateTimeField()
    is_owner = serializers.BooleanField()


class UpdateTeamMemberSerializer(serializers.Serializer):
    """Serializer for updating team member"""
    role = serializers.ChoiceField(choices=[('admin', 'Admin'), ('collaborator', 'Collaborator'), ('client', 'Client')])


class TeamMemberResponseSerializer(serializers.Serializer):
    """Serializer for team member response data"""
    id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    user_email = serializers.EmailField()
    user_name = serializers.CharField()
    project_name = serializers.CharField()
    project_uuid = serializers.UUIDField()
    role = serializers.ChoiceField(choices=[('admin', 'Admin'), ('collaborator', 'Collaborator'), ('client', 'Client')])
    joined_at = serializers.DateTimeField()
    is_owner = serializers.BooleanField()


class MessageInviteRecipientSerializer(serializers.Serializer):
    """Serializer for sending a custom message to invite recipient"""
    message = serializers.CharField(required=True, help_text="Custom message to send to the invitation recipient")


class AddCompanyMemberSerializer(serializers.Serializer):
    """Serializer for adding an existing company member to a project"""
    user_id = serializers.UUIDField(required=True, help_text="UUID of the user to add to the project")
    role = serializers.ChoiceField(
        choices=[('admin', 'Admin'), ('collaborator', 'Collaborator'), ('client', 'Client')],
        required=False,
        allow_null=True,
        help_text="Role to assign to the user in this project. If not provided, will use the user's role from other company projects, or default to 'client'"
    )
