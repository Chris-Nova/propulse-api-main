"""
ASGI config for propulse project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/asgi/
"""

import os
from django.core.asgi import get_asgi_application
from django.conf import settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'propulse.settings.development')

# Initialize Django ASGI application early to ensure the AppRegistry
# is populated before importing code that may import ORM models.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from channels.security.websocket import AllowedHostsOriginValidator
from apps.messages.routing import websocket_urlpatterns

# Custom middleware to log and fix origin before validation
class OriginLoggingMiddleware:
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope['type'] == 'websocket':
            # If origin is missing, set it based on host
            headers = dict(scope.get('headers', []))
            origin = headers.get(b'origin', b'').decode('utf-8') if b'origin' in headers else None
            host = headers.get(b'host', b'').decode('utf-8') if b'host' in headers else None
            
            if not origin and host:
                hostname = host.split(':')[0]
                if hostname in getattr(settings, 'ALLOWED_HOSTS', []):
                    # Convert headers list to dict, modify, convert back
                    headers_list = list(scope.get('headers', []))
                    headers_list.append((b'origin', f'https://{hostname}'.encode()))
                    scope['headers'] = headers_list
        
        return await self.app(scope, receive, send)

application = ProtocolTypeRouter({
    # Django's ASGI application to handle traditional HTTP requests
    "http": django_asgi_app,
    
    # WebSocket handler with logging and origin validation
    "websocket": OriginLoggingMiddleware(
        AllowedHostsOriginValidator(
            AuthMiddlewareStack(
                URLRouter(websocket_urlpatterns)
            )
        )
    ),
})
