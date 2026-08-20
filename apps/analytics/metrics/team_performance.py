from collections import defaultdict
from datetime import timedelta
from typing import Dict, Tuple, Optional, List, Any
from apps.teams.models import TeamMember
from ..utils.time import WEEKLY_HISTORY_WEEKS, WEEK_LENGTH_DAYS, is_within_period, parse_datetime


def _collect_all_tasks(milestones) -> List[Dict[str, Any]]:
    """
    Collect all trackable tasks from milestones.
    A task can be:
    1. A subtask within a milestone
    2. A milestone itself (if it has no subtasks)
    
    Returns list of task dictionaries with normalized fields.
    """
    tasks = []

    for milestone in milestones:
        raw_milestone = milestone.get("raw", milestone)
        subtasks = raw_milestone.get("subtasks", [])
        project = milestone.get("project")
        
        if subtasks:
            # Milestone has subtasks - track each subtask as a task.
            # Use subtask.assigned_to if set, else milestone-level assigned_to (entire milestone assignee).
            milestone_assigned_to = raw_milestone.get("assigned_to")
            for subtask in subtasks:
                assigned_to = subtask.get("assigned_to") or milestone_assigned_to
                task = {
                    "project": project,
                    "milestone_name": raw_milestone.get("name", "Milestone"),
                    "title": subtask.get("title", "Task"),
                    "assigned_to": assigned_to,
                    "assigned_at": parse_datetime(subtask.get("assigned_at")) or parse_datetime(subtask.get("created_at")) or milestone.get("assigned_at"),
                    "completed_at": parse_datetime(subtask.get("completed_at")),
                    "is_completed": subtask.get("status") == "completed",
                    "created_at": parse_datetime(subtask.get("created_at")) or milestone.get("created_at"),
                    "type": "subtask"
                }
                tasks.append(task)
        else:
            # Milestone has no subtasks - track the milestone itself as a task
            task = {
                "project": project,
                "milestone_name": raw_milestone.get("name", "Milestone"),
                "title": raw_milestone.get("name", "Milestone"),
                "assigned_to": raw_milestone.get("assigned_to"),
                "assigned_at": milestone.get("assigned_at") or milestone.get("created_at"),
                "completed_at": milestone.get("completed_at"),
                "is_completed": milestone.get("is_completed", False),
                "created_at": milestone.get("created_at"),
                "type": "milestone"
            }
            tasks.append(task)

    # Debug: overall task stats for leaderboard
    with_assignee = len([t for t in tasks if t.get("assigned_to")])
    print(f"[TEAM_PERF] tasks_total={len(tasks)} tasks_with_assignee={with_assignee}")

    return tasks


def _get_team_member_map(projects) -> Dict[str, Dict[str, Any]]:
    """
    Build a map of all team members across all projects.
    """
    member_map = {}
    project_ids = set()

    for project in projects:
        if project and hasattr(project, "id"):
            project_ids.add(project.id)

    if not project_ids:
        print("[TEAM_PERF] no project_ids found for member map")
        return member_map

    # Get all active team members for these projects (including admins)
    team_members = TeamMember.objects.filter(
        project_id__in=project_ids,
        is_active=True
    ).select_related('user', 'project')
    
    print(f"[TEAM_PERF] projects_for_members={len(project_ids)} raw_team_members={team_members.count()}")

    for member in team_members:
        # Skip clients for leaderboard (they don't complete tasks)
        if member.role == 'client':
            continue
            
        user = member.user
        member_info = {
            'member': member,
            'user': user,
            'name': user.get_full_name() or user.email,
            'email': user.email,
            'role': member.role,
            'project_id': member.project_id
        }
        
        # Map by ALL possible identifiers (check everything!)
        
        # 1. TeamMember UUID (string, and without dashes for frontend variants)
        member_map[str(member.uuid)] = member_info
        member_map[str(member.uuid).lower().replace("-", "")] = member_info

        # 2. TeamMember ID (database primary key)
        member_map[str(member.id)] = member_info
        
        # 3. User UUID (string, and without dashes for frontend variants)
        member_map[str(user.uuid)] = member_info
        member_map[str(user.uuid).lower().replace("-", "")] = member_info

        # 4. User ID (database primary key)
        member_map[str(user.id)] = member_info
        
        # 5. Email (both original case and lowercase)
        member_map[user.email] = member_info
        member_map[user.email.lower()] = member_info
        
        # 6. Full name (both original case and lowercase)
        full_name = user.get_full_name()
        if full_name and full_name.strip():
            member_map[full_name] = member_info
            member_map[full_name.lower()] = member_info
            member_map[full_name.strip()] = member_info
            member_map[full_name.strip().lower()] = member_info
        
        # 7. First name only
        if user.first_name and user.first_name.strip():
            member_map[user.first_name] = member_info
            member_map[user.first_name.lower()] = member_info
            member_map[user.first_name.strip()] = member_info
            member_map[user.first_name.strip().lower()] = member_info
        
        # 8. Last name only
        if user.last_name and user.last_name.strip():
            member_map[user.last_name] = member_info
            member_map[user.last_name.lower()] = member_info
            member_map[user.last_name.strip()] = member_info
            member_map[user.last_name.strip().lower()] = member_info
        
        # 9. Username (if exists)
        if hasattr(user, 'username') and user.username and user.username.strip():
            member_map[user.username] = member_info
            member_map[user.username.lower()] = member_info
        
        # 10. Email prefix (part before @)
        email_prefix = user.email.split('@')[0]
        if email_prefix:
            member_map[email_prefix] = member_info
            member_map[email_prefix.lower()] = member_info

    print(f"[TEAM_PERF] member_map_keys={len(member_map)}")
    return member_map


