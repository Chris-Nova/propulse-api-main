from django.db import models
from apps.users.models import User
from apps.projects.models import Project
from apps.teams.models import TeamMember
import uuid


class ProjectAnalytics(models.Model):
    """Analytics snapshot for project-level metrics"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='analytics')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='project_analytics')
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ['project', 'user']

    def __str__(self):
        return f"Project Analytics: {self.project.name} - {self.user.email}"


class MilestoneAnalytics(models.Model):
    """Analytics snapshot for milestone-level metrics"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='milestone_analytics')
    previous_record = models.JSONField(default=dict, blank=True)
    history = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Milestone Analytics: {self.user.email}"


class ClientAnalytics(models.Model):
    """Analytics snapshot for client engagement metrics"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='client_analytics')
    client = models.ForeignKey(TeamMember, on_delete=models.CASCADE, related_name='client_analytics')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='client_analytics')
    history = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ['project', 'client', 'user']

    def __str__(self):
        return f"Client Analytics: {self.project.name} - {self.client.user.email}"


class Activity(models.Model):
    """Track user activities for recent activities feed"""
    ACTIVITY_TYPES = [
        ('project_created', 'Project Created'),
        ('project_updated', 'Project Updated'),
        ('user_added_to_project', 'User Added to Project'),
        ('user_logged_in', 'User Logged In'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='activities')
    activity_type = models.CharField(max_length=50, choices=ACTIVITY_TYPES)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='activities', null=True, blank=True)
    description = models.TextField(help_text="Human-readable activity description")
    metadata = models.JSONField(default=dict, blank=True, help_text="Additional activity data")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return f"{self.get_activity_type_display()} - {self.user.email} - {self.created_at}"
