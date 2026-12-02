"""Runtime status regressions for the local API."""
import psutil
from fastapi.testclient import TestClient

from backend.app.api import create_app
from backend.tests.test_ml_integration import fixture_runtime


def test_injected_model_status_before_monitoring(tmp_path, event):
    model = fixture_runtime(event)  # In-memory test fixture, not a deployed model.
    app = create_app(database_path=tmp_path / 'api.sqlite', capability='x' * 48, ml_runtime=model)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 12345)) as client:
        headers = {'X-AegisFS-Capability': 'x' * 48}
        capabilities = client.get('/api/v1/capabilities', headers=headers).json()['data']
        status = client.get('/api/v1/ml/status', headers=headers).json()['data']
        assert capabilities['model'] == status['state'] == 'model_ready'
        assert status['model_version'] == model.model.data['model_version']
        assert client.get('/api/v1/monitoring/status', headers=headers).json()['data']['monitoring']['state'] == 'stopped'


def test_process_measurement_constructor_failure_is_unavailable(tmp_path, monkeypatch):
    app = create_app(database_path=tmp_path / 'api.sqlite', capability='x' * 48)
    def denied():
        raise psutil.AccessDenied()
    monkeypatch.setattr('backend.app.api.psutil.Process', denied)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 12345)) as client:
        response = client.get('/api/v1/status', headers={'X-AegisFS-Capability': 'x' * 48})
        assert response.status_code == 200
        assert response.json()['data']['resources']['backend_rss_bytes'] is None
