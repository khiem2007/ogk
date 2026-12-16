from fastapi import FastAPI
from fastapi.testclient import TestClient
from server.app.dashboard import mount_dashboard


def test_built_dashboard_and_api_share_origin_without_source_exposure(tmp_path):
    build = tmp_path / 'dist'
    build.mkdir()
    (build / 'index.html').write_text('<html>Dashboard</html>', encoding='utf-8')
    (build / 'app.js').write_text('console.log("dashboard")', encoding='utf-8')
    (tmp_path / 'secret.txt').write_text('private', encoding='utf-8')
    app = FastAPI()
    @app.get('/api/v1/health')
    def health():
        return {'status': 'ok'}
    assert mount_dashboard(app, build)
    with TestClient(app) as client:
        assert client.get('/').text == '<html>Dashboard</html>'
        assert client.get('/app.js').status_code == 200
        assert client.get('/api/v1/health').json() == {'status': 'ok'}
        assert client.get('/api/v1/missing').status_code == 404
        assert client.get('/%2e%2e/secret.txt').status_code == 404
        assert client.get('/server/app/main.py').status_code == 404


def test_api_starts_without_dashboard_build(tmp_path):
    assert not mount_dashboard(FastAPI(), tmp_path)
