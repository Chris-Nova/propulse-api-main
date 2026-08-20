from django.contrib import admin
from .models import Conversation, Message, ConversationParticipant, MessageFile


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('uuid', 'conversation_type', 'name', 'created_by', 'created_at', 'updated_at')
    list_filter = ('conversation_type', 'created_at', 'updated_at')
    search_fields = ('name', 'created_by__email')
    readonly_fields = ('uuid', 'created_at', 'updated_at')
    ordering = ('-updated_at',)
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('uuid', 'conversation_type', 'name', 'avatar', 'created_by')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('uuid', 'conversation', 'sender', 'text_preview', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('text', 'sender__email', 'conversation__name')
    readonly_fields = ('uuid', 'created_at', 'updated_at')
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('uuid', 'conversation', 'sender', 'text')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def text_preview(self, obj):
        """Show first 50 characters of message"""
        if obj.text:
            return obj.text[:50] + '...' if len(obj.text) > 50 else obj.text
        return '(No text)'
    text_preview.short_description = 'Text Preview'


@admin.register(ConversationParticipant)
class ConversationParticipantAdmin(admin.ModelAdmin):
    list_display = ('uuid', 'conversation', 'user', 'joined_at', 'last_read_at')
    list_filter = ('joined_at', 'last_read_at')
    search_fields = ('user__email', 'conversation__name')
    readonly_fields = ('uuid', 'joined_at')
    ordering = ('-joined_at',)
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('uuid', 'conversation', 'user')
        }),
        ('Timestamps', {
            'fields': ('joined_at', 'last_read_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(MessageFile)
class MessageFileAdmin(admin.ModelAdmin):
    list_display = ('uuid', 'message', 'name', 'mime_type', 'size', 'status', 'created_at')
    list_filter = ('status', 'mime_type', 'created_at')
    search_fields = ('name', 'message__sender__email')
    readonly_fields = ('uuid', 'created_at')
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('uuid', 'message', 'file', 'name', 'mime_type', 'size', 'status')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
