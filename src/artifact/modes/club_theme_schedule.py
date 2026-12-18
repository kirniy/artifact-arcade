"""Date-based Project X weekend; independent of uptime and host timezone."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

MOSCOW = ZoneInfo('Europe/Moscow')
START = datetime(2026, 9, 18, 7, tzinfo=MOSCOW)
END = datetime(2026, 9, 20, 7, tzinfo=MOSCOW)


def scheduled_theme(now=None):
    schedule = os.getenv('ARTIFACT_CLUB_THEME_SCHEDULE', '').lower()
    if schedule == 'nightmare-2026':
        now = datetime.now(MOSCOW) if now is None else now
        if now.tzinfo is None:
            raise ValueError('Schedule requires a timezone-aware clock')
        now_msk = now.astimezone(MOSCOW)
        start = datetime(2026, 12, 18, 7, tzinfo=MOSCOW)
        cutoff = datetime(2026, 12, 20, 7, tzinfo=MOSCOW)
        return 'nightmare' if start <= now_msk < cutoff else 'vse-svoi'
    if schedule == 'saint-p-2026':
        now = datetime.now(MOSCOW) if now is None else now
        if now.tzinfo is None:
            raise ValueError('Schedule requires a timezone-aware clock')
        now_msk = now.astimezone(MOSCOW)
        cutoff = datetime(2026, 12, 13, 7, tzinfo=MOSCOW)
        return 'saint-p' if now_msk < cutoff else 'vse-svoi'
    if schedule == 'mcdonalds-2026':
        now = datetime.now(MOSCOW) if now is None else now
        if now.tzinfo is None:
            raise ValueError('Schedule requires a timezone-aware clock')
        now_msk = now.astimezone(MOSCOW)
        cutoff = datetime(2026, 12, 7, 7, tzinfo=MOSCOW)
        end_override = datetime(2026, 12, 9, 12, tzinfo=MOSCOW)
        if now_msk < cutoff:
            return 'mcdonalds'
        if now_msk < end_override:
            return 'vse-svoi'
        return None
    if schedule == 'mean-girls-2026':
        now = datetime.now(MOSCOW) if now is None else now
        if now.tzinfo is None:
            raise ValueError('Schedule requires a timezone-aware clock')
        cutoff = datetime(2026, 11, 29, 7, tzinfo=MOSCOW)
        return 'mean-girls' if now.astimezone(MOSCOW) < cutoff else 'vse-svoi'
    if schedule == 'black-friday-2026':
        now = datetime.now(MOSCOW) if now is None else now
        if now.tzinfo is None:
            raise ValueError('Schedule requires a timezone-aware clock')
        cutoff = datetime(2026, 11, 22, 7, tzinfo=MOSCOW)
        return 'black-friday' if now.astimezone(MOSCOW) < cutoff else 'vse-svoi'
    if schedule == 'ticketscloud':
        from artifact.modes.ticketscloud_theme_schedule import scheduled_theme as event_theme
        return event_theme(now)
    if schedule != 'project-x-2026':
        return None
    now = datetime.now(MOSCOW) if now is None else now
    if now.tzinfo is None:
        raise ValueError('Schedule requires a timezone-aware clock')
    return 'project-x' if START <= now.astimezone(MOSCOW) < END else 'vse-svoi'
