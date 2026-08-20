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


class UnifiedChatConsumer(AsyncWebsocketConsumer):
    """
    Unified WebSocket consumer for all user conversations.
    Connects via user_id and subscribes to all conversations the user is part of.
    """
    
    async def connect(self):
        """Handle WebSocket connection"""
        # Get user_id from URL
        url_user_id = self.scope['url_route']['kwargs']['user_id']
        
        # Get token from query string
        token = self.scope.get('query_string', b'').decode('utf-8').split('token=')[-1].split('&')[0]
        
        if not token:
            await self.close(code=4001)
            return
        
        try:
            user = await self.get_user_from_token(token)
            if not user:
                await self.close(code=4001)
                return
            
            # Validate that URL user_id matches authenticated user
            if str(user.uuid).lower() != str(url_user_id).lower():
                await self.close(code=4003)
                return
            
            self.user = user
            self.user_id = str(user.uuid)
            self.conversation_groups = []
            self.inbox_group = None
            
            # Accept connection immediately to prevent timeout
            await self.accept()
            
            # Get all conversations for this user and subscribe to their groups
            try:
                conversations = await self.get_user_conversations(user)
                
                for conversation in conversations:
                    group_name = f'chat_{conversation.uuid}'
                    await self.channel_layer.group_add(
                        group_name,
                        self.channel_name
                    )
                    self.conversation_groups.append({
                        'group_name': group_name,
                        'conversation_id': str(conversation.uuid)
                    })
                
                # Also subscribe to user-specific inbox group for conversation list updates
                inbox_group = f'user_{user.id}'
                await self.channel_layer.group_add(
                    inbox_group,
                    self.channel_name
                )
                self.inbox_group = inbox_group
            except Exception as e:
                print(f"Error subscribing to conversation groups: {str(e)}")
            
            await self.send(text_data=json.dumps({
                'event_type': 'connection_established',
                'data': {
                    'message': 'Connected to unified chat',
                    'user_id': self.user_id,
                    'conversations_count': len(self.conversation_groups)
                }
            }))
            
        except Exception as e:
            print(f"Unified WebSocket connection error: {str(e)}")
            await self.close(code=4000)
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        # Unsubscribe from all conversation groups
        for conv_group in getattr(self, 'conversation_groups', []):
            await self.channel_layer.group_discard(
                conv_group['group_name'],
                self.channel_name
            )
        
        # Unsubscribe from inbox group
        if hasattr(self, 'inbox_group'):
            await self.channel_layer.group_discard(
                self.inbox_group,
                self.channel_name
            )
    
    async def receive(self, text_data):
        """Handle message received from WebSocket"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            conversation_id = data.get('conversation_id')
            
            if not conversation_id:
                await self.send(text_data=json.dumps({
                    'event_type': 'error',
                    'data': {
                        'message': 'conversation_id is required'
                    }
                }))
                return
            
            if message_type == 'send_message':
                # Validate user is participant
                is_participant = await self.is_participant(conversation_id, self.user)
                if not is_participant:
                    await self.send(text_data=json.dumps({
                        'event_type': 'error',
                        'data': {
                            'message': 'You are not a participant in this conversation',
                            'conversation_id': conversation_id
                        }
                    }))
                    return
                
                if 'message' in data and isinstance(data['message'], dict):
                    message_obj = data['message']
                    text = message_obj.get('text', '').strip() if message_obj.get('text') else None
                    files_data = message_obj.get('files', [])
                    reply_to_uuid = message_obj.get('reply_to')
                else:
                    text = data.get('text', '').strip() if data.get('text') else None
                    files_data = data.get('files', [])
                    reply_to_uuid = data.get('reply_to')
                
                if not text and not files_data:
                    await self.send(text_data=json.dumps({
                        'event_type': 'error',
                        'data': {
                            'message': 'Either text or files must be provided',
                            'conversation_id': conversation_id
                        }
                    }))
                    return
                
                message = await self.save_message(conversation_id, self.user, text, files_data, reply_to_uuid)
                files_data = message.files or []
                
                await self.send_email_notifications(conversation_id, message, self.user)
                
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
                
                conversation_group_name = f'chat_{conversation_id}'
                await self.channel_layer.group_send(
                    conversation_group_name,
                    {
                        'type': 'message_received',
                        'message': message_data,
                        'sender_id': self.user.id,
                        'conversation_id': conversation_id
                    }
                )
                
                await self.broadcast_inbox_update(conversation_id, message, files_data)
            
            elif message_type == 'typing':
                conversation_id = data.get('conversation_id')
                if conversation_id:
                    conversation_group_name = f'chat_{conversation_id}'
                    await self.channel_layer.group_send(
                        conversation_group_name,
                        {
                            'type': 'typing_indicator',
                            'user': {
                                'id': str(self.user.uuid),
                                'email': self.user.email,
                                'first_name': self.user.first_name,
                                'last_name': self.user.last_name,
                            },
                            'user_id': str(self.user.uuid),  # For filtering in consumer
                            'is_typing': data.get('is_typing', False),
                            'conversation_id': conversation_id
                        }
                    )
            
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'event_type': 'error',
                'data': {
                    'message': 'Invalid JSON format'
                }
            }))
        except Exception as e:
            print(f"Unified WebSocket receive error: {str(e)}")
            await self.send(text_data=json.dumps({
                'event_type': 'error',
                'data': {
                    'message': 'An error occurred processing your message'
                }
            }))
    
    # Event handlers - all include event_type and conversation_id
    async def message_received(self, event):
        """Handle message_received event from conversation group"""
        conversation_id = event.get('conversation_id', '')
        message_data = event.get('message', {})
        if not message_data:
            return
        
        message_data = message_data.copy()
        sender_id = event.get('sender_id')
        
        if sender_id and self.user.id == sender_id:
            from django.conf import settings
            allow_sender_receive = getattr(settings, 'ALLOW_SENDER_RECEIVE_OWN_MESSAGES', False)
            if not allow_sender_receive:
                return
        
        # Get message object and mark as delivered
        message_obj = await self.get_message_by_uuid(message_data.get('id'))
        
        if message_obj:
            # Mark message as delivered and notify sender
            await self.mark_message_delivered(message_obj, self.user)
            message_data['status'] = 'delivered'
        else:
            message_data['status'] = 'delivered'
        
        await self.send(text_data=json.dumps({
            'event_type': 'message_received',
            'data': {
                'message': message_data,
                'conversation_id': conversation_id
            }
        }))
    
    async def message_delivered(self, event):
        """Handle message_delivered event - notify sender that recipient received the message"""
        await self.send(text_data=json.dumps({
            'event_type': 'message_delivered',
            'data': {
                'message_id': event.get('message_id'),
                'conversation_id': event.get('conversation_id'),
                'delivered_to': event.get('delivered_to'),
                'delivered_at': event.get('delivered_at')
            }
        }))
    
    async def message_read(self, event):
        """Handle message_read event - notify sender that recipient read the messages"""
        await self.send(text_data=json.dumps({
            'event_type': 'message_read',
            'data': {
                'conversation_id': event.get('conversation_id'),
                'message_ids': event.get('message_ids', []),
                'read_by': event.get('read_by'),
                'read_at': event.get('read_at')
            }
        }))
    
    async def typing_indicator(self, event):
        """Handle typing indicator event"""
        # Skip if current user is the one typing
        typing_user_id = event.get('user_id') or (event.get('user', {}).get('id') if isinstance(event.get('user'), dict) else None)
        if typing_user_id and str(typing_user_id).lower() == str(self.user.uuid).lower():
            return
        
        await self.send(text_data=json.dumps({
            'event_type': 'typing',
            'data': {
                'user': event['user'],
                'is_typing': event['is_typing'],
                'conversation_id': event.get('conversation_id', '')
            }
        }))
    
    async def message_edited(self, event):
        """Handle message edited event"""
        # Skip if current user is the one who edited
        edited_by_id = event.get('edited_by_id')
        if edited_by_id and self.user.id == edited_by_id:
            return
        
        await self.send(text_data=json.dumps({
            'event_type': 'message_edited',
            'data': {
                'message': event.get('message'),
                'conversation_id': event.get('conversation_id', '')
            }
        }))
    
    async def message_deleted(self, event):
        """Handle message deleted event"""
        # Skip if current user is the one who deleted
        deleted_by_id = event.get('deleted_by_id')
        deleted_by_uuid = event.get('deleted_by')
        if deleted_by_id and self.user.id == deleted_by_id:
            return
        if deleted_by_uuid and str(deleted_by_uuid).lower() == str(self.user.uuid).lower():
            return
        
        await self.send(text_data=json.dumps({
            'event_type': 'message_deleted',
            'data': {
                'message_id': event['message_id'],
                'conversation_id': event.get('conversation_id', ''),
                'deleted_at': event.get('deleted_at'),
                'deleted_by': event.get('deleted_by')
            }
        }))
    
    async def member_added(self, event):
        """Handle member added event"""
        # Skip if current user is the one who added the member
        added_by = event.get('added_by', {})
        added_by_uuid = added_by.get('uuid') if isinstance(added_by, dict) else added_by
        if added_by_uuid and str(added_by_uuid).lower() == str(self.user.uuid).lower():
            return
        
        await self.send(text_data=json.dumps({
            'event_type': 'member_added',
            'data': {
                'conversation_id': event.get('conversation_uuid', '') or event.get('conversation_id', ''),
                'participants': event.get('participants'),
                'added_by': event.get('added_by')
            }
        }))
    
    async def member_removed(self, event):
        """Handle member removed event"""
        # Skip if current user is the one who removed the member
        removed_by_id = event.get('removed_by_id')
        if removed_by_id and self.user.id == removed_by_id:
            return
        # Fallback to UUID check
        removed_by = event.get('removed_by', {})
        removed_by_uuid = removed_by.get('uuid') if isinstance(removed_by, dict) else removed_by
        if removed_by_uuid and str(removed_by_uuid).lower() == str(self.user.uuid).lower():
            return
        
        await self.send(text_data=json.dumps({
            'event_type': 'member_removed',
            'data': {
                'conversation_id': event.get('conversation_id') or event.get('conversation_uuid', ''),
                'member': event.get('member'),
                'removed_by': event.get('removed_by')
            }
        }))
    
    async def conversation_deleted(self, event):
        """Handle conversation deleted event"""
        # Skip if current user is the one who deleted
        deleted_by_id = event.get('deleted_by_id')
        if deleted_by_id and self.user.id == deleted_by_id:
            return
        # Fallback to UUID check
        deleted_by_uuid = event.get('deleted_by')
        if deleted_by_uuid and str(deleted_by_uuid).lower() == str(self.user.uuid).lower():
            return
        
        await self.send(text_data=json.dumps({
            'event_type': 'conversation_deleted',
            'data': {
                'conversation_id': event.get('conversation_id', '')
            }
        }))
    
    # Inbox event handlers (from user_{user_id} group)
    async def inbox_update(self, event):
        """Handle inbox update event"""
        # Skip if current user is the sender
        sender = event.get('sender', {})
        sender_uuid = sender.get('id') if isinstance(sender, dict) else sender
        if sender_uuid and str(sender_uuid).lower() == str(self.user.uuid).lower():
            return
        
        await self.send(text_data=json.dumps({
            'event_type': 'inbox_update',
            'data': {
                'conversation_id': event.get('conversation_id') or event.get('conversation_uuid', ''),
                'conversation_type': event.get('conversation_type'),
                'conversation_name': event.get('conversation_name'),
                'last_message': event.get('last_message'),
                'is_reply': event.get('is_reply'),
                'sender': event.get('sender'),
                'timestamp': event.get('timestamp'),
                'unread_count': event.get('unread_count', 0)
            }
        }))
    
    async def conversation_created(self, event):
        """Handle conversation created event"""
        # Get conversation data
        conversation_data = event.get('conversation', {})
        conversation_id = conversation_data.get('id', '') if conversation_data else ''
        
        # Skip if current user is the creator
        created_by_id = event.get('created_by_id')
        if created_by_id and self.user.id == created_by_id:
            # Still subscribe to the conversation group though
            if conversation_id:
                group_name = f'chat_{conversation_id}'
                await self.channel_layer.group_add(
                    group_name,
                    self.channel_name
                )
                self.conversation_groups.append({
                    'group_name': group_name,
                    'conversation_id': conversation_id
                })
            return
        
        # Subscribe to new conversation group
        if conversation_id:
            group_name = f'chat_{conversation_id}'
            await self.channel_layer.group_add(
                group_name,
                self.channel_name
            )
            self.conversation_groups.append({
                'group_name': group_name,
                'conversation_id': conversation_id
            })
        
        await self.send(text_data=json.dumps({
            'event_type': 'conversation_created',
            'data': {
                'conversation': conversation_data
            }
        }))
    
    async def conversation_received(self, event):
        """
        Handle conversation_received event - sent when a conversation is reactivated.
        This happens when someone sends a message to a conversation the user had deleted.
        """
        conversation_id = event.get('conversation_id', '')
        
        # Subscribe to the conversation group
        if conversation_id:
            group_name = f'chat_{conversation_id}'
            await self.channel_layer.group_add(
                group_name,
                self.channel_name
            )
            self.conversation_groups.append({
                'group_name': group_name,
                'conversation_id': conversation_id
            })
        
        await self.send(text_data=json.dumps({
            'event_type': 'conversation_received',
            'data': {
                'conversation': event.get('conversation'),
                'conversation_id': conversation_id
            }
        }))
    
    # Helper methods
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
    def get_user_conversations(self, user):
        """Get all conversations where user is a participant"""
        from django.db.models import OuterRef, Exists
        
        # Get unique conversations where user is a participant
        conversations = Conversation.objects.filter(
            participants__user=user,
            is_deleted=False
        ).distinct()
        
        return list(conversations)
    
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
        """Save message to database"""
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
            files=files_data or []
        )
        
        conversation.save()
        return message
    
    @database_sync_to_async
    def send_email_notifications(self, conversation_id, message, sender):
        """Send email notifications"""
        try:
            from ..api.service import MessageService
            conversation = Conversation.objects.get(uuid=conversation_id)
            MessageService.send_message_notifications(conversation, message, sender)
        except Exception as e:
            print(f"WebSocket email notification error: {str(e)}")
    
    async def broadcast_inbox_update(self, conversation_id, message, files_data):
        """Broadcast inbox update"""
        try:
            conversation = await self.get_conversation(conversation_id)
            participants = await self.get_conversation_participants(conversation)
            
            message_preview = message.text or ""
            
            if not message_preview and files_data:
                file_count = len(files_data)
                message_preview = f"Sent {file_count} file{'s' if file_count > 1 else ''}"
            elif not message_preview:
                message_preview = "Sent a message"
            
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
    
    @database_sync_to_async
    def mark_message_delivered(self, message, recipient_user):
        """Mark message as delivered when recipient receives via WebSocket"""
        from ..api.service import MessageService
        return MessageService.mark_message_as_delivered(message, recipient_user)

