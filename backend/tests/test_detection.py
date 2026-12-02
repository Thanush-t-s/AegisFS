"""Deterministic behavioral detection boundaries and evidence semantics."""
from datetime import timedelta
from uuid import uuid4

import pytest

from backend.app.core.detection import DetectionConfig, DetectionEngine
from backend.app.models import EntropyObservation, MonitoringStatus, Operation, SignatureObservation


def at(event, seconds, **updates):
    return event.model_copy(update={'event_id': uuid4(), 'elapsed_ns': int(seconds * 1e9),
        'observed_at': event.observed_at + timedelta(seconds=seconds), 'is_directory': False, **updates})


def health(**updates):
    data = dict(state='running', registered_roots=1, events_received=0, events_accepted=0,
                events_persisted=0, dropped_events=0, processing_failures=0,
                queue_depth=0, queue_capacity=10)
    return MonitoringStatus(**(data | updates))


def test_window_empty_inclusive_boundary_lateness_duplicates_and_roots(event):
    engine = DetectionEngine(DetectionConfig(short_seconds=2, long_seconds=4))
    empty = engine.snapshot(event.root_id, event.session_id, 0, event.observed_at, health())
    assert empty.features_short.file_events == 0
    assert empty.features_short.event_rate == 0
    assert empty.features_short.mean_entropy is None
    one, boundary, later = at(event, 0), at(event, 2), at(event, 4)
    engine.consume(one)
    engine.consume(boundary)
    assert engine.consume(boundary).features_short.file_events == 2
    result = engine.consume(later)
    assert result.features_short.file_events == 2  # inclusive lower edge
    assert result.features_long.file_events == 3
    out_of_order = at(event, 3)
    assert engine.consume(out_of_order).features_short.file_events == 3
    too_late = at(event, 0)
    engine.consume(at(event, 5))
    result = engine.consume(too_late)
    assert 'late_event_discarded' in result.assessment.limitations
    assert too_late.event_id not in result.features_long.event_ids
    other = at(event, 5, root_id=uuid4())
    assert engine.consume(other).features_short.file_events == 1
    with pytest.raises(ValueError):
        engine.consume(later.model_copy(update={'relative_path': 'conflict'}))


def test_feature_counts_missing_unknown_and_available_zero(event):
    engine = DetectionEngine()
    first = at(event, 0, operation=Operation.CREATE, relative_path='a')
    # model_copy does not validate enums; use validated construction for updates.
    first = type(event).model_validate(first.model_dump())
    engine.consume(first, canary=False, entropy=EntropyObservation(status='available', bits_per_byte=0, sample_size=1),
                   signature=SignatureObservation(status='match'))
    directory = type(event).model_validate(at(event, 1, operation=Operation.DELETE, is_directory=True, relative_path='dir').model_dump())
    unknown = type(event).model_validate(at(event, 2, operation=Operation.DELETE, is_directory=None, relative_path='unknown').model_dump())
    move = type(event).model_validate(at(event, 3, operation=Operation.MOVE, relative_path='a', destination_path='b').model_dump())
    engine.consume(directory, canary=False)
    engine.consume(unknown, canary=None)
    f = engine.consume(move, canary=True).features_short
    assert (f.schema_version, f.file_events, f.create_count, f.move_count, f.delete_count) == (1, 2, 1, 1, 0)
    assert (f.unique_paths, f.directory_events, f.unknown_events, f.canary_events, f.canary_missing) == (2, 1, 1, 1, 1)
    assert sum(dict(f.proportions).values()) == pytest.approx(1)
    assert (f.entropy_count, f.mean_entropy, f.entropy_missing) == (1, 0, 1)
    assert (f.signature_count, f.signature_mismatches, f.signature_missing) == (1, 0, 1)


def test_scoring_and_monitor_quality_are_separate(event):
    config = DetectionConfig(rate_threshold=.1, paths_threshold=2, change_threshold=99)
    clean, degraded = DetectionEngine(config), DetectionEngine(config)
    first, second = at(event, 0), at(event, 1, relative_path='second')
    first_result = clean.consume(first, health=health())
    assert first_result.assessment.severity == 'low'  # one signal is insufficient
    clean.consume(second, health=health())
    degraded.consume(first, health=health())
    result = degraded.consume(second, health=health(state='degraded', dropped_events=1, processing_failures=1, queue_depth=10))
    expected = DetectionEngine(config)
    expected.consume(first, health=health())
    good = expected.consume(second, health=health())
    assert result.assessment.score == good.assessment.score
    assert result.assessment.severity == 'medium'
    assert 0 <= result.assessment.score <= 1
    assert result.assessment.quality == 'degraded'
    assert {'application_events_dropped', 'monitoring_processing_failure', 'monitoring_queue_saturated'} <= set(result.assessment.limitations)
    assert DetectionEngine(config).consume(first).assessment.quality == 'unavailable'
    assert 'entropy_unavailable_or_incomplete' in result.assessment.limitations


@pytest.mark.parametrize('kwargs', [dict(short_seconds=0), dict(short_seconds=61, long_seconds=60),
    dict(max_events_per_stream=0), dict(baseline_rate=0), dict(medium_threshold=.9),
    dict(weights=(('rate', 1.0),))])
def test_invalid_config(kwargs):
    with pytest.raises(ValueError): DetectionConfig(**kwargs)


def test_capacity_is_bounded_and_visible(event):
    engine = DetectionEngine(DetectionConfig(max_events_per_stream=2, max_streams=1))
    for i in range(3): result = engine.consume(at(event, i), health=health())
    assert result.features_long.file_events == 2
    assert result.assessment.quality == 'degraded'
    assert 'event_capacity_eviction' in result.assessment.limitations
    result = engine.consume(at(event, 4, root_id=uuid4()), health=health())
    assert 'stream_capacity_eviction' in result.assessment.limitations




def test_unknown_deletions_are_counted_without_file_or_risk_inference(event):
    engine = DetectionEngine(DetectionConfig(rate_threshold=.01, paths_threshold=1, change_threshold=1))
    unknown = type(event).model_validate(at(event, 0, operation=Operation.DELETE,
        is_directory=None, relative_path='unknown').model_dump())
    result = engine.consume(unknown, canary=False, health=health())
    assert result.features_short.unknown_delete_count == 1
    assert result.features_long.unknown_delete_count == 1
    assert result.features_short.unknown_events == 1
    assert result.features_short.file_events == result.features_short.delete_count == 0
    assert result.assessment.score == 0
    assert 'unknown_file_directory_classification' in result.assessment.limitations
