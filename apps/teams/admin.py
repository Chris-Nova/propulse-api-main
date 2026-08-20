from django.contrib import admin
from .models import TeamInvite, TeamMember


@admin.register(TeamInvite)
class TeamInviteAdmin(admin.ModelAdmin):
    list_display = ('email', 'project', 'inviter', 'role', 'status', 'created_at', 'expires_at')
    list_filter = ('status', 'role', 'created_at', 'expires_at')
    search_fields = ('email', 'project__name', 'inviter__email')
    readonly_fields = ('uuid', 'created_at', 'accepted_at', 'declined_at')
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('uuid', 'email', 'project', 'inviter')
        }),
        ('Invite Details', {
            'fields': ('role', 'status')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'expires_at', 'accepted_at', 'declined_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ('user', 'project', 'role', 'joined_at', 'is_active')
    list_filter = ('role', 'is_active', 'joined_at')
    search_fields = ('user__email', 'project__name', 'role')
    readonly_fields = ('uuid', 'joined_at')
    ordering = ('-joined_at',)
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('uuid', 'user', 'project')
        }),
        ('Permissions', {
            'fields': ('role', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('joined_at',),
            'classes': ('collapse',)
        }),
    )
