import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from jwt import decode as jwt_decode
from django.conf import settings
from urllib.parse import parse_qs

User = get_user_model()


class InboxConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time inbox/conversation list updates.
    Subscribes to user-specific channel group to receive updates about all conversations.
    Supports filtering: all, direct_message, project_room/room, unread
    """
    
    async def connect(self):
        """Handle WebSocket connection"""
        # Debug: Print origin and headers
        origin = self.scope.get('headers', {}).get(b'origin', b'').decode('utf-8') if isinstance(self.scope.get('headers', {}), dict) else None
        if not origin:
            # Try getting from headers list
            headers = dict(self.scope.get('headers', []))
            origin = headers.get(b'origin', b'').decode('utf-8') if b'origin' in headers else None
        
        query_string = self.scope.get('query_string', b'').decode('utf-8')
        query_params = parse_qs(query_string)
        
        token_list = query_params.get('token', [])
        if not token_list:
            await self.close(code=4001)  # 4001 = Unauthorized
            return
        token = token_list[0]
        
        filter_list = query_params.get('filter', ['all'])
        self.filter_type = filter_list[0] if filter_list else 'all'
        
        valid_filters = ['all', 'direct_message', 'project_room', 'room', 'unread']
        if self.filter_type not in valid_filters:
            self.filter_type = 'all'
        
        if self.filter_type == 'room':
            self.filter_type = 'project_room'
        
        try:
            user = await self.get_user_from_token(token)
            if not user:
                await self.close(code=4001)  # 4001 = Unauthorized
                return
            
            self.user = user
            
            self.group_name = f'user_{self.user.id}'
            await self.channel_layer.group_add(
                self.group_name,
                self.channel_name
            )
            
            await self.accept()
            
            await self.send(text_data=json.dumps({
                'type': 'connection_established',
                'message': 'Inbox connection established',
                'filter': self.filter_type
            }))
            
        except Exception as e:
            print(f"Inbox WebSocket connection error: {str(e)}")
            await self.close()
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )
    
    async def receive(self, text_data):
        """Handle messages from client (e.g., filter changes)"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'change_filter':
                # Allow client to change filter dynamically
                new_filter = data.get('filter', 'all')
                valid_filters = ['all', 'direct_message', 'project_room', 'room', 'unread']
                if new_filter in valid_filters:
                    if new_filter == 'room':
                        new_filter = 'project_room'
                    self.filter_type = new_filter
                    await self.send(text_data=json.dumps({
                        'type': 'filter_changed',
                        'filter': self.filter_type
                    }))
        except json.JSONDecodeError:
            pass
    
    def _should_send_update(self, event):
        """Check if update should be sent based on current filter"""
        if self.filter_type == 'all':
            return True
        
        conversation_type = event.get('conversation_type')
        unread_count = event.get('unread_count', 0)
        
        if self.filter_type == 'direct_message':
            return conversation_type == 'direct_message'
        elif self.filter_type == 'project_room':
            return conversation_type == 'project_room'
        elif self.filter_type == 'unread':
            
            return True
        
        return True
    
    async def inbox_update(self, event):
        """Handler for inbox_update events from channel layer"""
        # Apply filter before sending
        if not self._should_send_update(event):
            return
        
        # For unread filter, check if conversation should be shown
        if self.filter_type == 'unread':
            unread_count = event.get('unread_count', 0)
            # If unread_count is 0 and filter is unread, send a removal signal
            if unread_count == 0:
                await self.send(text_data=json.dumps({
                    'type': 'inbox_remove',
                    'conversation_uuid': event.get('conversation_uuid'),
                }))
                return
        
        await self.send(text_data=json.dumps({
            'type': 'inbox_update',
            'conversation_uuid': event.get('conversation_uuid'),
            'conversation_type': event.get('conversation_type'),
            'conversation_name': event.get('conversation_name'),
            'last_message': event.get('last_message'),
            'is_reply': event.get('is_reply', False),
            'sender': event.get('sender'),
            'timestamp': event.get('timestamp'),
            'unread_count': event.get('unread_count', 0),
        }))
    
    async def conversation_created(self, event):
        """Handler for new conversation creation events"""
        # Apply filter before sending
        if not self._should_send_update(event):
            return
        
        await self.send(text_data=json.dumps({
            'type': 'conversation_created',
            'conversation_id': event.get('conversation_id'),
            'conversation_type': event.get('conversation_type'),
            'conversation_name': event.get('conversation_name'),
            'messages': event.get('messages', []),
            'participants': event.get('participants', []),
            'room': event.get('room'),
            'created_by': event.get('created_by'),
            'timestamp': event.get('timestamp'),
        }))
    
    async def member_removed(self, event):
        """Handler for member removed events"""
        await self.send(text_data=json.dumps({
            'type': 'member_removed',
            'conversation_uuid': event.get('conversation_uuid'),
            'conversation_name': event.get('conversation_name'),
            'removed_by': event.get('removed_by'),
            'timestamp': event.get('timestamp'),
        }))
    
    async def conversation_deleted(self, event):
        """Handler for conversation deleted events"""
        await self.send(text_data=json.dumps({
            'type': 'conversation_deleted',
            'conversation_id': event.get('conversation_id'),
        }))
    
    async def message_delivered(self, event):
        """Handler for message delivered events - notify sender"""
        await self.send(text_data=json.dumps({
            'type': 'message_delivered',
            'message_id': event.get('message_id'),
            'conversation_id': event.get('conversation_id'),
            'delivered_to': event.get('delivered_to'),
            'delivered_at': event.get('delivered_at'),
        }))
    
    async def message_read(self, event):
        """Handler for message read events - notify sender"""
        await self.send(text_data=json.dumps({
            'type': 'message_read',
            'conversation_id': event.get('conversation_id'),
            'message_ids': event.get('message_ids', []),
            'read_by': event.get('read_by'),
            'read_at': event.get('read_at'),
        }))
    
    @database_sync_to_async
    def get_user_from_token(self, token):
        """Get user from JWT token"""
        try:
            UntypedToken(token)
            decoded_data = jwt_decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            user_id = decoded_data.get('user_id')
            if user_id:
                user = User.objects.get(id=user_id)
                return user
        except (InvalidToken, TokenError, User.DoesNotExist):
            return None
        except Exception as e:
            print(f"Token validation error: {str(e)}")
            return None
        return None

