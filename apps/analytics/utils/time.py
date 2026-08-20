from datetime import datetime, timedelta
from django.utils import timezone
from django.utils.dateparse import parse_datetime as django_parse_datetime


ANALYTICS_WINDOW_DAYS = 30
WEEKLY_HISTORY_WEEKS = 4
WEEK_LENGTH_DAYS = 7


def now():
    """Return current timezone-aware timestamp."""
    return timezone.now()


def duration_days(start_date, end_date):
    """Calculate duration in days as float."""
    if not start_date or not end_date:
        return None
    return (end_date - start_date).total_seconds() / (24 * 3600)


def parse_datetime(value):
    """Safely parse ISO datetime or date strings into aware datetimes."""
    if not value:
        return None

    if isinstance(value, datetime):
        dt = value
    else:
        # Try parsing as datetime first
        dt = django_parse_datetime(value)
        if dt is None:
            try:
                dt = datetime.fromisoformat(value)
            except (TypeError, ValueError):
                # Try parsing as date-only string (YYYY-MM-DD)
                try:
                    from django.utils.dateparse import parse_date
                    date_obj = parse_date(value)
                    if date_obj:
                        # Convert date to datetime (start of day)
                        dt = datetime.combine(date_obj, datetime.min.time())
                except (TypeError, ValueError):
                    return None

    if timezone.is_naive(dt):
        try:
            dt = timezone.make_aware(dt, timezone.utc)
        except Exception:
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def get_analysis_periods(window_days=ANALYTICS_WINDOW_DAYS):
    """Return current and previous analysis periods."""
    current_end = now()
    current_start = current_end - timedelta(days=window_days)
    previous_end = current_start
    previous_start = previous_end - timedelta(days=window_days)
    return {
        "current": (current_start, current_end),
        "previous": (previous_start, previous_end),
    }


def is_within_period(dt, start, end):
    """Check if datetime falls within [start, end) interval."""
    if not dt:
        return False
    return start <= dt < end

