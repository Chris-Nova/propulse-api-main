from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Q, Max
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.core.cache import cache
from django.utils import timezone
from ..models import Conversation, Message, ConversationParticipant
from apps.users.models import User
from apps.common.response_builder import ResponseBuilder
from apps.common.email_utils import send_message_notification_email
from django.conf import settings
import traceback
import re
import uuid as uuid_lib
from .serializers import (
    ConversationSerializer, ChatSerializer, ChatMessageSerializer, ChatMemberSerializer,
    CreateDirectMessageSerializer, CreateProjectRoomSerializer, SendMessageSerializer
)


class MessageService:
    
    CACHE_TIMEOUT = 3600
    
    @staticmethod
    def parse_mentions(text, conversation):
        """
        Parse mentions from message text.
        Supports formats: @username, @user-uuid, @firstname lastname
        Returns list of user UUIDs that are mentioned and are participants in the conversation.
        """
        if not text:
            return []
        
        mentioned_uuids = []
        
        mention_pattern = r'@([a-zA-Z0-9\s\-]+)'
        matches = re.findall(mention_pattern, text)
        
        if not matches:
            return []
        
        participant_users = conversation.participants.values_list('user', flat=True)
        participant_emails = User.objects.filter(id__in=participant_users).values_list('email', flat=True)
        participant_uuids = User.objects.filter(id__in=participant_users).values_list('uuid', flat=True)
        
        for match in matches:
            match = match.strip()
            
            try:
                mention_uuid = uuid_lib.UUID(match)
                if mention_uuid in participant_uuids:
                    if str(mention_uuid) not in mentioned_uuids:
                        mentioned_uuids.append(str(mention_uuid))
                    continue
            except (ValueError, TypeError):
                pass
            
            if match in participant_emails:
                user = User.objects.filter(email=match, id__in=participant_users).first()
                if user and str(user.uuid) not in mentioned_uuids:
                    mentioned_uuids.append(str(user.uuid))
                continue
            
            email_prefix = match.split()[0] if ' ' in match else match
            for email in participant_emails:
                if email.startswith(email_prefix + '@'):
                    user = User.objects.filter(email=email, id__in=participant_users).first()
                    if user and str(user.uuid) not in mentioned_uuids:
                        mentioned_uuids.append(str(user.uuid))
                    break
            
            if ' ' in match:
                name_parts = match.split()
                if len(name_parts) >= 2:
                    first_name = name_parts[0]
                    last_name = ' '.join(name_parts[1:])
                    user = User.objects.filter(
                        first_name__iexact=first_name,
                        last_name__iexact=last_name,
                        id__in=participant_users
                    ).first()
                    if user and str(user.uuid) not in mentioned_uuids:
                        mentioned_uuids.append(str(user.uuid))
        
        return mentioned_uuids
    
    @staticmethod
    def _get_unread_count_cache_key(conversation_id, user_id):
        """Generate cache key for unread count"""
        return f"unread_count:conv:{conversation_id}:user:{user_id}"
    
    @staticmethod
    def get_cached_unread_count(conversation, user):
        """Get unread count from cache or calculate and cache it"""
        cache_key = MessageService._get_unread_count_cache_key(conversation.uuid, user.id)
        unread_count = cache.get(cache_key)
        
        if unread_count is None:
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if participant:
                unread_count = participant.get_unread_count()
            else:
                unread_count = 0
            
            cache.set(cache_key, unread_count, MessageService.CACHE_TIMEOUT)
        
        return unread_count
    
    @staticmethod
    def invalidate_unread_count_cache(conversation, user=None):
        """Invalidate unread count cache for a conversation"""
        if user:
            cache_key = MessageService._get_unread_count_cache_key(conversation.uuid, user.id)
            cache.delete(cache_key)
        else:
            participants = ConversationParticipant.objects.filter(conversation=conversation)
            for participant in participants:
                cache_key = MessageService._get_unread_count_cache_key(conversation.uuid, participant.user.id)
                cache.delete(cache_key)
    
    @staticmethod
    def update_unread_count_cache(conversation, user, unread_count):
        """Update unread count in cache"""
        cache_key = MessageService._get_unread_count_cache_key(conversation.uuid, user.id)
        cache.set(cache_key, unread_count, MessageService.CACHE_TIMEOUT)
    
    @staticmethod
    def list_conversations(request):
        """
        List all conversations for the current user with optional filters.
        """
        try:
            user = request.user
            filter_type = request.query_params.get('filter', 'all')  # all, direct_message, project_room/room, unread
            search_query = request.query_params.get('search', '').strip()
            
            # Filter out conversations where user has soft-deleted (deleted_at is set)
            conversations = Conversation.objects.filter(
                is_deleted=False
            ).filter(
                participants__user=user,
                participants__deleted_at__isnull=True  # Exclude soft-deleted conversations
            ).distinct().prefetch_related('participants__user', 'messages__sender')
            
            if search_query:
                from django.db.models import Q
                conversations = conversations.filter(
                    Q(name__icontains=search_query) |  # Room name
                    Q(participants__user__first_name__icontains=search_query) |  # Participant first name
                    Q(participants__user__last_name__icontains=search_query) |  # Participant last name
                    Q(participants__user__email__icontains=search_query)  # Participant email
                ).distinct()
            
            if filter_type == 'direct_message':
                conversations = conversations.filter(conversation_type='direct_message')
            elif filter_type in ['project_room', 'room']:  # Support both 'project_room' and 'room'
                conversations = conversations.filter(conversation_type='project_room')
            elif filter_type == 'unread':
                from django.db.models import Q, OuterRef, Subquery, Exists
                
                unread_messages = Message.objects.filter(
                    conversation=OuterRef('pk'),
                    created_at__gt=Subquery(
                        ConversationParticipant.objects.filter(
                            conversation=OuterRef('pk'),
                            user=user
                        ).values('last_read_at')[:1]
                    )
                )
                
                conversations = conversations.filter(
                    messages__isnull=False
                ).filter(
                    Q(
                        participants__user=user,
                        participants__last_read_at__isnull=True
                    ) | Q(
                        Exists(unread_messages)
                    )
                ).distinct()
            
            conversations = conversations.annotate(
                last_message_time=Max('messages__created_at')
            ).order_by('-last_message_time', '-updated_at', '-created_at')
            
            serializer = ConversationSerializer(conversations, many=True, context={'request': request})
            
            return ResponseBuilder.success('conversations_retrieved', {
                'conversations': serializer.data,
                'count': conversations.count(),
                'filter': filter_type,
                'search': search_query if search_query else None
            })
            
        except Exception as e:
            import traceback
            print(f"List conversations error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    @transaction.atomic
    def create_conversation(data, request):
        """
        Create a conversation (unified endpoint).
        Handles both direct_message and project_room types.
        """
        try:
            from .serializers import CreateConversationSerializer
            
            # Validate with unified serializer
            serializer = CreateConversationSerializer(data=data, context={'request': request})
            if not serializer.is_valid():
                print(f"Create conversation validation errors: {serializer.errors}")
                return ResponseBuilder.error('validation', serializer.errors)
            
            validated_data = serializer.validated_data
            conversation_type = validated_data.get('conversation_type')
            
            if conversation_type == 'direct_message':
                return MessageService.create_direct_message(validated_data, request)
            elif conversation_type == 'project_room':
                return MessageService.create_project_room(validated_data, request)
            else:
                return ResponseBuilder.error('validation', {'conversation_type': 'Invalid conversation_type. Must be "direct_message" or "project_room"'})
        except Exception as e:
            import traceback
            print(f"Create conversation error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def create_direct_message(data, request):
        """
        Create a direct message conversation between two users.
        If a conversation already exists, return it.
        """
        try:
            user = request.user
            
            # Check if user has access to team_chat feature
            from apps.billing.utils import check_feature_access, check_subscription_active
            
            # First check if subscription is active
            is_active, error_message = check_subscription_active(user)
            if not is_active:
                return ResponseBuilder.error('permission_denied', {
                    'message': error_message or 'No active subscription. Please subscribe to use team chat.',
                    'upgrade_url': '/subscription/plans'
                })
            
            # Check feature access
            if not check_feature_access(user, 'team_chat'):
                return ResponseBuilder.error('permission_denied', {
                    'message': 'Team chat feature is not available on your plan. Please upgrade to access this feature.',
                    'upgrade_url': '/subscription/plans'
                })
            
            other_user_id = data.get('user_id')
            
            # Validate serializer
            serializer = CreateDirectMessageSerializer(data=data, context={'request': request})
            if not serializer.is_valid():
                print(f"Create direct message validation errors: {serializer.errors}")
                return ResponseBuilder.error('validation', serializer.errors)
            
            # Get the other user
            other_user = get_object_or_404(User, uuid=other_user_id)
            
            # Find existing conversation (including soft-deleted ones for this user)
            existing_conversation = Conversation.objects.filter(
                conversation_type='direct_message',
                is_deleted=False,
                participants__user=user
            ).filter(
                participants__user=other_user
            ).distinct().first()
            
            if existing_conversation:
                # Reactivate if user had soft-deleted this conversation
                user_participant = ConversationParticipant.objects.filter(
                    conversation=existing_conversation,
                    user=user
                ).first()
                if user_participant and user_participant.deleted_at:
                    user_participant.reactivate()
                
                # Check if other participant had deleted (need to reactivate and send conversation_received)
                other_participant = ConversationParticipant.objects.filter(
                    conversation=existing_conversation,
                    user=other_user
                ).first()
                other_participant_was_deleted = other_participant and other_participant.deleted_at is not None
                if other_participant_was_deleted:
                    other_participant.reactivate()
                
                # If first message is provided, send it to the existing conversation
                messages = data.get('messages', [])
                if messages and len(messages) > 0:
                    first_message_data = messages[0]
                    message_text = first_message_data.get('text', '')
                    message_files = first_message_data.get('files', [])
                    
                    if message_text or message_files:
                        # Parse mentions from text
                        mentioned_uuids = MessageService.parse_mentions(message_text, existing_conversation)
                        
                        # Handle reply_to if present
                        reply_to_message = None
                        reply_to_uuid = first_message_data.get('reply_to')
                        if reply_to_uuid:
                            try:
                                reply_to_message = Message.objects.get(uuid=reply_to_uuid, conversation=existing_conversation, is_deleted=False)
                            except Message.DoesNotExist:
                                pass
                        
                        message = Message.objects.create(
                            conversation=existing_conversation,
                            sender=user,
                            text=message_text if message_text else None,
                            reply_to=reply_to_message,
                            mentions=mentioned_uuids
                        )
                        
                        if message_files:
                            message.files = message_files
                            message.save(update_fields=['files'])
                        
                        existing_conversation.save()  # Update conversation timestamp
                        
                        # Broadcast message to WebSocket
                        # If other participant had deleted, send conversation_received to them instead
                        if other_participant_was_deleted:
                            MessageService.broadcast_conversation_reactivated(
                                existing_conversation, message, [other_user.id]
                            )
                            MessageService.broadcast_message(
                                existing_conversation, message, exclude_user_ids=[other_user.id]
                            )
                        else:
                            MessageService.broadcast_message(existing_conversation, message)
                        
                        # Send notifications (excluding sender)
                        MessageService.send_message_notifications(existing_conversation, message, user)
                
                # Refresh conversation from DB to ensure new message is included
                existing_conversation.refresh_from_db()
                existing_conversation = Conversation.objects.prefetch_related(
                    'participants__user',
                    'messages__sender',
                    'messages__reply_to',
                    'messages__reply_to__sender'
                ).get(uuid=existing_conversation.uuid)
                conv_serializer = ChatSerializer(existing_conversation, context={'request': request})
                response_data = conv_serializer.data
                # Add temp_id if provided in request
                temp_id = data.get('id')
                if temp_id:
                    response_data['temp_id'] = temp_id
                return ResponseBuilder.success('conversation_retrieved', response_data)
            
            conversation = Conversation.objects.create(
                conversation_type='direct_message',
                created_by=user
            )
            
            ConversationParticipant.objects.create(
                conversation=conversation,
                user=user
            )
            ConversationParticipant.objects.create(
                conversation=conversation,
                user=other_user
            )
            
            MessageService.update_unread_count_cache(conversation, user, 0)
            MessageService.update_unread_count_cache(conversation, other_user, 0)
            
            # Send first message if provided
            first_message = None
            messages = data.get('messages', [])
            if messages and len(messages) > 0:
                first_message_data = messages[0]
                # Create and send the first message
                message_text = first_message_data.get('text', '')
                message_files = first_message_data.get('files', [])
                
                if message_text or message_files:
                    # Parse mentions from text
                    mentioned_uuids = MessageService.parse_mentions(message_text, conversation)
                    
                    # Handle reply_to if present
                    reply_to_message = None
                    reply_to_uuid = first_message_data.get('reply_to')
                    if reply_to_uuid:
                        try:
                            reply_to_message = Message.objects.get(uuid=reply_to_uuid, conversation=conversation, is_deleted=False)
                        except Message.DoesNotExist:
                            pass
                    
                    message = Message.objects.create(
                        conversation=conversation,
                        sender=user,
                        text=message_text if message_text else None,
                        reply_to=reply_to_message,
                        mentions=mentioned_uuids
                    )
                    
                    if message_files:
                        message.files = message_files
                        message.save(update_fields=['files'])
                    
                    conversation.save()  # Update conversation timestamp
                    
                    # Broadcast message to WebSocket
                    MessageService.broadcast_message(conversation, message)
                    
                    # Send notifications (excluding sender)
                    MessageService.send_message_notifications(conversation, message, user)
                    
                    first_message = message
                    
                    # Notify the other participant about the new conversation with the first message
                    MessageService.notify_conversation_created(conversation, user)
            
            # Refresh conversation from DB to ensure first message is included
            conversation.refresh_from_db()
            conversation = Conversation.objects.prefetch_related(
                'participants__user',
                'messages__sender',
                'messages__reply_to',
                'messages__reply_to__sender'
            ).get(uuid=conversation.uuid)
            
            conv_serializer = ChatSerializer(conversation, context={'request': request})
            response_data = conv_serializer.data
            # Add temp_id if provided in request
            temp_id = data.get('id')
            if temp_id:
                response_data['temp_id'] = temp_id
            return ResponseBuilder.success('direct_message_created', response_data)
            
        except Exception as e:
            import traceback
            print(f"List conversations error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def create_project_room(data, request):
        """
        Create a project room (group chat).
        """
        try:
            user = request.user
            
            # Check if user has access to project_rooms feature
            from apps.billing.utils import check_feature_access, check_subscription_active
            
            # First check if subscription is active
            is_active, error_message = check_subscription_active(user)
            if not is_active:
                return ResponseBuilder.error('permission_denied', {
                    'message': error_message or 'No active subscription. Please subscribe to use project rooms.',
                    'upgrade_url': '/subscription/plans'
                })
            
            # Check feature access
            if not check_feature_access(user, 'project_rooms'):
                return ResponseBuilder.error('permission_denied', {
                    'message': 'Project rooms feature is not available on your plan. Please upgrade to access this feature.',
                    'upgrade_url': '/subscription/plans'
                })
            
            name = data.get('name')
            user_ids = data.get('user_ids', [])
            
            # Validate serializer
            serializer = CreateProjectRoomSerializer(data=data, context={'request': request})
            if not serializer.is_valid():
                print(f"Create project room validation errors: {serializer.errors}")
                return ResponseBuilder.error('validation', serializer.errors)
            
            # Create project room
            avatar = data.get('avatar')
            conversation = Conversation.objects.create(
                conversation_type='project_room',
                name=name,
                avatar=avatar,
                created_by=user
            )
            
            # Add creator as participant
            ConversationParticipant.objects.create(
                conversation=conversation,
                user=user
            )
            # Initialize cache: new conversation has 0 unread messages
            MessageService.update_unread_count_cache(conversation, user, 0)
            
            # Add other users as participants
            if user_ids:
                users = User.objects.filter(uuid__in=user_ids)
                for user_obj in users:
                    participant, created = ConversationParticipant.objects.get_or_create(
                        conversation=conversation,
                        user=user_obj
                    )
                    # Initialize cache: new conversation has 0 unread messages
                    if created:
                        MessageService.update_unread_count_cache(conversation, user_obj, 0)
            
            # Send first message if provided
            first_message = None
            messages = data.get('messages', [])
            if messages and len(messages) > 0:
                first_message_data = messages[0]
                # Create and send the first message
                message_text = first_message_data.get('text', '')
                message_files = first_message_data.get('files', [])
                
                if message_text or message_files:
                    # Parse mentions from text
                    mentioned_uuids = MessageService.parse_mentions(message_text, conversation)
                    
                    # Handle reply_to if present
                    reply_to_message = None
                    reply_to_uuid = first_message_data.get('reply_to')
                    if reply_to_uuid:
                        try:
                            reply_to_message = Message.objects.get(uuid=reply_to_uuid, conversation=conversation, is_deleted=False)
                        except Message.DoesNotExist:
                            pass
                    
                    message = Message.objects.create(
                        conversation=conversation,
                        sender=user,
                        text=message_text if message_text else None,
                        reply_to=reply_to_message,
                        mentions=mentioned_uuids
                    )
                    
                    if message_files:
                        message.files = message_files
                        message.save(update_fields=['files'])
                    
                    conversation.save()  # Update conversation timestamp
                    
                    # Broadcast message to WebSocket
                    MessageService.broadcast_message(conversation, message)
                    
                    # Send notifications (excluding sender)
                    MessageService.send_message_notifications(conversation, message, user)
                    
                    first_message = message
            
            # Notify other participants about new conversation (if any were added)
            # This will include the first message if it was sent
            if user_ids or first_message:
                MessageService.notify_conversation_created(conversation, user)
            
            # Refresh conversation from DB to ensure first message is included
            conversation.refresh_from_db()
            conversation = Conversation.objects.prefetch_related(
                'participants__user',
                'messages__sender',
                'messages__reply_to',
                'messages__reply_to__sender'
            ).get(uuid=conversation.uuid)
            conv_serializer = ChatSerializer(conversation, context={'request': request})
            response_data = conv_serializer.data
            # Add temp_id if provided in request
            temp_id = data.get('id')
            if temp_id:
                response_data['temp_id'] = temp_id
            return ResponseBuilder.success('project_room_created', response_data)
            
        except Exception as e:
            import traceback
            print(f"Create project room error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def get_conversation_messages(conversation_id, request):
        """
        Get messages for a conversation with cursor-based pagination.
        Returns Chat structure: { id, messages, participants, room, cursor, has_more }
        """
        try:
            user = request.user
            
            conversation = get_object_or_404(Conversation, uuid=conversation_id, is_deleted=False)
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if not participant:
                return ResponseBuilder.error('permission_denied', 'You are not a participant in this conversation')
            
            # Get pagination parameters
            cursor = request.query_params.get('cursor')
            page_size = min(int(request.query_params.get('page_size', 20)), 50)
            
            # Build messages queryset
            messages_queryset = Message.objects.filter(
                conversation=conversation,
                is_deleted=False
            ).select_related('sender', 'reply_to', 'reply_to__sender')
            
            # Filter out messages created before history_cleared_at (if set)
            if participant.history_cleared_at:
                messages_queryset = messages_queryset.filter(
                    created_at__gt=participant.history_cleared_at
                )
            
            # Apply cursor pagination (load newer messages when ordering oldest first)
            if cursor:
                from django.utils.dateparse import parse_datetime
                try:
                    parts = cursor.split('_')
                    if len(parts) == 2:
                        cursor_timestamp = parse_datetime(parts[0])
                        cursor_id = int(parts[1])
                        if cursor_timestamp:
                            messages_queryset = messages_queryset.filter(
                                Q(created_at__gt=cursor_timestamp) |
                                Q(created_at=cursor_timestamp, id__gt=cursor_id)
                            )
                except (ValueError, IndexError):
                    pass
            
            # Order by oldest first (chronological order)
            messages_queryset = messages_queryset.order_by('created_at', 'id')
            
            # Fetch one extra to check if there are more
            messages = list(messages_queryset[:page_size + 1])
            has_more = len(messages) > page_size
            
            if has_more:
                messages = messages[:page_size]
            
            # Generate next cursor for pagination (cursor points to the newest message in this batch)
            next_cursor = None
            if has_more and messages:
                newest_msg = messages[-1]
                next_cursor = f"{newest_msg.created_at.isoformat()}_{newest_msg.id}"
            
            # Serialize messages
            message_serializer = ChatMessageSerializer(messages, many=True, context={'request': request})
            
            # Get conversation participants and room info
            conversation = Conversation.objects.prefetch_related('participants__user').get(uuid=conversation_id)
            participants_serializer = ChatMemberSerializer(conversation.participants.all(), many=True, context={'request': request})
            
            # Build room info
            room_data = None
            if conversation.conversation_type == 'project_room':
                room_data = {
                    'name': conversation.name or ''
                }
                if conversation.avatar:
                    room_data['avatar'] = conversation.avatar
            
            # Mark all messages as read and notify senders
            MessageService.mark_messages_as_read(conversation, user)
            
            # Return Chat structure with pagination info
            return ResponseBuilder.success('messages_retrieved', {
                'id': str(conversation.uuid),
                'messages': message_serializer.data,
                'participants': participants_serializer.data,
                'room': room_data,
                'cursor': next_cursor,
                'has_more': has_more
            })
            
        except Exception as e:
            import traceback
            print(f"List conversations error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def mark_conversation_as_read(conversation_id, request):
        """
        Mark all messages in a conversation as read for the current user.
        Broadcasts read receipts to message senders.
        """
        try:
            user = request.user
            
            # Get conversation
            try:
                conversation = Conversation.objects.get(uuid=conversation_id)
            except Conversation.DoesNotExist:
                return ResponseBuilder.error('conversation_not_found', 'Conversation not found', 404)
            
            # Check if user is a participant
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if not participant:
                return ResponseBuilder.error('not_a_participant', 'You are not a participant in this conversation', 403)
            
            # Mark all messages as read and broadcast to senders
            MessageService.mark_messages_as_read(conversation, user)
            
            return ResponseBuilder.success('messages_marked_as_read', {
                'conversation_id': str(conversation.uuid)
            })
            
        except Exception as e:
            print(f"Mark conversation as read error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    @transaction.atomic
    def send_message(conversation_id, data, request):
        """
        Send a message in a conversation.
        """
        try:
            user = request.user
            
            # Check if user has access to team_chat feature
            from apps.billing.utils import check_feature_access, check_subscription_active, check_storage_quota, increment_storage_usage
            
            # First check if subscription is active
            is_active, error_message = check_subscription_active(user)
            if not is_active:
                return ResponseBuilder.error('permission_denied', {
                    'message': error_message or 'No active subscription. Please subscribe to use team chat.',
                    'upgrade_url': '/subscription/plans'
                })
            
            # Check feature access for team chat
            if not check_feature_access(user, 'team_chat'):
                return ResponseBuilder.error('permission_denied', {
                    'message': 'Team chat feature is not available on your plan. Please upgrade to access this feature.',
                    'upgrade_url': '/subscription/plans'
                })
            
            conversation = get_object_or_404(Conversation, uuid=conversation_id, is_deleted=False)
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if not participant and conversation.conversation_type == 'direct_message':
                participant = ConversationParticipant.objects.create(
                    conversation=conversation,
                    user=user
                )
                MessageService.update_unread_count_cache(conversation, user, 0)
                MessageService.notify_conversation_created(conversation, user)
            elif not participant:
                return ResponseBuilder.error('permission_denied', 'You are not a participant in this conversation')
            
            serializer = SendMessageSerializer(data=data, context={'request': request, 'conversation': conversation})
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            # Check storage quota for file attachments
            # Note: We trust the file size from frontend JSON. Files are uploaded to AWS S3
            files_data = serializer.validated_data.get('files', [])
            if files_data:
                total_file_size = sum(file.get('size', 0) for file in files_data)
                if total_file_size > 0:
                    has_quota, error_message = check_storage_quota(user, total_file_size)
                    if not has_quota:
                        return ResponseBuilder.error('quota_exceeded', {
                            'message': error_message or 'Insufficient storage space for file attachments. Please upgrade your plan.',
                            'upgrade_url': '/subscription/plans'
                        })
            
            reply_to_message = None
            reply_to_uuid = serializer.validated_data.get('reply_to')
            if reply_to_uuid:
                try:
                    reply_to_message = Message.objects.get(uuid=reply_to_uuid, conversation=conversation, is_deleted=False)
                except Message.DoesNotExist:
                    return ResponseBuilder.error('validation', {'reply_to': 'Message not found in this conversation'})
            
            message_text = serializer.validated_data.get('text', '')
            mentioned_uuids = MessageService.parse_mentions(message_text, conversation)
            
            # Check for participants who had deleted the conversation (need reactivation)
            deleted_participants = ConversationParticipant.objects.filter(
                conversation=conversation,
                deleted_at__isnull=False
            ).exclude(user=user)
            
            # Reactivate deleted participants
            reactivated_user_ids = []
            for deleted_participant in deleted_participants:
                deleted_participant.reactivate()
                reactivated_user_ids.append(deleted_participant.user.id)
            
            message = Message.objects.create(
                conversation=conversation,
                sender=user,
                text=message_text,
                reply_to=reply_to_message,
                mentions=mentioned_uuids
            )
            
            # Save files directly to message.files JSONField
            files_data = serializer.validated_data.get('files', [])
            if files_data:
                message.files = files_data
                message.save(update_fields=['files'])
                
                # Increment storage usage for file attachments
                total_file_size = sum(file.get('size', 0) for file in files_data)
                if total_file_size > 0:
                    success, error = increment_storage_usage(user, total_file_size)
                    if not success:
                        print(f"Warning: Failed to increment storage usage for message files: {error}")
            
            conversation.save()
            
            # For users who had deleted the conversation, send conversation_received event
            # For users who hadn't deleted, send regular message_received event
            if reactivated_user_ids:
                MessageService.broadcast_conversation_reactivated(conversation, message, reactivated_user_ids)
            
            MessageService.broadcast_message(conversation, message, exclude_user_ids=reactivated_user_ids)
            MessageService.send_message_notifications(conversation, message, user)
            
            message_serializer = ChatMessageSerializer(message, context={'request': request})
            response_data = message_serializer.data
            # Add temp_id if provided in request
            temp_id = serializer.validated_data.get('id')
            if temp_id:
                response_data['temp_id'] = temp_id
            return ResponseBuilder.success('message_sent', response_data)
            
        except Exception as e:
            import traceback
            print(f"List conversations error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def broadcast_message(conversation, message, exclude_user_ids=None):
        """
        Broadcast message to all WebSocket connections:
        1. To chat room (conversation-specific) - for active participants
        2. To user inboxes (user-specific) - for conversation list updates
        
        Args:
            exclude_user_ids: List of user IDs to exclude from inbox_update (e.g., reactivated users who get conversation_received instead)
        """
        if exclude_user_ids is None:
            exclude_user_ids = []
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            conversation_group_name = f'chat_{conversation.uuid}'
            
            # Get files from JSONField (not a relation)
            files_data = []
            try:
                if hasattr(message, 'files') and message.files:
                    files_data = message.files if isinstance(message.files, list) else []
            except Exception:
                files_data = []
            
            reply_to_data = None
            if message.reply_to:
                reply_to_data = {
                    'id': str(message.reply_to.uuid),
                    'text': message.reply_to.text[:100] + '...' if message.reply_to.text and len(message.reply_to.text) > 100 else message.reply_to.text,
                    'sender': {
                        'id': str(message.reply_to.sender.uuid),
                        'email': message.reply_to.sender.email,
                        'first_name': message.reply_to.sender.first_name or '',
                        'last_name': message.reply_to.sender.last_name or '',
                    },
                    'created_at': message.reply_to.created_at.isoformat(),
                    'is_deleted': message.reply_to.is_deleted,
                }
            
            message_data = {
                'id': str(message.uuid),
                'member_id': str(message.sender.uuid),
                'sender': {
                    'id': str(message.sender.uuid),
                    'email': message.sender.email,
                    'first_name': message.sender.first_name or '',
                    'last_name': message.sender.last_name or '',
                },
                'text': message.text,
                'files': files_data,
                'created_at': message.created_at.isoformat(),
                'status': 'sent',
                'reply_to': reply_to_data,
                'replies_count': 0,
                'mentions': message.mentions or [],
            }
            
            # Broadcast to conversation group (all participants will receive except sender)
            async_to_sync(channel_layer.group_send)(
                conversation_group_name,
                {
                    'type': 'message_received',
                    'message': message_data,
                    'sender_id': message.sender.id,
                    'conversation_id': str(conversation.uuid)
                }
            )
            
            participants = ConversationParticipant.objects.filter(
                conversation=conversation
            ).select_related('user')
            
            message_preview = message.text or ""
            
            if not message_preview and files_data:
                file_count = len(files_data)
                message_preview = f"Sent {file_count} file{'s' if file_count > 1 else ''}"
            elif not message_preview:
                message_preview = "Sent a message"
            
            if len(message_preview) > 100:
                message_preview = message_preview[:100] + '...'
            
            conversation_name = None
            if conversation.conversation_type == 'project_room':
                conversation_name = conversation.name
            
            for participant in participants:
                # Skip users who should receive conversation_received instead
                if participant.user.id in exclude_user_ids:
                    continue
                    
                unread_count = MessageService.get_cached_unread_count(conversation, participant.user)
                
                is_unread = (
                    (participant.last_read_at is None or 
                     message.created_at > participant.last_read_at) and
                    participant.user.id != message.sender.id
                )
                
                if is_unread:
                    unread_count += 1
                    MessageService.update_unread_count_cache(conversation, participant.user, unread_count)
                
                async_to_sync(channel_layer.group_send)(
                    f'user_{participant.user.id}',
                    {
                        'type': 'inbox_update',
                        'conversation_id': str(conversation.uuid), 
                        'conversation_uuid': str(conversation.uuid),
                        'conversation_type': conversation.conversation_type,
                        'conversation_name': conversation_name,
                        'last_message': message_preview,
                        'is_reply': message.reply_to is not None,
                        'sender': {
                            'id': str(message.sender.uuid),
                            'email': message.sender.email,
                            'first_name': message.sender.first_name or '',
                            'last_name': message.sender.last_name or '',
                        },
                        'timestamp': message.created_at.isoformat(),
                        'unread_count': unread_count,
                    }
                )
                    
        except Exception as e:
            print(f"WebSocket broadcast error: {str(e)}")
    
    @staticmethod
    def broadcast_conversation_reactivated(conversation, message, reactivated_user_ids):
        """
        Broadcast conversation_received event to users whose conversation was reactivated.
        This happens when a user sends a message to a conversation that the recipient had deleted.
        """
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            # Get full conversation data with messages filtered by history_cleared_at
            from .serializers import ChatSerializer, ChatMemberSerializer
            
            for user_id in reactivated_user_ids:
                participant = ConversationParticipant.objects.filter(
                    conversation=conversation,
                    user_id=user_id
                ).select_related('user').first()
                
                if not participant:
                    continue
                
                # Get messages visible to this user (after their history_cleared_at)
                messages_queryset = Message.objects.filter(
                    conversation=conversation,
                    is_deleted=False
                ).select_related('sender', 'reply_to', 'reply_to__sender')
                
                if participant.history_cleared_at:
                    messages_queryset = messages_queryset.filter(
                        created_at__gt=participant.history_cleared_at
                    )
                
                messages_queryset = messages_queryset.order_by('created_at', 'id')
                
                # Serialize participants
                participants = ConversationParticipant.objects.filter(
                    conversation=conversation
                ).select_related('user')
                participants_data = ChatMemberSerializer(participants, many=True).data
                
                # Serialize messages
                from .serializers import ChatMessageSerializer
                messages_data = ChatMessageSerializer(messages_queryset, many=True).data
                
                # Build room data
                room_data = None
                if conversation.conversation_type == 'project_room':
                    room_data = {
                        'name': conversation.name or ''
                    }
                    if conversation.avatar:
                        room_data['avatar'] = conversation.avatar
                
                conversation_data = {
                    'id': str(conversation.uuid),
                    'messages': messages_data,
                    'participants': participants_data,
                    'room': room_data,
                }
                
                # Send conversation_received event to this user
                async_to_sync(channel_layer.group_send)(
                    f'user_{user_id}',
                    {
                        'type': 'conversation_received',
                        'conversation': conversation_data,
                        'conversation_id': str(conversation.uuid),
                    }
                )
                
        except Exception as e:
            print(f"WebSocket conversation reactivated broadcast error: {str(e)}")
    
    @staticmethod
    def send_message_notifications(conversation, message, sender):
        """
        Send email notifications to all conversation participants except the sender.
        """
        try:
            participants = ConversationParticipant.objects.filter(
                conversation=conversation
            ).exclude(user=sender).select_related('user')
            
            # Get files from JSONField (not a relation)
            files_data = []
            try:
                if hasattr(message, 'files') and message.files:
                    files_data = message.files if isinstance(message.files, list) else []
            except Exception:
                files_data = []
            
            message_preview = message.text or ""
            if not message_preview and files_data:
                file_count = len(files_data)
                message_preview = f"Sent {file_count} file{'s' if file_count > 1 else ''}"
            elif not message_preview:
                message_preview = "Sent a message"
            
            conversation_name = None
            if conversation.conversation_type == 'project_room':
                conversation_name = conversation.name
            
            frontend_url = getattr(settings, 'FRONTEND_URL', None)
            if not frontend_url:
                frontend_url = getattr(settings, 'BASE_URL', 'https://getpropulse.app')
            
            sender_first_name = sender.first_name or sender.email.split('@')[0]
            
            for participant in participants:
                try:
                    recipient = participant.user
                    recipient_name = recipient.first_name or recipient.email.split('@')[0]
                    
                    send_message_notification_email(
                        recipient_email=recipient.email,
                        recipient_name=recipient_name,
                        sender_first_name=sender_first_name,
                        message_preview=message_preview,
                        conversation_type=conversation.conversation_type,
                        conversation_name=conversation_name,
                        frontend_url=frontend_url
                    )
                except Exception as e:
                    print(f"Failed to send message notification to {participant.user.email}: {str(e)}")
                    
        except Exception as e:
            print(f"Message notification error: {str(e)}")
    
    @staticmethod
    def notify_conversation_created(conversation, creator):
        """
        Notify all participants (except creator) about a new conversation via their inbox WebSocket.
        """
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            # Get all participants (including creator for members list)
            all_participants = ConversationParticipant.objects.filter(
                conversation=conversation
            ).select_related('user')
            
            # Get messages (if any exist)
            messages = conversation.messages.filter(is_deleted=False).select_related('sender', 'reply_to', 'reply_to__sender')[:50]
            
            # Serialize messages
            messages_data = []
            for msg in messages:
                try:
                    files_data = msg.files if hasattr(msg, 'files') and msg.files else []
                except Exception:
                    files_data = []
                reply_to_data = None
                if msg.reply_to:
                    reply_to_data = {
                        'id': str(msg.reply_to.uuid),
                        'text': msg.reply_to.text[:100] + '...' if msg.reply_to.text and len(msg.reply_to.text) > 100 else msg.reply_to.text,
                        'sender': {
                            'id': str(msg.reply_to.sender.uuid),
                            'email': msg.reply_to.sender.email,
                            'first_name': msg.reply_to.sender.first_name or '',
                            'last_name': msg.reply_to.sender.last_name or '',
                        },
                        'created_at': msg.reply_to.created_at.isoformat(),
                        'is_deleted': msg.reply_to.is_deleted,
                    }
                
                messages_data.append({
                    'id': str(msg.uuid),
                    'member_id': str(msg.sender.uuid),
                    'text': '[Message deleted]' if msg.is_deleted else msg.text,
                    'files': [] if msg.is_deleted else files_data,
                    'created_at': msg.created_at.isoformat(),
                    'status': 'sent',
                    'is_edited': msg.is_edited,
                    'edited_at': msg.edited_at.isoformat() if msg.edited_at else None,
                    'is_deleted': msg.is_deleted,
                    'reply_to': reply_to_data,
                    'replies_count': msg.replies.filter(is_deleted=False).count(),
                    'mentions': msg.mentions or [],
                })
            
            # Serialize participants with deleted_at and history_cleared_at
            participants_data = []
            for participant in all_participants:
                user = participant.user
                name = f"{user.first_name} {user.last_name}".strip()
                participants_data.append({
                    'id': str(user.uuid),
                    'email': user.email,
                    'first_name': user.first_name or '',
                    'last_name': user.last_name or '',
                    'avatar': user.avatar or None,
                    'phone': user.phone or None,
                    'name': name if name else user.email,
                    'deleted_at': participant.deleted_at.isoformat() if participant.deleted_at else None,
                    'history_cleared_at': participant.history_cleared_at.isoformat() if participant.history_cleared_at else None,
                })
            
            # Build room info
            room_data = None
            if conversation.conversation_type == 'project_room':
                room_data = {
                    'name': conversation.name or ''
                }
                if conversation.avatar:
                    room_data['avatar'] = conversation.avatar
            
            # Build last_message
            last_message_data = None
            if messages_data:
                last_message_data = messages_data[-1]
            
            # Build full conversation object
            conversation_data = {
                'id': str(conversation.uuid),
                'name': conversation.name,
                'created_by': {
                    'id': str(creator.uuid),
                    'email': creator.email,
                    'first_name': creator.first_name or '',
                    'last_name': creator.last_name or '',
                    'avatar': creator.avatar or None,
                    'phone': creator.phone or None,
                    'name': f"{creator.first_name} {creator.last_name}".strip() or creator.email,
                },
                'participants': participants_data,
                'messages': messages_data,
                'last_message': last_message_data,
                'unread_count': len(messages_data),  # All messages are unread for new conversation
                'room': room_data,
                'created_at': conversation.created_at.isoformat(),
                'updated_at': conversation.updated_at.isoformat(),
                'is_deleted': conversation.is_deleted,
                'deleted_at': conversation.deleted_at.isoformat() if conversation.deleted_at else None,
            }
            
            # Notify each participant (except creator)
            for participant in all_participants.exclude(user=creator):
                async_to_sync(channel_layer.group_send)(
                    f'user_{participant.user.id}',
                    {
                        'type': 'conversation_created',
                        'conversation': conversation_data,
                        'created_by_id': creator.id,
                    }
                )                    
        except Exception as e:
            print(f"Conversation created notification error: {str(e)}")
    
    @staticmethod
    def edit_message(message_id, data, request):
        """
        Edit a message. Only the sender can edit their own messages.
        """
        try:
            user = request.user
            
            message = get_object_or_404(Message, uuid=message_id)
            
            if message.sender.id != user.id:
                return ResponseBuilder.error('permission_denied', 'You can only edit your own messages')
            
            if message.is_deleted:
                return ResponseBuilder.error('validation', 'Cannot edit a deleted message')
            
            new_text = data.get('text', '').strip() if data.get('text') else None
            new_files = data.get('files', None)
            
            # At least text or files must be provided
            if not new_text and not new_files:
                return ResponseBuilder.error('validation', {'text': 'Message text or files are required'})
            
            from django.utils import timezone
            
            # Build list of fields to update
            update_fields = ['is_edited', 'edited_at', 'updated_at']
            
            if new_text:
                message.text = new_text
                update_fields.append('text')
            
            if new_files is not None:
                message.files = new_files
                update_fields.append('files')
            
            message.is_edited = True
            message.edited_at = timezone.now()
            message.save(update_fields=update_fields)
            
            MessageService.broadcast_message_edited(message)
            
            message_serializer = ChatMessageSerializer(message, context={'request': request})
            return ResponseBuilder.success('message_edited', message_serializer.data)
            
        except Exception as e:
            import traceback
            print(f"List conversations error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def delete_message(message_id, request):
        """
        Delete a message (soft delete). Only sender or conversation admin can delete.
        """
        try:
            user = request.user
            
            message = get_object_or_404(Message, uuid=message_id)
            
            if message.is_deleted:
                return ResponseBuilder.error('validation', 'Message already deleted')
            
            is_sender = message.sender.id == user.id
            is_creator = message.conversation.created_by.id == user.id
            
            if not (is_sender or is_creator):
                return ResponseBuilder.error('permission_denied', 'You do not have permission to delete this message')
            
            # Calculate total file size before deletion (soft delete, but we free up quota)
            message_files = message.files or []
            total_file_size = sum(file.get('size', 0) for file in message_files)
            
            from django.utils import timezone
            message.is_deleted = True
            message.deleted_at = timezone.now()
            message.deleted_by = user
            message.save(update_fields=['is_deleted', 'deleted_at', 'deleted_by', 'updated_at'])
            
            # Decrement storage usage for deleted message files
            # Note: This is a soft delete, but we free up quota since files are "deleted" from user's perspective
            if total_file_size > 0:
                from apps.billing.utils import decrement_storage_usage
                success, error = decrement_storage_usage(user, total_file_size)
                if not success:
                    print(f"Warning: Failed to decrement storage usage for deleted message files: {error}")
            
            MessageService.broadcast_message_deleted(message)
            
            return ResponseBuilder.success('message_deleted', {
                'message_id': str(message.uuid),
                'is_deleted': True,
                'deleted_at': message.deleted_at.isoformat()
            })
            
        except Exception as e:
            import traceback
            print(f"List conversations error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    def broadcast_message_edited(message):
        """Broadcast message edit event to chat room"""
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            conversation_group_name = f'chat_{message.conversation.uuid}'
            
            # Build full message object
            reply_to_data = None
            if message.reply_to:
                reply_to_data = {
                    'id': str(message.reply_to.uuid),
                    'text': message.reply_to.text[:100] + '...' if message.reply_to.text and len(message.reply_to.text) > 100 else message.reply_to.text,
                    'sender': {
                        'id': str(message.reply_to.sender.uuid),
                        'email': message.reply_to.sender.email,
                        'first_name': message.reply_to.sender.first_name or '',
                        'last_name': message.reply_to.sender.last_name or '',
                    },
                    'created_at': message.reply_to.created_at.isoformat(),
                    'is_deleted': message.reply_to.is_deleted,
                }
            
            message_data = {
                'id': str(message.uuid),
                'member_id': str(message.sender.uuid),
                'sender': {
                    'id': str(message.sender.uuid),
                    'email': message.sender.email,
                    'first_name': message.sender.first_name or '',
                    'last_name': message.sender.last_name or '',
                },
                'text': message.text,
                'files': message.files if message.files else [],
                'created_at': message.created_at.isoformat(),
                'status': message.status,
                'is_edited': message.is_edited,
                'edited_at': message.edited_at.isoformat() if message.edited_at else None,
                'is_deleted': message.is_deleted,
                'reply_to': reply_to_data,
                'replies_count': message.replies.count() if hasattr(message, 'replies') else 0,
                'mentions': message.mentions or [],
            }
            
            async_to_sync(channel_layer.group_send)(
                conversation_group_name,
                {
                    'type': 'message_edited',
                    'message': message_data,
                    'conversation_id': str(message.conversation.uuid),
                    'edited_by_id': message.sender.id
                }
            )
        except Exception as e:
            print(f"WebSocket message edit broadcast error: {str(e)}")
    
    @staticmethod
    def broadcast_message_deleted(message):
        """Broadcast message deletion event to chat room"""
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            conversation_group_name = f'chat_{message.conversation.uuid}'
            
            deleted_by_id = message.deleted_by.id if message.deleted_by else None
            
            async_to_sync(channel_layer.group_send)(
                conversation_group_name,
                {
                    'type': 'message_deleted',
                    'message_id': str(message.uuid),
                    'conversation_id': str(message.conversation.uuid),
                    'deleted_at': message.deleted_at.isoformat(),
                    'deleted_by': str(message.deleted_by.uuid) if message.deleted_by else None,
                    'deleted_by_id': deleted_by_id  # For filtering in consumer
                }
            )
        except Exception as e:
            print(f"WebSocket message deletion broadcast error: {str(e)}")
    
    @staticmethod
    def mark_message_as_delivered(message, recipient_user):
        """
        Mark a message as delivered when recipient receives it via WebSocket.
        Updates status to 'delivered' if currently 'sent'.
        """
        try:
            if message.status == 'sent':
                message.status = 'delivered'
                message.save(update_fields=['status', 'updated_at'])
                # Broadcast delivery receipt to sender
                MessageService.broadcast_message_delivered(message, recipient_user)
                return True
            return False
        except Exception as e:
            print(f"Mark message as delivered error: {str(e)}")
            return False
    
    @staticmethod
    def broadcast_message_delivered(message, recipient_user):
        """Broadcast message_delivered event to the sender"""
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            # Send to sender's user channel
            async_to_sync(channel_layer.group_send)(
                f'user_{message.sender.id}',
                {
                    'type': 'message_delivered',
                    'message_id': str(message.uuid),
                    'conversation_id': str(message.conversation.uuid),
                    'delivered_to': str(recipient_user.uuid),
                    'delivered_at': timezone.now().isoformat()
                }
            )
        except Exception as e:
            print(f"WebSocket message delivered broadcast error: {str(e)}")
    
    @staticmethod
    def mark_messages_as_read(conversation, user):
        """
        Mark all unread messages in a conversation as read for a user.
        Updates message status to 'read' and broadcasts to senders.
        """
        try:
            from django.utils import timezone
            
            # Get participant
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if not participant:
                return
            
            # Find messages that need to be marked as read
            # Messages where: sender is not this user, and status is not 'read'
            messages_to_update = Message.objects.filter(
                conversation=conversation,
                is_deleted=False
            ).exclude(
                sender=user
            ).exclude(
                status='read'
            )
            
            # Group messages by sender for broadcasting
            senders_to_notify = {}
            for msg in messages_to_update:
                if msg.sender.id not in senders_to_notify:
                    senders_to_notify[msg.sender.id] = {
                        'sender': msg.sender,
                        'message_ids': []
                    }
                senders_to_notify[msg.sender.id]['message_ids'].append(str(msg.uuid))
            
            # Update all messages to 'read'
            messages_to_update.update(status='read')
            
            # Update participant's last_read_at
            participant.last_read_at = timezone.now()
            participant.save(update_fields=['last_read_at'])
            
            # Broadcast read receipts to each sender
            for sender_id, data in senders_to_notify.items():
                MessageService.broadcast_messages_read(
                    conversation=conversation,
                    sender=data['sender'],
                    message_ids=data['message_ids'],
                    read_by=user
                )
            
            # Invalidate unread count cache
            MessageService.invalidate_unread_count_cache(conversation, user)
            
        except Exception as e:
            print(f"Mark messages as read error: {str(e)}")
    
    @staticmethod
    def broadcast_messages_read(conversation, sender, message_ids, read_by):
        """Broadcast message_read event to the sender"""
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            # Send to sender's user channel
            async_to_sync(channel_layer.group_send)(
                f'user_{sender.id}',
                {
                    'type': 'message_read',
                    'conversation_id': str(conversation.uuid),
                    'message_ids': message_ids,
                    'read_by': str(read_by.uuid),
                    'read_at': timezone.now().isoformat()
                }
            )
        except Exception as e:
            print(f"WebSocket messages read broadcast error: {str(e)}")
    
    @staticmethod
    def broadcast_conversation_deleted(conversation, participant_user_ids, deleted_by_user=None):
        """Broadcast conversation deleted event to all participants"""
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            from django.utils import timezone
            
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            deleted_by_uuid = str(deleted_by_user.uuid) if deleted_by_user else None
            deleted_by_id = deleted_by_user.id if deleted_by_user else None
            
            # Broadcast to conversation group
            conversation_group_name = f'chat_{conversation.uuid}'
            async_to_sync(channel_layer.group_send)(
                conversation_group_name,
                {
                    'type': 'conversation_deleted',
                    'conversation_id': str(conversation.uuid),
                    'deleted_by': deleted_by_uuid,
                    'deleted_by_id': deleted_by_id,
                    'deleted_at': timezone.now().isoformat(),
                }
            )
            
            # Also notify each participant via their inbox WebSocket
            for user_id in participant_user_ids:
                async_to_sync(channel_layer.group_send)(
                    f'user_{user_id}',
                    {
                        'type': 'conversation_deleted',
                        'conversation_id': str(conversation.uuid),
                        'deleted_by': deleted_by_uuid,
                        'deleted_by_id': deleted_by_id,
                        'deleted_at': timezone.now().isoformat(),
                    }
                )
        except Exception as e:
            print(f"WebSocket conversation deletion broadcast error: {str(e)}")
    
    @staticmethod
    def notify_member_removed(conversation, removed_member, removed_by):
        """Notify removed member via their inbox WebSocket"""
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            async_to_sync(channel_layer.group_send)(
                f'user_{removed_member.id}',
                {
                    'type': 'member_removed',
                    'conversation_id': str(conversation.uuid),
                    'conversation_uuid': str(conversation.uuid),
                    'conversation_name': conversation.name,
                    'removed_by': {
                        'uuid': str(removed_by.uuid),
                        'email': removed_by.email,
                        'first_name': removed_by.first_name or '',
                        'last_name': removed_by.last_name or '',
                    },
                    'removed_by_id': removed_by.id,
                    'timestamp': conversation.updated_at.isoformat(),
                }
            )
        except Exception as e:
            print(f"Notify member removed error: {str(e)}")
    
    @staticmethod
    def broadcast_member_removed(conversation, removed_member, removed_by):
        """Broadcast member removed event to chat room"""
        try:
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            conversation_group_name = f'chat_{conversation.uuid}'
            
            async_to_sync(channel_layer.group_send)(
                conversation_group_name,
                {
                    'type': 'member_removed',
                    'conversation_id': str(conversation.uuid),
                    'conversation_uuid': str(conversation.uuid),
                    'member': {
                        'uuid': str(removed_member.uuid),
                        'email': removed_member.email,
                        'first_name': removed_member.first_name or '',
                        'last_name': removed_member.last_name or '',
                    },
                    'removed_by': {
                        'uuid': str(removed_by.uuid),
                        'email': removed_by.email,
                        'first_name': removed_by.first_name or '',
                        'last_name': removed_by.last_name or '',
                    },
                    'removed_by_id': removed_by.id,
                }
            )
        except Exception as e:
            print(f"Broadcast member removed error: {str(e)}")
    
    @staticmethod
    def search_messages(conversation_id, request):
        """
        Search messages within a conversation with various filters.
        Supports: text search, sender filter, date range, attachments filter, pagination.
        """
        try:
            user = request.user
            
            conversation = get_object_or_404(Conversation, uuid=conversation_id, is_deleted=False)
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if not participant:
                return ResponseBuilder.error('permission_denied', 'You are not a participant in this conversation')
            
            queryset = Message.objects.filter(
                conversation=conversation,
                is_deleted=False
            ).select_related('sender')
            
            search_query = request.query_params.get('q', '').strip()
            if search_query:
                queryset = queryset.filter(text__icontains=search_query)
            
            sender_uuid = request.query_params.get('sender_uuid')
            if sender_uuid:
                queryset = queryset.filter(sender__uuid=sender_uuid)
            
            # Date range filters
            from_date = request.query_params.get('from_date')
            if from_date:
                from django.utils.dateparse import parse_datetime
                from_datetime = parse_datetime(from_date)
                if from_datetime:
                    queryset = queryset.filter(created_at__gte=from_datetime)
            
            to_date = request.query_params.get('to_date')
            if to_date:
                from django.utils.dateparse import parse_datetime
                to_datetime = parse_datetime(to_date)
                if to_datetime:
                    queryset = queryset.filter(created_at__lte=to_datetime)
            
            has_attachments = request.query_params.get('has_attachments', '').lower()
            if has_attachments == 'true':
                queryset = queryset.filter(files__isnull=False).distinct()
            elif has_attachments == 'false':
                queryset = queryset.filter(files__isnull=True)
            
            total_results = queryset.count()
            
            cursor = request.query_params.get('cursor')
            page_size = min(int(request.query_params.get('page_size', 20)), 50)
            
            if cursor:
                from django.utils.dateparse import parse_datetime
                try:
                    parts = cursor.split('_')
                    if len(parts) == 2:
                        cursor_timestamp = parse_datetime(parts[0])
                        cursor_id = int(parts[1])
                        if cursor_timestamp:
                            queryset = queryset.filter(
                                Q(created_at__lt=cursor_timestamp) |
                                Q(created_at=cursor_timestamp, id__lt=cursor_id)
                            )
                except (ValueError, IndexError):
                    pass
            
            queryset = queryset.order_by('-created_at', '-id')
            
            messages = list(queryset[:page_size + 1])
            has_more = len(messages) > page_size
            
            if has_more:
                messages = messages[:page_size]
            
            next_cursor = None
            if has_more and messages:
                oldest_msg = messages[-1]
                next_cursor = f"{oldest_msg.created_at.isoformat()}_{oldest_msg.id}"
            
            message_serializer = ChatMessageSerializer(messages, many=True, context={'request': request})
            
            return ResponseBuilder.success('messages_search_results', {
                'results': message_serializer.data,
                'cursor': next_cursor,
                'has_more': has_more,
                'total_results': total_results,
                'conversation_id': str(conversation.uuid)
            })
            
        except Exception as e:
            print(f"Message search error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    @transaction.atomic
    def delete_file_from_message(conversation_id, message_id, file_id, request):
        """
        Delete a file from a message.
        """
        try:
            user = request.user
            
            # Verify conversation exists and user is participant
            conversation = get_object_or_404(Conversation, uuid=conversation_id, is_deleted=False)
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if not participant:
                return ResponseBuilder.error('permission_denied', 'You are not a participant in this conversation')
            
            # Verify message exists and belongs to conversation
            message = get_object_or_404(Message, uuid=message_id, conversation=conversation, is_deleted=False)
            
            # Check permissions: sender or conversation creator can delete
            is_sender = message.sender.id == user.id
            is_creator = conversation.created_by.id == user.id
            
            if not (is_sender or is_creator):
                return ResponseBuilder.error('permission_denied', 'You do not have permission to delete this file')
            
            # Files are stored in message.files JSONField
            files_list = message.files or []
            
            # Find and remove the file from the list
            file_found = False
            deleted_file_size = 0
            updated_files = []
            for file_obj in files_list:
                file_obj_id = file_obj.get('id')
                if file_obj_id:
                    if str(file_obj_id) == str(file_id):
                        file_found = True
                        # Get file size before removing it
                        deleted_file_size = file_obj.get('size', 0)
                        # Skip this file (remove it)
                        continue
                updated_files.append(file_obj)
            
            if not file_found:
                return ResponseBuilder.error('not_found', 'File not found in this message')
            
            # Update message with files list (file removed)
            message.files = updated_files
            message.save(update_fields=['files', 'updated_at'])
            
            # Decrement storage usage for the deleted file
            if deleted_file_size > 0:
                from apps.billing.utils import decrement_storage_usage
                success, error = decrement_storage_usage(user, deleted_file_size)
                if not success:
                    print(f"Warning: Failed to decrement storage usage for deleted file: {error}")
            
            return ResponseBuilder.success('file_deleted', {
                'file_id': str(file_id),
                'message_id': str(message.uuid),
                'conversation_id': str(conversation.uuid),
                'message': 'File deleted successfully'
            })
            
        except Exception as e:
            import traceback
            print(f"List conversations error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))
    
    @staticmethod
    @transaction.atomic
    def delete_conversation(conversation_id, request):
        """
        Soft delete a conversation for the current user.
        Sets deleted_at and history_cleared_at on the participant record.
        The conversation remains visible to other participants.
        """
        try:
            user = request.user
            
            conversation = get_object_or_404(Conversation, uuid=conversation_id, is_deleted=False)
            
            # Check if user is a participant (including soft-deleted ones)
            participant = ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).first()
            
            if not participant:
                return ResponseBuilder.error('permission_denied', 'You are not a member of this conversation')
            
            # Check if already deleted for this user
            if participant.deleted_at:
                return ResponseBuilder.error('already_deleted', 'Conversation already deleted')
            
            # Soft delete the conversation for this user
            participant.soft_delete()
            
            # Invalidate cache for this user
            MessageService.invalidate_unread_count_cache(conversation, user)
            
            # Notify only this user's inbox (per-user deletion)
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            channel_layer = get_channel_layer()
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'user_{user.id}',
                    {
                        'type': 'conversation_deleted',
                        'conversation_id': str(conversation_id),
                        'deleted_at': participant.deleted_at.isoformat(),
                        'deleted_by': str(user.uuid),
                        'deleted_by_id': user.id,
                    }
                )
            
            return ResponseBuilder.success('conversation_deleted', {
                'conversation_id': str(conversation_id),
                'is_deleted': True,
                'message': 'Conversation deleted successfully'
            })
            
        except Exception as e:
            import traceback
            print(f"Delete conversation error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', str(e))

