from django.apps import AppConfig


class MessagesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.messages'
    label = 'chat_messages'  # Changed to avoid conflict with Django's built-in messages app
    
    def ready(self):
        """Import admin when app is ready"""
        try:
            import apps.messages.admin  # noqa
        except ImportError:
            pass