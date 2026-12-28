from app.core.security import create_access_token


def headers(username='admin'):
    return {'Authorization': 'Bearer ' + create_access_token(username)}


def profile_data(**changes):
    return {'display_name': '安巷值班员', 'organization': '安巷社区', 'text_size': 'large',
            'reduced_motion': True, 'default_community_id': None, 'revision': 0, **changes}


def test_profile_persists_and_isolates_accounts(client):
    assert client.get('/api/v1/account/profile').status_code == 401
    before = client.get('/api/v1/account/profile', headers=headers()).json()
    assert before['revision'] == 0
    response = client.patch('/api/v1/account/profile', headers=headers(), json=profile_data())
    assert response.status_code == 200, response.text
    restored = client.get('/api/v1/account/profile', headers=headers()).json()
    assert restored['display_name'] == '安巷值班员'
    assert restored['text_size'] == 'large' and restored['reduced_motion'] is True
    assert restored['revision'] == 1 and restored['updated_at']
    other = client.get('/api/v1/account/profile', headers=headers('another')).json()
    assert other['display_name'] == 'another' and other['organization'] == ''


def test_work_details_are_preferences_and_survive_older_clients(client):
    path = '/api/v1/account/profile'
    before = client.get(path, headers=headers()).json()
    work = dict(job_title='社区安全员', duty_area='南侧片区', duty_shift='夜班', drill_role='物业/网格员')
    assert client.patch(path, headers=headers(), json=profile_data(**work)).status_code == 200
    result = client.patch(path, headers=headers(), json=profile_data(revision=1)).json()
    assert all(result[k] == value for k, value in work.items())
    assert result['role'] == before['role']
    assert client.get(path, headers=headers('other')).json()['duty_area'] == ''
    for invalid in ({'drill_role': '系统管理员'}, {'duty_shift': '无效'}, {'job_title': '岗' * 65}):
        assert client.patch(path, headers=headers(), json=profile_data(revision=2, **invalid)).status_code == 422


def test_profile_validation_and_concurrent_edit_protection(client):
    assert client.patch('/api/v1/account/profile', headers=headers(), json=profile_data(display_name='   ')).status_code == 422
    assert client.patch('/api/v1/account/profile', headers=headers(), json=profile_data(role='系统管理员')).status_code == 422
    assert client.patch('/api/v1/account/profile', headers=headers(), json=profile_data()).status_code == 200
    assert client.patch('/api/v1/account/profile', headers=headers(), json=profile_data(display_name='过期页面')).status_code == 409
    assert client.get('/api/v1/account/profile', headers=headers()).json()['display_name'] == '安巷值班员'
    assert client.patch('/api/v1/account/profile', headers=headers(), json=profile_data(display_name='新的名称', revision=1)).status_code == 200
    assert client.get('/api/v1/account/profile', headers=headers()).json()['revision'] == 2


def test_default_community_and_activity_are_owner_scoped(client):
    demo = client.post('/api/v1/communities/demo-ready', headers=headers()).json()
    community = demo['community']['id']
    saved = client.patch('/api/v1/account/profile', headers=headers(), json=profile_data(default_community_id=community))
    assert saved.status_code == 200, saved.text
    forbidden = client.patch('/api/v1/account/profile', headers=headers('another'), json=profile_data(default_community_id=community))
    assert forbidden.status_code == 422
    own = client.get('/api/v1/account/activity', headers=headers()).json()
    assert own['community_count'] == 1 and own['drill_count'] >= 1
    assert own['recent'][0]['community_id'] == community
    assert own['recent'][0]['score'] is None  # no invented score for an unfinished drill
    other = client.get('/api/v1/account/activity', headers=headers('another')).json()
    assert other['drill_count'] == 0 and other['recent'] == []


def test_personal_overview_can_match_the_filtered_archive_without_losing_records(client):
    from app.api.routes import operations
    from app.models.operations import DrillSession
    client.post('/api/v1/communities/demo-ready', headers=headers()).raise_for_status()
    activity = '/api/v1/account/activity'
    original = client.get(activity, headers=headers()).json()
    run_id = original['recent'][0]['id']
    with operations.SessionLocal() as session:
        session.get(DrillSession, run_id).name = '实训验收 · 复测'
        session.commit()
    display = client.get(activity + '?include_test=false', headers=headers()).json()
    assert display['drill_count'] == original['drill_count'] - 1
    assert all(row['id'] != run_id for row in display['recent'])
    assert client.get(activity, headers=headers()).json()['recent'][0]['id'] == run_id
