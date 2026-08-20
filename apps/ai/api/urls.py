from django.urls import path
from .views import ClaudeChatView

urlpatterns = [
    path("chat/", ClaudeChatView.as_view(), name="ai-chat"),
]
