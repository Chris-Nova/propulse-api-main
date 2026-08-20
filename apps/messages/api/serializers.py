from rest_framework import serializers
from ..models import Conversation, Message, MessageFile
from apps.users.api.serializers import UserSerializer


class FileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    url = serializers.SerializerMethodField()
    
    class Meta:
        model = MessageFile
        fields = ['id', 'name', 'mime_type', 'size', 'status', 'url', 'created_at']
        read_only_fields = ['id', 'url', 'created_at']
    
    def get_url(self, obj):
        """Get file URL"""
        request = self.context.get('request')
        if obj.url and request:
            return request.build_absolute_uri(obj.url)
        return obj.url


class ChatMessageSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    member_id = serializers.UUIDField(source='sender.uuid', read_only=True)
    text = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    files = serializers.JSONField(read_only=True, help_text="Array of file info objects")
    status = serializers.SerializerMethodField()
    is_edited = serializers.BooleanField(read_only=True)
    edited_at = serializers.DateTimeField(read_only=True)
    is_deleted = serializers.BooleanField(read_only=True)
    reply_to = serializers.SerializerMethodField()
    replies_count = serializers.SerializerMethodField()
    mentions = serializers.ListField(child=serializers.UUIDField(), read_only=True, help_text="List of mentioned user UUIDs")
    
    class Meta:
        model = Message
        fields = ['id', 'member_id', 'text', 'files', 'created_at', 'status', 'is_edited', 'edited_at', 'is_deleted', 'reply_to', 'replies_count', 'mentions']
        read_only_fields = ['id', 'member_id', 'files', 'created_at', 'status', 'is_edited', 'edited_at', 'is_deleted', 'reply_to', 'replies_count', 'mentions']
    
    def get_status(self, obj):
        """Get message status. For messages sent by current user, use model status. For received messages, compute based on read status."""
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            user = request.user
            # If user is the sender, return the stored status
            if obj.sender.id == user.id:
                return obj.status
            # If user is a recipient, check if they've read it
            if obj.is_read_by(user):
                return 'read'
            # Otherwise, it's delivered (they received it but haven't read)
            return 'delivered'
        # Default to sent if no user context
        return getattr(obj, 'status', 'sent')
    
    def get_reply_to(self, obj):
        """Get the message this is replying to (simplified info)"""
        if obj.reply_to:
            return {
                'id': str(obj.reply_to.uuid),
                'text': obj.reply_to.text[:100] + '...' if obj.reply_to.text and len(obj.reply_to.text) > 100 else obj.reply_to.text,
                'sender': {
                    'id': str(obj.reply_to.sender.uuid),
                    'email': obj.reply_to.sender.email,
                    'first_name': obj.reply_to.sender.first_name or '',
                    'last_name': obj.reply_to.sender.last_name or '',
                },
                'created_at': obj.reply_to.created_at.isoformat(),
                'is_deleted': obj.reply_to.is_deleted,
            }
        return None
    
    def get_replies_count(self, obj):
        """Get count of replies to this message"""
        return obj.replies.filter(is_deleted=False).count()
    
    def to_representation(self, instance):
        """Hide content of deleted messages"""
        data = super().to_representation(instance)
        if instance.is_deleted:
            data['text'] = '[Message deleted]'
            data['files'] = []
        return data


