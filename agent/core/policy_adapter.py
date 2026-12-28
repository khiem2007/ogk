"""Convert a verified contract snapshot into the policy evaluator's models."""
from datetime import time

from agent.core.models import AppRule,CategoryQuota,PolicySnapshot,ScheduleWindow


def core_policy(snapshot,*,manual_lock=None,grants=()):
    value=snapshot['policy']
    return PolicySnapshot(snapshot['policy_version'],value['timezone'],
        schedules=tuple(ScheduleWindow(str(index),frozenset({slot['day_of_week']+1}),
            time.fromisoformat(slot['start']),time.fromisoformat(slot['end'])) for index,slot in enumerate(value.get('schedule',[]))),
        weekend_quota_seconds=value.get('quotas',{}).get('weekend_daily_seconds'),
        daily_quota_seconds=value.get('quotas',{}).get('total_daily_seconds'),
        category_quotas=tuple(CategoryQuota(category,category,seconds) for category,seconds in value.get('quotas',{}).get('category_daily_seconds',{}).items()),
        app_rules=tuple(AppRule(app['app_id'],app['app_id'],app['executable_name'],app['decision']=='block',app.get('category')) for app in value.get('apps',[])),
        grants=tuple(grants),manual_lock=value.get('manual_lock',False) if manual_lock is None else manual_lock)
