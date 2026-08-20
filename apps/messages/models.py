from django.db import models
from django.utils import timezone
from django.core.files.storage import default_storage
from django.core.serializers.json import DjangoJSONEncoder
from apps.users.models import User
import uuid
import os


class Conversation(models.Model):
    CONVERSATION_TYPES = [
        ('direct_message', 'Direct Message'),
        ('project_room', 'Project Room'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    conversation_type = models.CharField(max_length=20, choices=CONVERSATION_TYPES)
    name = models.CharField(max_length=255, null=True, blank=True)
    avatar = models.URLField(null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='conversations_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='conversations_deleted')
    
    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'Conversation'
        verbose_name_plural = 'Conversations'
    
    def __str__(self):
        if self.conversation_type == 'project_room':
            return f"Project Room: {self.name}"
        return f"Direct Message: {self.uuid}"
    
    def get_other_participant(self, user):
        """For direct messages, get the other participant"""
        if self.conversation_type != 'direct_message':
            return None
        participants = self.participants.exclude(user=user)
        return participants.first().user if participants.exists() else None


class ConversationParticipant(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='conversation_participations')
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True, help_text="When this user deleted/hid the conversation")
    history_cleared_at = models.DateTimeField(null=True, blank=True, help_text="Messages created before this timestamp are hidden for this user")
    
    class Meta:
        unique_together = ['conversation', 'user']
        ordering = ['-joined_at']
        verbose_name = 'Conversation Participant'
        verbose_name_plural = 'Conversation Participants'
    
    def __str__(self):
        return f"{self.user.email} in {self.conversation}"
    
    def get_unread_count(self):
        """Get count of unread messages for this participant"""
        if not self.last_read_at:
            # If history_cleared_at is set, only count messages after that
            if self.history_cleared_at:
                return self.conversation.messages.filter(created_at__gt=self.history_cleared_at).count()
            return self.conversation.messages.count()
        # Only count unread messages after history_cleared_at (if set)
        base_query = self.conversation.messages.filter(created_at__gt=self.last_read_at)
        if self.history_cleared_at:
            base_query = base_query.filter(created_at__gt=self.history_cleared_at)
        return base_query.count()
    
    def mark_as_read(self):
        """Mark all messages as read"""
        self.last_read_at = timezone.now()
        self.save()
    
    def soft_delete(self):
        """Soft delete the conversation for this user"""
        self.deleted_at = timezone.now()
        self.history_cleared_at = timezone.now()
        self.save(update_fields=['deleted_at', 'history_cleared_at'])
    
    def reactivate(self):
        """Reactivate a deleted conversation for this user"""
        self.deleted_at = None
        # Keep history_cleared_at so old messages stay hidden
        self.save(update_fields=['deleted_at'])


class MessageFile(models.Model):
    FILE_STATUS_CHOICES = [
        ('uploading', 'Uploading'),
        ('uploaded', 'Uploaded'),
        ('pending', 'Pending'),
        ('failed', 'Failed'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    message = models.ForeignKey('Message', on_delete=models.CASCADE, related_name='message_files', null=True, blank=True)
    file = models.FileField(upload_to='messages/files/')
    name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100)
    size = models.BigIntegerField()
    status = models.CharField(max_length=20, choices=FILE_STATUS_CHOICES, default='uploaded')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']
        verbose_name = 'Message File'
        verbose_name_plural = 'Message Files'
    
    def __str__(self):
        return f"{self.name} ({self.message})"
    
    @property
    def url(self):
        """Get file URL"""
        if self.file:
            return self.file.url
        return None


class Message(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('read', 'Read'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='messages_sent')
    text = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_edited = models.BooleanField(default=False)
    edited_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='messages_deleted')
    reply_to = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='replies', help_text="The message this is a reply to")
    mentions = models.JSONField(default=list, blank=True, help_text="List of mentioned user UUIDs")
    files = models.JSONField(default=list, blank=True, encoder=DjangoJSONEncoder, help_text="Array of file info objects uploaded by frontend")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='sent', db_index=True, help_text="Message status: pending, sent, delivered, or read")
    
    class Meta:
        ordering = ['created_at']
        verbose_name = 'Message'
        verbose_name_plural = 'Messages'
    
    def __str__(self):
        return f"Message from {self.sender.email} in {self.conversation}"
    
    def is_read_by(self, user):
        """Check if message is read by a specific user"""
        participant = self.conversation.participants.filter(user=user).first()
        if not participant or not participant.last_read_at:
            return False
        return self.created_at <= participant.last_read_at
    
    @property
    def content(self):
        """Backward compatibility - return text as content"""
        return self.text or ''
