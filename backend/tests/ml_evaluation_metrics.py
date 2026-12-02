"""Small, explicit session and observation denominators for Phase 2B evaluation."""


def summarize(sessions, detector):
    """Summarize equivalent assessments; missing detections have no latency.

    A session is a dict with monitoring_seconds and assessments; each assessment
    contains elapsed_seconds and a boolean under the detector's name.
    """
    if not sessions:
        raise ValueError('at least one session is required')
    observations = alerts = alerted_sessions = 0
    seconds = 0.0
    first = []
    for session in sessions:
        duration = session['monitoring_seconds']
        rows = session['assessments']
        if duration <= 0 or not rows:
            raise ValueError('sessions must have positive duration and observations')
        seconds += duration
        observations += len(rows)
        hits = [row['elapsed_seconds'] for row in rows if row[detector]]
        alerts += len(hits)
        alerted_sessions += bool(hits)
        first.append(min(hits) if hits else None)
    return {'sessions': len(sessions), 'observations': observations,
            'sessions_with_alert': alerted_sessions, 'alerts': alerts,
            'alerts_per_observation': alerts / observations,
            'monitoring_seconds': seconds, 'alerts_per_monitoring_hour': alerts * 3600 / seconds,
            'first_alert_seconds': first, 'missed_sessions': len(sessions) - alerted_sessions}
