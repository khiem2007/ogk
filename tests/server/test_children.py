from uuid import uuid4

import pytest

from server.tests.test_policy import policy_api, policy_payload, CHILD_ID, DEVICE_ID
from server.app.models.entities import Child, User
from server.app.auth.security import hash_password, utc_now


def test_parent_creates_profile_and_updates_timezone_in_signed_policy(policy_api):
    client, sessions, _ = policy_api
    response = client.post('/api/v1/children', json={'display_name': ' Bé An ', 'age_band': '6-8'})
    assert response.status_code == 201
    assert response.json()['display_name'] == 'Bé An'
    assert response.json()['timezone'] == 'Asia/Ho_Chi_Minh'
    assert client.put(f'/api/v1/devices/{DEVICE_ID}/policy', json={'expected_version': 0, 'policy': policy_payload()}).status_code == 200
    response = client.patch(f'/api/v1/children/{CHILD_ID}', json={'timezone': 'Asia/Tokyo', 'age_band': '12-14', 'consent_acknowledged_at': '2026-12-01T00:00:00Z'})
    assert response.status_code == 200
    assert response.json()['consent_acknowledged_at'] is not None
    snapshot = client.get(f'/api/v1/devices/{DEVICE_ID}/policy').json()
    assert snapshot['policy_version'] == 2
    assert snapshot['policy']['timezone'] == 'Asia/Tokyo'
    assert any(child['id'] == response.json()['id'] for child in client.get('/api/v1/auth/children').json())


@pytest.mark.parametrize('patch', [{}, {'timezone': None}, {'timezone': 'Invalid/Zone'}, {'display_name': ' '}, {'age_band': '18+'}])
def test_invalid_profile_updates_are_rejected(policy_api, patch):
    client, _, _ = policy_api
    assert client.patch(f'/api/v1/children/{CHILD_ID}', json=patch).status_code == 422


def test_profile_mutations_require_csrf_and_owner(policy_api):
    client, sessions, _ = policy_api
    owner, child = str(uuid4()), str(uuid4())
    with sessions() as db:
        db.add(User(id=owner, email='another@example.test', password_hash='hash', role='parent', created_at=utc_now()))
        db.flush()
        db.add(Child(id=child, owner_id=owner, display_name='Other child', timezone='UTC'))
        db.commit()
    assert client.patch(f'/api/v1/children/{child}', json={'display_name': 'Changed'}).status_code == 404
    client.headers.pop('X-CSRF-Token')
    assert client.post('/api/v1/children', json={'display_name': 'An', 'age_band': '6-8'}).status_code == 403


def test_child_view_reads_only_own_policy_and_cannot_mutate(policy_api):
    client, sessions, _ = policy_api
    payload = policy_payload()
    assert client.put(f'/api/v1/devices/{DEVICE_ID}/policy', json={'expected_version': 0, 'policy': payload}).status_code == 200
    with sessions() as db:
        db.add(User(id=str(uuid4()), email='child@example.test', password_hash=hash_password('child-password-123'), role='child-view', child_id=CHILD_ID, created_at=utc_now()))
        db.commit()
    login = client.post('/api/v1/auth/login', json={'email': 'child@example.test', 'password': 'child-password-123'})
    client.headers.update({'X-CSRF-Token': login.headers['X-CSRF-Token']})
    assert client.get(f'/api/v1/devices/{DEVICE_ID}/policy').status_code == 200
    assert client.get(f'/api/v1/devices/{uuid4()}/policy').status_code == 404
    assert client.put(f'/api/v1/devices/{DEVICE_ID}/policy', json={'expected_version': 1, 'policy': payload}).status_code == 403
    assert client.patch(f'/api/v1/children/{CHILD_ID}', json={'display_name': 'Changed'}).status_code == 403
    assert client.post('/api/v1/children', json={'display_name': 'An', 'age_band': '6-8'}).status_code == 403


def test_empty_category_domains_are_rejected_before_signing(policy_api):
    client, _, _ = policy_api
    payload = policy_payload()
    payload['domains']['category_rules'] = [{'category': 'games', 'decision': 'block', 'domains': []}]
    response = client.put(f'/api/v1/devices/{DEVICE_ID}/policy', json={'expected_version': 0, 'policy': payload})
    assert response.status_code == 422
    assert client.get(f'/api/v1/devices/{DEVICE_ID}/policy').status_code == 404
