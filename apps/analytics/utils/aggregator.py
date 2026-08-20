from datetime import timedelta

from apps.teams.models import TeamMember

from ..models import ProjectAnalytics, MilestoneAnalytics, ClientAnalytics
from .time import get_analysis_periods, now
from .projects import get_user_projects
from .milestones import collect_project_milestones
from ..metrics.average_completion import compute as compute_average_completion
from ..metrics.completed_milestones import compute as compute_completed_milestones
from ..metrics.active_projects import compute as compute_active_projects
from ..metrics.all_projects import compute as compute_all_projects
from ..metrics.overdue_tasks import compute as compute_overdue_tasks
from ..metrics.team_performance import compute as compute_team_performance
from ..metrics.pending_projects import compute as compute_pending_projects
from ..metrics.monthly_project_status import compute as compute_monthly_project_status
from ..metrics.team_members import compute as compute_team_members
from .activities import get_recent_activities


def is_analytics_stale(user):
    """Check if analytics data is older than 30 minutes."""
    try:
        analytics = MilestoneAnalytics.objects.filter(user=user).first()
        if not analytics:
            return True

        thirty_minutes_ago = now() - timedelta(minutes=30)
        return analytics.last_computed_at < thirty_minutes_ago
    except Exception:
        return True


def compute_average_response_time(user, periods=None):
    """Calculate average response time in hours from message replies."""
    try:
        from apps.messages.models import Message, Conversation
        from .time import is_within_period, duration_days
        
        if periods is None:
            periods = get_analysis_periods()
        
        current_start, current_end = periods["current"]
        previous_start, previous_end = periods["previous"]
        
        # Get project room conversations where user is a participant
        project_conversations = Conversation.objects.filter(
            conversation_type='project_room',
            participants__user=user,
            is_deleted=False
        ).distinct()
        
        # Get all messages that are replies in these conversations
        reply_messages = Message.objects.filter(
            conversation__in=project_conversations,
            reply_to__isnull=False,
            is_deleted=False
        ).select_related('reply_to')
        
        # Calculate response times for current period
        # Only count replies where the original message was sent in the current period
        current_response_times = []
        for reply in reply_messages:
            original = reply.reply_to
            if original and not original.is_deleted:
                # Only count if original message is in the period
                if is_within_period(original.created_at, current_start, current_end):
                    # Calculate time difference in hours
                    time_diff = (reply.created_at - original.created_at).total_seconds() / 3600
                    if time_diff >= 0:  # Only count positive time differences
                        current_response_times.append(time_diff)
        
        # Calculate response times for previous period
        previous_response_times = []
        for reply in reply_messages:
            original = reply.reply_to
            if original and not original.is_deleted:
                if is_within_period(original.created_at, previous_start, previous_end):
                    time_diff = (reply.created_at - original.created_at).total_seconds() / 3600
                    if time_diff >= 0:
                        previous_response_times.append(time_diff)
        
        # Calculate averages
        current_avg = round(sum(current_response_times) / len(current_response_times), 1) if current_response_times else 0
        previous_avg = round(sum(previous_response_times) / len(previous_response_times), 1) if previous_response_times else 0
        
        # Calculate rate (percentage change)
        rate = 0
        if previous_avg > 0:
            rate = round(((previous_avg - current_avg) / previous_avg) * 100, 1)
        
        return {
            "value": current_avg,
            "rate": rate,
        }
    except Exception as e:
        print(f"Error computing average response time: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return {"value": 0, "rate": 0}


def compute_client_engagement(user, periods=None):
    """Calculate client engagement metrics."""
    try:
        average_response_time = compute_average_response_time(user, periods)
        
        # Placeholder for other metrics until fully implemented
        return {
            "overdue_unread_messages": {"value": 0, "rate": 0},
            "average_response_time": average_response_time,
            "weekly_open_rate": {"value": 0, "rate": 0},
            "feedback_rate": {"value": 0, "rate": 0},
        }
    except Exception as e:
        print(f"Error computing client engagement: {str(e)}")
        return {
            "overdue_unread_messages": {"value": 0, "rate": 0},
            "average_response_time": {"value": 0, "rate": 0},
            "weekly_open_rate": {"value": 0, "rate": 0},
            "feedback_rate": {"value": 0, "rate": 0},
        }


def get_milestone_history(milestones):
    """Extract milestone completion history for analytics snapshots."""
    history = []
    try:
        for milestone in milestones:
            raw = milestone["raw"]
            if milestone["is_completed"] and raw.get('completed_at'):
                history.append({
                    'project_id': str(milestone["project"].uuid),
                    'milestone_id': raw.get('id'),
                    'completed_at': raw.get('completed_at'),
                    'assigned_at': raw.get('assigned_at'),
                    'member': raw.get('assigned_to'),
                    'created_at': raw.get('created_at'),
                })
    except Exception as e:
        print(f"Error building milestone history: {str(e)}")
    return history


def update_project_analytics(user, projects=None):
    """Update project analytics records for the given user."""
    try:
        projects = projects or get_user_projects(user)
        for project in projects:
            ProjectAnalytics.objects.update_or_create(
                project=project,
                user=user,
                defaults={
                    'completed_at': getattr(project, 'completed_at', None)
                }
            )
    except Exception as e:
        print(f"Error updating project analytics: {str(e)}")


def update_client_analytics(user, projects=None):
    """Update client analytics records for the given user."""
    try:
        projects = projects or get_user_projects(user)
        for project in projects:
            client_members = TeamMember.objects.filter(
                project=project,
                role='client',
                is_active=True
            )

            for client in client_members:
                ClientAnalytics.objects.update_or_create(
                    project=project,
                    client=client,
                    user=user,
                    defaults={
                        'history': []  # Will be populated when message models are added
                    }
                )
    except Exception as e:
        print(f"Error updating client analytics: {str(e)}")


def get_cached_analytics(user, start_date=None, end_date=None, month=None, year=None):
    """Get analytics data from pre-computed tables."""
    try:
        milestone_analytics = MilestoneAnalytics.objects.filter(user=user).first()
        if not milestone_analytics:
            return None

        # Use custom date range if provided, otherwise use default periods
        start_dt = None
        end_dt = None
        if start_date and end_date:
            from .time import parse_datetime
            from datetime import datetime, time as dt_time
            start_dt = parse_datetime(start_date)
            end_dt = parse_datetime(end_date)
            if start_dt and end_dt:
                # If dates were parsed as date-only, set end_date to end of day
                # Check if end_date is at start of day (likely from date-only string)
                if end_dt.time() == dt_time.min:
                    # Set to end of day 
                    end_dt = end_dt.replace(hour=23, minute=59, second=59, microsecond=999999)
                
                # Calculate previous period based on the duration
                duration = (end_dt - start_dt).total_seconds() / (24 * 3600)
                previous_end = start_dt
                previous_start = previous_end - timedelta(days=duration)
                periods = {
                    "current": (start_dt, end_dt),
                    "previous": (previous_start, previous_end),
                }
            else:
                periods = get_analysis_periods()
        else:
            periods = get_analysis_periods()
        
        projects = get_user_projects(user)
        
        # Filter projects by date range if provided
        if start_dt and end_dt:
            # Filter projects created within the date range
            projects = projects.filter(created_at__gte=start_dt, created_at__lte=end_dt)
        
        milestones = collect_project_milestones(projects)

        # Get first project creation date (from all user projects, not filtered)
        all_user_projects = get_user_projects(user)
        first_project = all_user_projects.order_by('created_at').first()
        first_project_date = first_project.created_at.isoformat() if first_project else None

        average_completion_metric, _ = compute_average_completion(milestones, periods)
        completed_milestones_metric = compute_completed_milestones(milestones, periods)
        team_performance_metric, _ = compute_team_performance(milestones, periods)
        # Debug: what did team_performance return?
        try:
            lb = team_performance_metric.get("leaderboard", [])
            print(f"[TEAM_PERF] cached_analytics leaderboard_len={len(lb)} data={lb}")
        except Exception:
            print("[TEAM_PERF] cached_analytics leaderboard debug failed")
        active_projects_metric = compute_active_projects(projects, milestones, periods)
        all_projects_metric = compute_all_projects(projects, milestones)
        
        # Compute pending projects with error handling
        try:
            pending_projects_metric = compute_pending_projects(projects, milestones)
        except Exception as e:
            print(f"Error computing pending projects: {str(e)}")
            import traceback
            print(traceback.format_exc())
            pending_projects_metric = {"value": 0, "rate": 0}
        
        # Compute team members with error handling
        try:
            team_members_metric = compute_team_members(user)
        except Exception as e:
            print(f"Error computing team members: {str(e)}")
            import traceback
            print(traceback.format_exc())
            team_members_metric = {"value": 0}
        
        overdue_tasks_metric = compute_overdue_tasks(milestones, periods)
        client_engagement_metric = compute_client_engagement(user, periods)
        
        # Parse month and year for monthly project status
        # Support both month number (1-12) and month name (January, Jan, etc.)
        month_int = None
        year_int = None
        
        if month:
            # Try parsing as integer first
            try:
                month_int = int(month)
                # Validate month range
                if month_int < 1 or month_int > 12:
                    month_int = None
            except (ValueError, TypeError):
                # Try parsing as month name
                month_str = str(month).strip().lower()
                from calendar import month_name, month_abbr
                
                # Check full month names (January, February, etc.)
                for i in range(1, 13):
                    if month_str == month_name[i].lower():
                        month_int = i
                        break
                
                # If not found, check abbreviated names (Jan, Feb, etc.)
                if month_int is None:
                    for i in range(1, 13):
                        if month_str == month_abbr[i].lower():
                            month_int = i
                            break
        
        if year:
            try:
                year_int = int(year)
            except (ValueError, TypeError):
                year_int = None
        
        # Compute monthly project status with error handling
        try:
            monthly_project_status_metric = compute_monthly_project_status(milestones, month=month_int, year=year_int)
        except Exception as e:
            print(f"Error computing monthly project status: {str(e)}")
            import traceback
            print(traceback.format_exc())
            # Return default structure with empty weeks for all 12 months
            from calendar import month_name
            fallback_year = year_int or now().year
            monthly_project_status_metric = []
            empty_weeks = [
                {"week": "Week 1", "completed": 0, "uncompleted": 0, "completed_percentage": 0, "uncompleted_percentage": 0, "total": 0},
                {"week": "Week 2", "completed": 0, "uncompleted": 0, "completed_percentage": 0, "uncompleted_percentage": 0, "total": 0},
                {"week": "Week 3", "completed": 0, "uncompleted": 0, "completed_percentage": 0, "uncompleted_percentage": 0, "total": 0},
                {"week": "Week 4", "completed": 0, "uncompleted": 0, "completed_percentage": 0, "uncompleted_percentage": 0, "total": 0},
            ]
            for month_num in range(1, 13):
                monthly_project_status_metric.append({
                    "month": month_num,
                    "month_name": month_name[month_num],
                    "year": fallback_year,
                    "weeks": empty_weeks.copy(),
                })

        # Get recent activities
        recent_activities = get_recent_activities(user, limit=10)
        
        return {
            "average_completion_time": average_completion_metric,
            "completed_milestones": completed_milestones_metric,
            "client_engagement": client_engagement_metric,
            "team_performance": team_performance_metric,
            "active_projects": active_projects_metric,
            "pending_projects": pending_projects_metric,
            "team_members": team_members_metric,
            "overdue_tasks": overdue_tasks_metric,
            "monthly_project_status": monthly_project_status_metric,
            "all_projects": all_projects_metric,
            "first_project_date": first_project_date,
            "recent_activities": recent_activities,
        }
    except Exception as e:
        print(f"Error getting cached analytics: {str(e)}")
        return None


def compute_and_cache_analytics(user):
    """Compute all analytics and store in database."""
    try:
        milestone_analytics, _ = MilestoneAnalytics.objects.get_or_create(
            user=user,
            defaults={
                'previous_record': {},
                'history': [],
            }
        )

        periods = get_analysis_periods()
        current_start, current_end = periods["current"]
        projects = get_user_projects(user)
        milestones = collect_project_milestones(projects)

        average_completion_metric, current_avg_time = compute_average_completion(milestones, periods)
        team_performance_metric, completion_summary = compute_team_performance(milestones, periods)

        existing_record = milestone_analytics.previous_record or {}
        milestone_analytics.previous_record = {
            'previous': existing_record.get('current'),
            'current': {
                'average_completion_time': current_avg_time,
                'completion_summary': completion_summary,
                'window_start': current_start.isoformat(),
                'window_end': current_end.isoformat(),
                'computed_at': now().isoformat(),
            }
        }

        milestone_analytics.history = get_milestone_history(milestones)
        milestone_analytics.save()

        update_project_analytics(user, projects)
        update_client_analytics(user, projects)

        return {
            "average_completion_time": average_completion_metric,
            "team_performance": team_performance_metric,
        }
    except Exception as e:
        print(f"Error computing analytics: {str(e)}")
        return None

