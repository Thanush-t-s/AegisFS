"""Best-effort process identity observation, never process control or attribution."""
from datetime import datetime, timezone
from pathlib import PurePosixPath, PureWindowsPath

import psutil


def observe_process(pid: int, *, expected_creation_time: datetime | None = None) -> dict:
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        raise ValueError('pid must be a positive integer')
    if expected_creation_time is not None:
        if not isinstance(expected_creation_time, datetime) or expected_creation_time.utcoffset() is None:
            raise ValueError('expected creation time must be timezone-aware')
        expected_creation_time = expected_creation_time.astimezone(timezone.utc)
    result = {'schema_version': 1, 'pid': pid, 'observed_at': datetime.now(timezone.utc).isoformat(),
              'status': 'unavailable', 'creation_time': None, 'executable_name': None,
              'identity': 'unverified', 'attribution': 'unavailable',
              'limitations': ['Process identity does not establish file-operation attribution.',
                              'Process observations are subject to races and PID reuse.']}
    try:
        process = psutil.Process(pid)
        creation = datetime.fromtimestamp(process.create_time(), timezone.utc)
        result['creation_time'] = creation.isoformat()
        if expected_creation_time is not None and abs((creation - expected_creation_time).total_seconds()) > 0.001:
            result['status'] = 'identity_mismatch'
            result['identity'] = 'mismatch'
            return result
        name = process.name()
        # Do not export executable paths even if a platform/provider returns one.
        result['executable_name'] = PurePosixPath(PureWindowsPath(name).name).name[:255]
        if not process.is_running():
            result['status'] = 'disappeared'
            result['executable_name'] = None
            return result
        result['status'] = 'available'
        result['identity'] = 'matched' if expected_creation_time is not None else 'unverified'
    except psutil.AccessDenied:
        result['status'] = 'access_denied'
    except (psutil.NoSuchProcess, psutil.ZombieProcess):
        result['status'] = 'disappeared'
    except (OSError, ValueError, OverflowError):
        result['status'] = 'unavailable'
    return result
