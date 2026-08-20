from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from .serializers import SendMessageSerializer, CreateConversationSerializer
from .service import MessageService
from apps.common.response_utils import server_error_response
import traceback


class ConversationView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CreateConversationSerializer
    
    def get(self, request):
        """List all conversations"""
        try:
            result = MessageService.list_conversations(request)
            return result.to_response()
        except Exception:
            print(f"List conversations error: {traceback.format_exc()}")
            return server_error_response()
    
    def post(self, request):
        """Create a conversation (unified endpoint for direct_message or project_room)"""
        try:
            result = MessageService.create_conversation(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Create conversation error: {traceback.format_exc()}")
            return server_error_response()


class ConversationMessagesView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def get(self, request, conversation_id):
        try:
            result = MessageService.get_conversation_messages(conversation_id, request)
            return result.to_response()
        except Exception:
            print(f"Get conversation messages error: {traceback.format_exc()}")
            return server_error_response()


class SendMessageView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SendMessageSerializer
    
    def post(self, request, conversation_id):
        try:
            result = MessageService.send_message(conversation_id, request.data, request)
            return result.to_response()
        except Exception:
            print(f"Send message error: {traceback.format_exc()}")
            return server_error_response()


class DeleteFileView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def delete(self, request, conversation_id, message_id, file_id):
        """Delete a file from a message"""
        try:
            result = MessageService.delete_file_from_message(conversation_id, message_id, file_id, request)
            return result.to_response()
        except Exception:
            print(f"Delete file error: {traceback.format_exc()}")
            return server_error_response()


class EditMessageView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def patch(self, request, conversation_id, message_id):
        """Edit a message"""
        try:
            result = MessageService.edit_message(message_id, request.data, request)
            return result.to_response()
        except Exception:
            print(f"Edit message error: {traceback.format_exc()}")
            return server_error_response()


class DeleteMessageView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def delete(self, request, conversation_id, message_id):
        """Delete a message"""
        try:
            result = MessageService.delete_message(message_id, request)
            return result.to_response()
        except Exception:
            print(f"Delete message error: {traceback.format_exc()}")
            return server_error_response()


class DeleteConversationView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def delete(self, request, conversation_id):
        try:
            result = MessageService.delete_conversation(conversation_id, request)
            return result.to_response()
        except Exception:
            print(f"Delete conversation error: {traceback.format_exc()}")
            return server_error_response()


class SearchMessagesView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def get(self, request, conversation_id):
        try:
            result = MessageService.search_messages(conversation_id, request)
            return result.to_response()
        except Exception:
            print(f"Search messages error: {traceback.format_exc()}")
            return server_error_response()


class MarkAsReadView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def post(self, request, conversation_id):
        """Mark all messages in a conversation as read"""
        try:
            result = MessageService.mark_conversation_as_read(conversation_id, request)
            return result.to_response()
        except Exception:
            print(f"Mark as read error: {traceback.format_exc()}")
            return server_error_response()
