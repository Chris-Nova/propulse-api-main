from django.urls import path
from .views import (
    ConversationView,
    ConversationMessagesView,
    SendMessageView,
    EditMessageView,
    DeleteMessageView,
    DeleteConversationView,
    DeleteFileView,
    SearchMessagesView,
    MarkAsReadView,
)

app_name = 'messages'

urlpatterns = [
    path('conversations', ConversationView.as_view(), name='list-create-conversations'),
    path('conversations/<uuid:conversation_id>/delete', DeleteConversationView.as_view(), name='delete-conversation'),
    path('conversations/<uuid:conversation_id>/history', ConversationMessagesView.as_view(), name='conversation-messages-history'),
    path('conversations/<uuid:conversation_id>/search', SearchMessagesView.as_view(), name='search-messages'),
    path('conversations/<uuid:conversation_id>/read', MarkAsReadView.as_view(), name='mark-as-read'),
    path('conversations/<uuid:conversation_id>/message', SendMessageView.as_view(), name='send-message'),
    path('conversations/<uuid:conversation_id>/message/<uuid:message_id>', EditMessageView.as_view(), name='edit-message'),
    path('conversations/<uuid:conversation_id>/message/<uuid:message_id>/delete', DeleteMessageView.as_view(), name='delete-message'),
    path('conversations/<uuid:conversation_id>/message/<uuid:message_id>/file/<uuid:file_id>', DeleteFileView.as_view(), name='delete-file'),
]