def _resolve_assignee(assigned_to: str, member_map: Dict, project) -> Optional[Dict]:
    """
    Try to resolve an assigned_to value to a team member.
    Handles ALL possible formats: UUID, ID, email, name, first name, last name, etc.
    """
    if not assigned_to:
        return None

    assigned_to_str = str(assigned_to).strip()
    if not assigned_to_str:
        return None

    # Try exact match first
    if assigned_to_str in member_map:
        return member_map[assigned_to_str]

    # Try lowercase match
    lower = assigned_to_str.lower()
    if lower in member_map:
        return member_map[lower]

    # UUID normalization: frontend may send UUID with different casing or without dashes
    try:
        import uuid as uuid_module
        parsed = uuid_module.UUID(assigned_to_str)
        uuid_str = str(parsed).lower()
        if uuid_str in member_map:
            return member_map[uuid_str]
        no_dashes = uuid_str.replace("-", "")
        if no_dashes in member_map:
            return member_map[no_dashes]
    except (ValueError, TypeError):
        pass

    # Try stripped match
    stripped = assigned_to_str.strip()
    if stripped in member_map:
        return member_map[stripped]
    if stripped.lower() in member_map:
        return member_map[stripped.lower()]

    # Try with spaces normalized (multiple spaces to single)
    normalized = " ".join(assigned_to_str.split())
    if normalized in member_map:
        return member_map[normalized]
    if normalized.lower() in member_map:
        return member_map[normalized.lower()]

    # Debug: unresolved assignee
    project_id = getattr(project, "id", None)
    print(f"[TEAM_PERF] unresolved_assignee value='{assigned_to_str}' project_id={project_id}")

    return None


def _calculate_weekly_completion_history(tasks: List[Dict], period: Tuple) -> list:
    """Calculate daily completion rates for the period."""
    period_start, period_end = period
    window_length_days = WEEKLY_HISTORY_WEEKS * WEEK_LENGTH_DAYS

    window_end = period_end
    window_start = max(period_start, window_end - timedelta(days=window_length_days))

    # Get tasks that existed during this window
    relevant_tasks = [
        task for task in tasks
        if task.get("created_at") and task["created_at"] <= window_end
    ]

    weekly_history = [[0.0] * WEEK_LENGTH_DAYS for _ in range(WEEKLY_HISTORY_WEEKS)]

    for index in range(WEEKLY_HISTORY_WEEKS * WEEK_LENGTH_DAYS):
        day_start = window_start + timedelta(days=index)
        if day_start >= window_end:
            break

        day_end = day_start + timedelta(days=1)

        # Count tasks completed on this day
        completed_today = sum(
            1 for task in relevant_tasks
            if task.get("completed_at") and task.get("is_completed")
            and day_start <= task["completed_at"] < day_end
        )

        # Count tasks that existed by end of this day
        total_tasks = sum(
            1 for task in relevant_tasks
            if task.get("created_at") and task["created_at"] <= day_end
        )

        daily_rate = round((completed_today / total_tasks) * 100, 1) if total_tasks else 0
        week_index = index // WEEK_LENGTH_DAYS
        day_index = index % WEEK_LENGTH_DAYS
        weekly_history[week_index][day_index] = daily_rate

    return weekly_history


def _calculate_completion_summary(weekly_history) -> float:
    """Calculate average completion rate from weekly history."""
    all_rates = []
    for week in weekly_history:
        all_rates.extend(week)
    return round(sum(all_rates) / len(all_rates), 1) if all_rates else 0


