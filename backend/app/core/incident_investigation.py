"""Bounded export of persisted observational incident evidence, without file access."""
import json
from datetime import datetime, timezone
from uuid import UUID

from backend.app.models import FileEvent


def investigate_incident(db, incident_id: UUID, *, max_events: int = 256,
                         generated_at: datetime | None = None) -> dict:
    if not isinstance(incident_id, UUID):
        raise ValueError('incident identifier must be a UUID')
    if isinstance(max_events, bool) or not isinstance(max_events, int) or not 1 <= max_events <= 256:
        raise ValueError('max_events must be between 1 and 256')
    if generated_at is None:
        generated_at = datetime.now(timezone.utc)
    if not isinstance(generated_at, datetime) or generated_at.utcoffset() is None:
        raise ValueError('generation timestamp must be timezone-aware')
    incident = db.get_behavioral_incident(incident_id)
    if incident is None:
        raise KeyError(incident_id)
    timeline, missing = [], []
    for event_id in incident.event_ids[:max_events]:
        event = db.get(FileEvent, event_id)
        if event is None or event.root_id != incident.root_id or event.session_id != incident.session_id:
            missing.append(str(event_id))
            continue
        timeline.append({'event_id': str(event.event_id), 'observed_at': event.observed_at.isoformat(),
                         'operation': event.operation.value, 'relative_path': event.relative_path,
                         'destination_path': event.destination_path,
                         'classification': ('unknown' if event.is_directory is None else
                                            'directory' if event.is_directory else 'file')})
    timeline.sort(key=lambda item: (item['observed_at'], item['event_id']))
    context = incident.assessment_context.model_dump(mode='json') if incident.assessment_context else None
    return {
        'schema_version': 1, 'generated_at': generated_at.astimezone(timezone.utc).isoformat(),
        'incident_id': str(incident.incident_id), 'monitored_root_id': str(incident.root_id),
        'session_id': str(incident.session_id),
        'historical_incident_status': incident.status, 'current_activity': 'unknown',
        'incident_observation_bound_first': incident.first_observed.isoformat(),
        'incident_observation_bound_latest': incident.latest_observed.isoformat(),
        'first_available_event_observation': timeline[0]['observed_at'] if timeline else None,
        'latest_available_event_observation': timeline[-1]['observed_at'] if timeline else None,
        'detection_method': 'deterministic_rules', 'risk_severity': incident.severity,
        'assessment_context': context,
        'assessment_context_availability': 'persisted' if context is not None else 'not_persisted',
        'assessment_context_scope': 'latest_persisted_assessment' if context is not None else 'unavailable',
        'timeline': timeline, 'missing_event_references': missing,
        'evidence_completeness': incident.evidence_completeness,
        'references_truncated': incident.references_truncated or len(incident.event_ids) > max_events,
        'monitoring_quality_at_assessment': incident.quality,
        'current_monitoring_quality': 'unavailable', 'limitations': list(incident.limitations),
        'potentially_affected_paths': list(incident.affected_paths),
        'confirmed_damaged_files': 'unknown',
        'process_attribution': 'unavailable',
        'process_investigation_limitations': ['Process identity does not establish file-operation attribution.'],
        'model_and_hybrid_limitations': [
            'An anomaly result is not a malware verdict or a probability.',
            'Hybrid assessments are experimental and do not establish causation.',
        ],
        'backup_availability': 'unavailable', 'recovery_verification': 'unavailable',
    }


def export_incident_json(report: dict) -> str:
    """Deterministic UTF-8-compatible JSON for the supplied report and timestamp."""
    return json.dumps(report, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
