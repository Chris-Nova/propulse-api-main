from django.db import models
from django.utils import timezone
from datetime import timedelta
import uuid


class TeamInvite(models.Model):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('collaborator', 'Collaborator'),
        ('client', 'Client'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('expired', 'Expired'),
        ('declined', 'Declined'),
        ('cancelled', 'Cancelled'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    email = models.EmailField()
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='team_invites')
    inviter = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='team_invites_sent')
    invited_user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='team_invites_received', null=True, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    declined_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Team Invite'
        verbose_name_plural = 'Team Invites'

    def __str__(self):
        return f"Team Invite: {self.email} -> {self.project.name} ({self.role})"

    def is_expired(self):
        return timezone.now() > self.expires_at

    def can_accept(self):
        return self.status == 'pending' and not self.is_expired()

    def accept(self, user):
        if not self.can_accept():
            return False
        
        self.status = 'accepted'
        self.invited_user = user
        self.accepted_at = timezone.now()
        self.save()
        return True

    def decline(self):
        if self.status == 'pending':
            self.status = 'declined'
            self.declined_at = timezone.now()
            self.save()
            return True
        return False
    
    def cancel(self):
        """Cancel an invitation (useful when resending). Works for pending or expired invites."""
        if self.status in ['pending', 'expired']:
            self.status = 'cancelled'
            self.expires_at = timezone.now()  
            self.save()
            return True
        return False

    def save(self, *args, **kwargs):
        if not self.expires_at:
            # Default expiration: 3 days from creation
            self.expires_at = timezone.now() + timedelta(days=3)
        super().save(*args, **kwargs)
    
    def mark_as_expired(self):
        """Mark invitation as expired if it has passed expiration date"""
        if self.status == 'pending' and self.is_expired():
            self.status = 'expired'
            self.save()
            return True
        return False
    
    def should_be_deleted(self):
        """Check if invite should be deleted (7 days after expiry or 7 days after acceptance)"""
        now = timezone.now()
        if self.status == 'expired':
            # Delete 7 days after expiry
            return now > self.expires_at + timedelta(days=7)
        elif self.status == 'accepted' and self.accepted_at:
            # Delete 7 days after acceptance
            return now > self.accepted_at + timedelta(days=7)
        return False


class TeamMember(models.Model):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('collaborator', 'Collaborator'),
        ('client', 'Client'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='team_memberships')
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='team_members')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')
    joined_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ['user', 'project']
        ordering = ['-joined_at']
        verbose_name = 'Team Member'
        verbose_name_plural = 'Team Members'

    def __str__(self):
        return f"{self.user.email} - {self.project.name} ({self.role})"

    def has_permission(self, permission):
        """Check if team member has specific permission"""
        if self.role == 'admin':
            # Admin has all permissions
            admin_permissions = [
                'view', 'comment', 'chat_with_client', 'chat_with_collaborator', 
                'send_invite', 'create_project', 'edit_project', 
                'update_milestone', 'update_subtasks', 'delete_project', 
                'see_client_details', 'edit_tasks'
            ]
            return permission in admin_permissions
        
        if self.role == 'collaborator':
            collaborator_permissions = [
                'view', 'comment', 'chat_with_admin'
            ]
            return permission in collaborator_permissions
        
        if self.role == 'client':
            client_permissions = [
                'view', 'comment', 'chat_with_admin'
            ]
            return permission in client_permissions
        
        return False

    def can_chat_with(self, other_member):
        """Check if this member can chat with another team member"""
        if not isinstance(other_member, TeamMember):
            return False
            
        # Admin can chat with everyone
        if self.role == 'admin':
            return True
            
        # Collaborator can chat with admin and themselves
        if self.role == 'collaborator':
            return other_member.role == 'admin' or other_member.user == self.user
            
        # Client can chat with admin only
        if self.role == 'client':
            return other_member.role == 'admin'
            
        return False

    # Legacy methods - kept for backward compatibility with existing code
    def can_manage_project(self):
        return self.role == 'admin'

    def can_change_milestone_status(self):
        return self.role == 'admin'
