from django.urls import re_path
from .consumers.unified_chat_consumer import UnifiedChatConsumer

websocket_urlpatterns = [
    # Unified Chat WebSocket - connects via user_id, subscribes to all user conversations
    # URL format: wss://api.getpropulse.app/ws/{user_id}/?token=<jwt_token>
    re_path(r'ws/(?P<user_id>[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/$', UnifiedChatConsumer.as_asgi()),
]