class ChatMemberSerializer(serializers.Serializer):
    """Serializer for conversation members/participants with full user details"""
    id = serializers.UUIDField(source='user.uuid', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    avatar = serializers.URLField(source='user.avatar', read_only=True, allow_null=True)
    phone = serializers.CharField(source='user.phone', read_only=True, allow_null=True)
    name = serializers.SerializerMethodField()
    deleted_at = serializers.DateTimeField(read_only=True, allow_null=True)
    history_cleared_at = serializers.DateTimeField(read_only=True, allow_null=True)
    
    def get_name(self, obj):
        """Get user's full name or email"""
        user = obj.user
        name = f"{user.first_name} {user.last_name}".strip()
        return name if name else user.email


class ChatSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    messages = serializers.SerializerMethodField()
    participants = ChatMemberSerializer(many=True, read_only=True)
    last_message = serializers.SerializerMethodField()
    room = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = ['id', 'messages', 'participants', 'last_message', 'room']
        read_only_fields = ['id', 'messages', 'participants', 'last_message', 'room']
    
    def get_messages(self, obj):
        """Get all non-deleted messages ordered by created_at, filtered by user's history_cleared_at"""
        from ..models import ConversationParticipant
        
        messages = obj.messages.filter(is_deleted=False).select_related('sender', 'reply_to', 'reply_to__sender')
        
        # Filter by user's history_cleared_at if available
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            participant = ConversationParticipant.objects.filter(
                conversation=obj,
                user=request.user
            ).first()
            if participant and participant.history_cleared_at:
                messages = messages.filter(created_at__gt=participant.history_cleared_at)
        
        messages = messages.order_by('created_at', 'id')
        return ChatMessageSerializer(messages, many=True, context=self.context).data
    
    def get_last_message(self, obj):
        """Get the last message in the conversation with truncated preview, respecting history_cleared_at"""
        from ..models import ConversationParticipant
        
        messages = obj.messages.filter(is_deleted=False).select_related('sender', 'reply_to', 'reply_to__sender')
        
        # Filter by user's history_cleared_at if available
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            participant = ConversationParticipant.objects.filter(
                conversation=obj,
                user=request.user
            ).first()
            if participant and participant.history_cleared_at:
                messages = messages.filter(created_at__gt=participant.history_cleared_at)
        
        last_msg = messages.order_by('created_at', 'id').last()
        if last_msg:
            message_data = ChatMessageSerializer(last_msg, context=self.context).data
            
            # Truncate text preview if too long (max 100 characters)
            if message_data.get('text') and len(message_data['text']) > 100:
                message_data['text'] = message_data['text'][:100] + '...'
            
            return message_data
        return None
    
    def get_room(self, obj):
        """Get room info for project rooms"""
        if obj.conversation_type == 'project_room':
            room_data = {
                'name': obj.name or ''
            }
            if obj.avatar:
                room_data['avatar'] = obj.avatar
            return room_data
        return None


class ConversationSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    created_by = serializers.SerializerMethodField()
    participants = ChatMemberSerializer(many=True, read_only=True)
    messages = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    room = serializers.SerializerMethodField()
    is_deleted = serializers.BooleanField(read_only=True)
    deleted_at = serializers.DateTimeField(read_only=True)
    
    class Meta:
        model = Conversation
        fields = [
            'id', 'name',
            'created_by', 'participants', 'messages', 'last_message', 'unread_count',
            'room', 'created_at', 'updated_at',
            'is_deleted', 'deleted_at'
        ]
        read_only_fields = [
            'id', 'created_by',
            'participants', 'messages', 'last_message', 'unread_count',
            'room', 'created_at', 'updated_at', 'is_deleted', 'deleted_at'
        ]
    
    def get_created_by(self, obj):
        """Get created_by user info in simplified format matching participant structure"""
        user = obj.created_by
        name = f"{user.first_name} {user.last_name}".strip()
        return {
            'id': str(user.uuid),
            'email': user.email,
            'first_name': user.first_name or '',
            'last_name': user.last_name or '',
            'avatar': user.avatar if hasattr(user, 'avatar') else None,
            'phone': user.phone if hasattr(user, 'phone') else None,
            'name': name if name else user.email
        }
    
    def get_messages(self, obj):
        """Return empty array for conversation list - messages should be fetched via conversation detail endpoint"""
        return []
    
    def get_last_message(self, obj):
        """Get the last message in the conversation with truncated preview"""
        last_msg = obj.messages.last()
        if last_msg:
            message_data = ChatMessageSerializer(last_msg, context=self.context).data
            
            # Truncate text preview if too long (max 100 characters)
            if message_data.get('text') and len(message_data['text']) > 100:
                message_data['text'] = message_data['text'][:100] + '...'
            
            return message_data
        return None
    
    def get_unread_count(self, obj):
        """Get unread count for the current user (using cache)"""
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            # Use cached unread count for better performance
            from .service import MessageService
            return MessageService.get_cached_unread_count(obj, request.user)
        return 0
    
    def get_room(self, obj):
        """Get room info for project rooms"""
        if obj.conversation_type == 'project_room':
            return {
                'name': obj.name or '',
                'avatar': obj.avatar or None
            }
        return None


class CreateDirectMessageSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(help_text="UUID of the user to start a direct message with")
    
    def validate_user_id(self, value):
        """Validate that the user exists and is not the current user"""
        from apps.users.models import User
        request = self.context.get('request')
        
        if not request or not hasattr(request, 'user') or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required")
        
        if value == request.user.uuid:
            raise serializers.ValidationError("You cannot start a direct message with yourself")
        
        try:
            user = User.objects.get(uuid=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("User not found")
        
        return value


class CreateProjectRoomSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, help_text="Name of the project room")
    avatar = serializers.URLField(required=False, allow_blank=True, allow_null=True, help_text="Avatar URL for the room")
    user_ids = serializers.ListField(
        child=serializers.UUIDField(),
        help_text="List of user UUIDs to add to the room",
        required=False,
        allow_empty=True
    )
    
    def validate_user_ids(self, value):
        """Validate that all users exist"""
        from apps.users.models import User
        if value:
            users = User.objects.filter(uuid__in=value)
            if users.count() != len(value):
                raise serializers.ValidationError("One or more users not found")
        return value


class ChatMemberInputSerializer(serializers.Serializer):
    """Serializer for member objects in create conversation request"""
    id = serializers.UUIDField(help_text="User UUID")
    email = serializers.EmailField(help_text="User email")
    name = serializers.CharField(help_text="User name")


class ChatRoomInputSerializer(serializers.Serializer):
    """Serializer for room object in create conversation request"""
    name = serializers.CharField(max_length=255, help_text="Room name (required for project_room)")
    avatar = serializers.URLField(required=False, allow_blank=True, allow_null=True, help_text="Room avatar URL (optional)")


class CreateConversationSerializer(serializers.Serializer):
    """
    Unified serializer for creating conversations.
    """
    id = serializers.CharField(required=False, allow_blank=True, help_text="Temporary ID")
    messages = serializers.ListField(
        required=False, 
        allow_empty=True, 
        help_text="Messages array."
    )
    participants = ChatMemberInputSerializer(
        many=True,
        required=True,
        help_text="Array of participant objects with id, email, and name"
    )
    room = ChatRoomInputSerializer(
        required=False,
        allow_null=True,
        help_text="Room object with name and optional avatar. If present, creates project_room; if absent, creates direct_message"
    )
    
    def validate(self, data):
        """Validate fields and infer conversation_type from room presence"""
        request = self.context.get('request')
        if not request or not hasattr(request, 'user') or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required")
        
        current_user = request.user
        members = data.get('participants', [])
        room = data.get('room')
        
        if room:
            if not members or len(members) == 0:
                raise serializers.ValidationError({'participants': 'At least one participant is required'})
            
            user_ids = []
            for member in members:
                try:
                    user_uuid = member['id']
                    from apps.users.models import User
                    user = User.objects.get(uuid=user_uuid)
                    if user.uuid != current_user.uuid:
                        user_ids.append(user_uuid)
                except (ValueError, User.DoesNotExist):
                    raise serializers.ValidationError({'participants': f"User with id {member.get('id')} not found"})
            
            # Store processed data
            data['conversation_type'] = 'project_room'
            data['name'] = room['name']
            data['avatar'] = room.get('avatar')
            data['user_ids'] = user_ids
            
        else:
            if not members or len(members) != 2:
                raise serializers.ValidationError({'participants': 'Direct message requires exactly 2 participants (you and one other user)'})
            
            other_user_id = None
            current_user_in_members = False
            seen_user_ids = set()
            current_user_uuid_str = str(current_user.uuid)
            
            for member in members:
                try:
                    user_uuid = member['id']
                    # Ensure we have a UUID object for comparison
                    from uuid import UUID
                    if isinstance(user_uuid, str):
                        user_uuid = UUID(user_uuid)
                    user_uuid_str = str(user_uuid)
                    
                    # Check for duplicates
                    if user_uuid_str in seen_user_ids:
                        raise serializers.ValidationError({'participants': f'Duplicate participant found: {user_uuid_str}'})
                    seen_user_ids.add(user_uuid_str)
                    
                    from apps.users.models import User
                    user = User.objects.get(uuid=user_uuid)
                    user_uuid_str_from_db = str(user.uuid).lower()
                    current_user_uuid_normalized = current_user_uuid_str.lower()
                    
                    # Check if this is the current user
                    if user_uuid_str_from_db == current_user_uuid_normalized or user.id == current_user.id:
                        current_user_in_members = True
                    else:
                        # This is the other user
                        if other_user_id:
                            raise serializers.ValidationError({
                                'participants': f'Direct message requires exactly 2 participants: you and one other user. Found multiple other users: {other_user_id} and {user_uuid_str_from_db}. Make sure one of the participants is yourself (user ID: {current_user_uuid_str})'
                            })
                        other_user_id = user_uuid_str_from_db
                except (ValueError, User.DoesNotExist) as e:
                    raise serializers.ValidationError({'participants': f"User with id {member.get('id')} not found: {str(e)}"})
            
            if not current_user_in_members:
                raise serializers.ValidationError({
                    'participants': f'You must include yourself in the participants list. Your user ID is: {current_user_uuid_str}'
                })
            
            if not other_user_id:
                raise serializers.ValidationError({'participants': 'Direct message must include one other user besides yourself'})
            
            # Store processed data
            data['conversation_type'] = 'direct_message'
            data['user_id'] = other_user_id
        
        return data


class MessageFileInfoSerializer(serializers.Serializer):
    """Serializer for file info objects"""
    id = serializers.CharField(required=True, help_text="File ID (can be UUID or temporary ID string)")
    status = serializers.ChoiceField(choices=['uploading', 'uploaded', 'pending', 'failed'], required=True)
    created_at = serializers.DateTimeField(required=True)
    mime_type = serializers.CharField(required=True)
    name = serializers.CharField(required=True)
    size = serializers.IntegerField(required=True, min_value=0, help_text="File size in bytes. Must be >= 0")
    url = serializers.URLField(required=True)
    
    def validate_size(self, value):
        """Validate file size is reasonable (max 10GB per file)"""
        if value < 0:
            raise serializers.ValidationError("File size cannot be negative")
        # Max 10GB per file (reasonable limit)
        max_size = 10 * 1024 * 1024 * 1024  # 10GB in bytes
        if value > max_size:
            raise serializers.ValidationError(f"File size exceeds maximum allowed size of 10GB")
        return value


class SendMessageSerializer(serializers.Serializer):
    id = serializers.CharField(required=False, allow_blank=True, help_text="Temporary ID")
    text = serializers.CharField(required=False, allow_blank=True, allow_null=True, help_text="Message text content", max_length=10000)
    files = MessageFileInfoSerializer(many=True, required=False, help_text="Array of file info objects")
    reply_to = serializers.UUIDField(required=False, allow_null=True, help_text="UUID of the message this is replying to")
    
    def validate(self, data):
        """Validate that either text or files are provided"""
        text = data.get('text', '').strip() if data.get('text') else ''
        files = data.get('files', [])
        
        if not text and not files:
            raise serializers.ValidationError("Either text or files must be provided")
        
        reply_to_uuid = data.get('reply_to')
        if reply_to_uuid:
            request = self.context.get('request')
            if request and hasattr(request, 'conversation'):
                from ..models import Message
                try:
                    reply_to_message = Message.objects.get(uuid=reply_to_uuid, conversation=request.conversation)
                    if reply_to_message.is_deleted:
                        raise serializers.ValidationError({"reply_to": "Cannot reply to a deleted message"})
                except Message.DoesNotExist:
                    raise serializers.ValidationError({"reply_to": "Message not found in this conversation"})
        
        return data
