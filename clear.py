from datetime import datetime, timezone

def is_within_blocked_hours():
    """Check if current time is within blocked hours (9:00-14:00 UTC)"""
    now_utc = datetime.now(timezone.utc)
    print(now_utc)
    current_hour = now_utc.hour
    print(current_hour)
    return 3 <= current_hour < 6


print(is_within_blocked_hours())
