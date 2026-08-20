import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from jwt import decode as jwt_decode
from django.conf import settings
from ..models import Conversation, Message, ConversationParticipant

User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time messaging.
    Handles connecting to conversations, sending/receiving messages.
    """
    
    async def connect(self):
        """Handle WebSocket connection"""
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.conversation_group_name = f'chat_{self.conversation_id}'
        
        token = self.scope.get('query_string', b'').decode('utf-8').split('token=')[-1].split('&')[0]
        
        if not token:
            await self.close()
            return
        
        try:
            user = await self.get_user_from_token(token)
            if not user:
                await self.close()
                return
            
            self.user = user
            
            is_participant = await self.is_participant(self.conversation_id, user)
            if not is_participant:
                await self.close()
                return
            
            await self.channel_layer.group_add(
                self.conversation_group_name,
                self.channel_name
            )
            
            await self.accept()
            
            await self.send(text_data=json.dumps({
                'type': 'connection_established',
                'message': 'Connected to conversation',
                'conversation_id': str(self.conversation_id)
            }))
            
        except Exception as e:
            print(f"WebSocket connection error: {str(e)}")
            await self.close()
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        await self.channel_layer.group_discard(
            self.conversation_group_name,
            self.channel_name
        )
    
    async def receive(self, text_data):
        """Handle message received from WebSocket"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'send_message':
                if 'message' in data and isinstance(data['message'], dict):
                    # Structured ChatMessage format
                    message_obj = data['message']
                    text = message_obj.get('text', '').strip() if message_obj.get('text') else None
                    files_data = message_obj.get('files', [])
                    reply_to_uuid = message_obj.get('reply_to')
                else:
                    # Simple format (backward compatible)
                    text = data.get('text', '').strip() if data.get('text') else None
                    files_data = data.get('files', [])
                    reply_to_uuid = data.get('reply_to')
                
                if not text and not files_data:
                    await self.send(text_data=json.dumps({
                        'type': 'error',
                        'message': 'Either text or files must be provided'
                    }))
                    return
                
                message = await self.save_message(self.conversation_id, self.user, text, files_data, reply_to_uuid)
                # Files are now stored in message.files JSONField
                files_data = message.files or []
                await self.send_email_notifications(self.conversation_id, message, self.user)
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
                    'text': message.text,
                    'files': files_data,
                    'created_at': message.created_at.isoformat(),
                    'status': 'sent',
                    'sender': {
                        'id': str(message.sender.uuid),
                        'email': message.sender.email,
                        'first_name': message.sender.first_name or '',
                        'last_name': message.sender.last_name or '',
                    },
                    'reply_to': reply_to_data,
                    'replies_count': 0,
                    'mentions': message.mentions or [],
                }
                
                await self.channel_layer.group_send(
                    self.conversation_group_name,
                    {
                        'type': 'chat_message',
                        'message': message_data,
                        'sender_id': self.user.id  
                    }
                )
                
                await self.broadcast_inbox_update(message, files_data)
            
            elif message_type == 'typing':
                await self.channel_layer.group_send(
                    self.conversation_group_name,
                    {
                        'type': 'typing_indicator',
                        'user': {
                            'id': str(self.user.uuid),
                            'email': self.user.email,
                            'first_name': self.user.first_name,
                            'last_name': self.user.last_name,
                        },
                        'is_typing': data.get('is_typing', False)
                    }
                )
            
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON format'
            }))
        except Exception as e:
            print(f"WebSocket receive error: {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'An error occurred processing your message'
            }))
    
    async def chat_message(self, event):
        """Send message to WebSocket"""
        # Compute status for the current user (self.user)
        message_data = event['message'].copy()
        sender_id = event.get('sender_id')
        
        # Get message object to check status
        message_obj = await self.get_message_by_uuid(message_data.get('id'))
        
        # Set status based on user and read state
        if sender_id and self.user.id == sender_id:
            # Sender sees their message as 'sent' (status from model)
            message_data['status'] = getattr(message_obj, 'status', 'sent') if message_obj else 'sent'
        else:
            # For recipients, compute status based on read state
            if message_obj:
                is_read = await self.is_message_read_by_user(message_obj, self.user)
                message_data['status'] = 'read' if is_read else 'delivered'
            else:
                message_data['status'] = 'delivered'
        
        await self.send(text_data=json.dumps({
            'type': 'message_received',
            'message': message_data,
            'conversation_id': str(self.conversation_id)
        }))
    
    async def typing_indicator(self, event):
        """Send typing indicator to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'user': event['user'],
            'is_typing': event['is_typing']
        }))
    
    async def message_edited(self, event):
        """Send message edited event to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'message_edited',
            'message': event.get('message'),
            'conversation_id': event.get('conversation_id')
        }))
    
    async def message_deleted(self, event):
        """Send message deleted event to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'message_deleted',
            'message_id': event['message_id'],
            'conversation_id': event.get('conversation_id'),
            'deleted_at': event.get('deleted_at'),
            'deleted_by': event.get('deleted_by')
        }))
    
    async def member_added(self, event):
        """Send member added event to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'member_added',
            'conversation_uuid': event['conversation_uuid'],
            'participants': event.get('participants'),
            'added_by': event['added_by']
        }))
    
    async def member_removed(self, event):
        """Send member removed event to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'member_removed',
            'conversation_uuid': event['conversation_uuid'],
            'member': event['member'],
            'removed_by': event['removed_by']
        }))
    
    async def conversation_deleted(self, event):
        """Send conversation deleted event to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'conversation_deleted',
            'conversation_id': event['conversation_id'],
        }))
    
    @database_sync_to_async
    def get_user_from_token(self, token):
        """Get user from JWT token"""
        try:
            UntypedToken(token)
            decoded_data = jwt_decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            user_id = decoded_data.get('user_id')
            if user_id:
                return User.objects.get(id=user_id)
        except (InvalidToken, TokenError, User.DoesNotExist) as e:
            print(f"Token validation error: {str(e)}")
            return None
        return None
    
    @database_sync_to_async
    def is_participant(self, conversation_id, user):
        """Check if user is a participant in the conversation"""
        try:
            conversation = Conversation.objects.get(uuid=conversation_id)
            return ConversationParticipant.objects.filter(
                conversation=conversation,
                user=user
            ).exists()
        except Conversation.DoesNotExist:
            return False
    
    @database_sync_to_async
    def save_message(self, conversation_id, user, text, files_data=None, reply_to_uuid=None):
        """Save message to database - files are stored in message.files JSONField"""
        from ..api.service import MessageService
        conversation = Conversation.objects.get(uuid=conversation_id)
        
        reply_to_message = None
        if reply_to_uuid:
            try:
                reply_to_message = Message.objects.get(uuid=reply_to_uuid, conversation=conversation, is_deleted=False)
            except Message.DoesNotExist:
                pass
        
        mentioned_uuids = MessageService.parse_mentions(text or '', conversation)
        
        message = Message.objects.create(
            conversation=conversation,
            sender=user,
            text=text,
            reply_to=reply_to_message,
            mentions=mentioned_uuids,
            files=files_data or []  # Save files directly to JSONField
        )
        
        conversation.save()
        return message
    
    
    @database_sync_to_async
    def send_email_notifications(self, conversation_id, message, sender):
        """Send email notifications to conversation participants"""
        try:
            from ..api.service import MessageService
            conversation = Conversation.objects.get(uuid=conversation_id)
            MessageService.send_message_notifications(conversation, message, sender)
        except Exception as e:
            # Don't fail websocket if email fails
            print(f"WebSocket email notification error: {str(e)}")
    
    async def broadcast_inbox_update(self, message, files_data):
        """Broadcast inbox update to all participants for conversation list updates"""
        try:
            conversation = await self.get_conversation(self.conversation_id)
            participants = await self.get_conversation_participants(conversation)
            
            message_preview = message.text or ""
            
            if not message_preview and files_data:
                file_count = len(files_data)
                message_preview = f"Sent {file_count} file{'s' if file_count > 1 else ''}"
            elif not message_preview:
                message_preview = "Sent a message"
            
            # Truncate preview if too long
            if len(message_preview) > 100:
                message_preview = message_preview[:100] + '...'
            
            conversation_name = conversation.name if conversation.conversation_type == 'project_room' else None
            
            for participant in participants:
                is_unread = (
                    (participant.last_read_at is None or 
                     message.created_at > participant.last_read_at) and
                    participant.user.id != message.sender.id
                )
                
                await self.channel_layer.group_send(
                    f'user_{participant.user.id}',
                    {
                        'type': 'inbox_update',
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
                        'unread_count': 1 if is_unread else 0,
                    }
                )
        except Exception as e:
            # Don't fail websocket if inbox update fails
            print(f"WebSocket inbox update error: {str(e)}")
    
    @database_sync_to_async
    def get_conversation(self, conversation_id):
        """Get conversation by UUID"""
        return Conversation.objects.get(uuid=conversation_id)
    
    @database_sync_to_async
    def get_conversation_participants(self, conversation):
        """Get all participants for a conversation"""
        return list(ConversationParticipant.objects.filter(
            conversation=conversation
        ).select_related('user'))
    
    @database_sync_to_async
    def is_message_read_by_user(self, message, user):
        """Check if message is read by a specific user"""
        return message.is_read_by(user)
    
    @database_sync_to_async
    def get_message_by_uuid(self, message_uuid):
        """Get message by UUID"""
        try:
            return Message.objects.get(uuid=message_uuid)
        except Message.DoesNotExist:
            return None