def _calculate_team_leaderboard(tasks: List[Dict], member_map: Dict, period: Tuple) -> List[Dict]:
    """
    Calculate team leaderboard based on task completions.

    Tracks:
    - Tasks assigned to each team member
    - Tasks completed by each team member
    - Completion rate per member

    All team members (admins/collaborators) are included so the leaderboard
    is never empty when there are members; those with no tasks show 0%.
    If a task has no explicit assignee, we credit the project admin/owner.
    """
    period_start, period_end = period

    # Seed with all unique team members (by email) so leaderboard shows everyone
    seen_emails = set()
    member_stats: Dict[str, Dict[str, Any]] = {}
    # Also build a map of default admin/owner per project for unassigned tasks
    project_default_admin: Dict[int, Dict[str, Any]] = {}

    for info in member_map.values():
        email = info.get("email")
        project_id = info.get("project_id")
        role = info.get("role")

        if email and email not in seen_emails:
            seen_emails.add(email)
            member_stats[email] = {"name": info["name"], "completed": 0, "total": 0}

        # Prefer admin as default for a project; keep the first one we see
        if project_id and role == "admin" and project_id not in project_default_admin:
            project_default_admin[project_id] = info

    print(f"[TEAM_PERF] initial_members_in_leaderboard={len(member_stats)} default_admin_projects={len(project_default_admin)}")

    for task in tasks:
        created_at = task.get("created_at")
        completed_at = task.get("completed_at")
        is_completed = task.get("is_completed", False)
        assigned_to = task.get("assigned_to")
        project = task.get("project")

        if created_at and created_at > period_end:
            continue

        assignee = None
        # 1) If there is an explicit assignee, try to resolve normally
        if assigned_to:
            assignee = _resolve_assignee(assigned_to, member_map, project)

        # 2) If no explicit assignee or resolution failed, fall back to project admin/owner
        if not assignee and project is not None:
            project_id = getattr(project, "id", None)
            if project_id is not None and project_id in project_default_admin:
                assignee = project_default_admin[project_id]

        # Still nothing? Then we really can't credit anyone
        if not assignee:
            continue

        email = assignee["email"]
        if email not in member_stats:
            member_stats[email] = {"name": assignee["name"], "completed": 0, "total": 0}
        member_stats[email]["total"] += 1
        if is_completed and completed_at and is_within_period(completed_at, period_start, period_end):
            member_stats[email]["completed"] += 1

    # Build leaderboard (include everyone; 0% for no tasks)
    leaderboard = []
    for email, stats in member_stats.items():
        total = stats["total"]
        completed = stats["completed"]
        progress = round((completed / total) * 100, 1) if total else 0
        leaderboard.append({
            "name": stats["name"],
            "progress": progress,
            "completed": completed,
            "total": total,
        })

    # Sort: members with tasks first (by progress, then completed), then members with no tasks
    leaderboard.sort(
        key=lambda e: (e["total"] > 0, e["progress"], e["completed"]),
        reverse=True,
    )
    print(f"[TEAM_PERF] final_leaderboard_len={len(leaderboard)} data={leaderboard[:5]}")
    return leaderboard[:5]


def _count_completions_in_period(tasks: List[Dict], period: Tuple) -> Tuple[int, int]:
    """Count completed tasks and total tasks in a period."""
    period_start, period_end = period
    
    total = 0
    completed = 0
    
    for task in tasks:
        created_at = task.get("created_at")
        completed_at = task.get("completed_at")
        is_completed = task.get("is_completed", False)
        
        # Task must have been created by the end of the period
        if created_at and created_at <= period_end:
            total += 1
            
            # Task was completed within the period
            if is_completed and completed_at and is_within_period(completed_at, period_start, period_end):
                completed += 1
    
    return completed, total


def compute(milestones, periods: Dict[str, Tuple]) -> Tuple[Dict[str, Dict], float]:
    """
    Return TEAM_PERFORMANCE structure and current summary.
    
    Analyzes:
    - All milestones (those without subtasks are tracked as tasks)
    - All subtasks within milestones
    - All team members including admins
    """
    current_period = periods["current"]
    previous_period = periods["previous"]
    
    # Collect all trackable tasks (subtasks + milestones without subtasks)
    tasks = _collect_all_tasks(milestones)
    
    # Build team member map from all projects
    projects = set(m.get("project") for m in milestones if m.get("project"))
    member_map = _get_team_member_map(projects)
    
    # Calculate weekly completion history
    weekly_history = _calculate_weekly_completion_history(tasks, current_period)
    summary = _calculate_completion_summary(weekly_history)
    
    # Calculate previous period for comparison
    previous_history = _calculate_weekly_completion_history(tasks, previous_period)
    previous_summary = _calculate_completion_summary(previous_history)
    
    # Calculate trend (percentage change)
    rate = 0
    if previous_summary > 0:
        rate = round(((summary - previous_summary) / previous_summary) * 100, 1)
    elif summary > 0:
        rate = 100.0  # Improvement from 0
    
    # Calculate team leaderboard
    leaderboard = _calculate_team_leaderboard(tasks, member_map, current_period)
    
    # Get completion counts for additional context
    current_completed, current_total = _count_completions_in_period(tasks, current_period)
    previous_completed, previous_total = _count_completions_in_period(tasks, previous_period)

    return {
        "milestone_completion": {
            "summary": summary,
            "rate": rate,
            "weekly_history": weekly_history,
            "current_completed": current_completed,
            "current_total": current_total,
            "previous_completed": previous_completed,
            "previous_total": previous_total,
        },
        "leaderboard": leaderboard,
    }, summary

