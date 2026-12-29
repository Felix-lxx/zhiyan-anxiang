"""A drawn route is one revision, including its intersections and undo."""
from copy import deepcopy
from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import road_network
from app.core.security import create_access_token
from test_exercise_world import exercise
from test_road_network_api import headers


def node(x, y, *, exit=False):
    return dict(id=str(uuid4()), name='西门出口' if exit else '小区路口', x=x, y=y, is_exit=exit)


def road(a, b, **overrides):
    return dict(id=str(uuid4()), name='西门支路', start_node_id=a['id'], end_node_id=b['id'],
                width_meters=4, status='open') | overrides


@pytest.fixture
def editor(client):
    auth = headers(client)
    project = client.post('/api/v1/communities', headers=auth, json={'name': '手绘小区'}).json()
    base = f"/api/v1/communities/{project['id']}/road-network"
    return client, auth, base


def save(client, auth, base, draft, status=200):
    result = client.post(base + '/edit', headers=auth, json=draft)
    assert result.status_code == status, result.text
    return result.json()


def test_draw_split_rewire_delete_and_undo_preserve_ids_and_connectivity(editor):
    client, auth, base = editor
    first = client.get(base, headers=auth).json()
    a, b, c = node(5.75, 10, exit=True), node(50, 10), node(80, 35.25)
    ab, bc = road(a, b), road(b, c, status='restricted', width_meters=3.6)
    draw = save(*editor, dict(revision=first['revision'], nodes=[a, b, c], edges=[ab, bc]))
    assert draw == client.get(base, headers=auth).json()
    assert draw['revision'] != first['revision']
    assert client.get(base + '/reachability', headers=auth).json()['reachable_nodes'] == 3
    junction = node(26.125, 10)
    split = save(*editor, dict(revision=draw['revision'], nodes=[a, b, c, junction],
                               edges=[dict(ab, end_node_id=junction['id']), road(junction, b), bc]))
    assert client.get(base + '/reachability', headers=auth).json()['reachable_nodes'] == 4
    rewire = save(*editor, dict(revision=split['revision'], nodes=[a, c],
                                edges=[dict(ab, end_node_id=c['id'])]))
    assert [e['id'] for e in rewire['edges']] == [ab['id']]
    assert client.get(base + '/reachability', headers=auth).json()['reachable_nodes'] == 2
    restored = save(*editor, dict(draw, revision=rewire['revision']))
    assert {e['id'] for e in restored['edges']} == {ab['id'], bc['id']}
    assert {n['id'] for n in restored['nodes']} == {a['id'], b['id'], c['id']}
    assert restored['revision'] == draw['revision']
    assert save(*editor, dict(first, revision=restored['revision'])) == first


def test_stale_tab_and_invalid_strokes_cannot_replace_network(editor):
    client, auth, base = editor
    a, b = node(1, 1), node(8, 1)
    empty = client.get(base, headers=auth).json()
    saved = save(*editor, dict(empty, nodes=[a, b], edges=[road(a, b)]))
    save(*editor, empty, 409)
    for edit in [
        dict(nodes=[a, a]), dict(nodes=[a]), dict(nodes=[a, dict(b, x=1)]),
        dict(nodes=[a, dict(b, x=-1)]), dict(nodes=[a, b, dict(node(4, 5), id='wrong')]),
        dict(edges=[road(a, b), road(b, a)]), dict(edges=[road(a, b, width_meters=0)]),
        dict(edges=[road(a, a)]), dict(edges=[road(a, b, end_node_id=str(uuid4()))]),
    ]:
        save(*editor, saved | edit, 422)
    assert client.get(base, headers=auth).json() == saved
    patched = client.patch(f"{base}/nodes/{b['id']}", json={'x': 11.75, 'y': 7.25}, headers=auth)
    assert patched.status_code == 200
    save(*editor, saved, 409)
    assert client.get(base, headers=auth).json()['revision'] != saved['revision']


def test_reject_foreign_ids_and_non_owner_even_for_empty_networks(editor):
    client, auth, base = editor
    other = client.post('/api/v1/communities', headers=auth, json={'name': '相邻社区'}).json()
    second = f"/api/v1/communities/{other['id']}/road-network"
    empty = client.get(base, headers=auth).json()
    a, b = node(2, 2), node(5, 5)
    ab = road(a, b)
    save(*editor, dict(empty, nodes=[a, b], edges=[ab]))
    second_empty = client.get(second, headers=auth).json()
    assert second_empty['revision'] != empty['revision']
    save(client, auth, second, dict(second_empty, nodes=[a]), 422)
    c, d = node(10, 4), node(20, 5)
    save(client, auth, second, dict(second_empty, nodes=[c, d], edges=[road(c, d, id=ab['id'])]), 422)
    save(client, auth, second, dict(second_empty, nodes=[c], edges=[road(c, a)]), 422)
    other_auth = {'Authorization': 'Bearer ' + create_access_token('neighbour')}
    save(client, other_auth, second, second_empty, 404)
    assert client.get(second, headers=auth).json() == second_empty


def test_building_clearance_includes_road_width_and_incident_edges(editor):
    client, auth, base = editor
    house = client.post(base.removesuffix('/road-network') + '/map-objects', headers=auth, json={
        'name': '中心住宅', 'object_type': 'building', 'geometry': {'x': 50, 'y': 50},
        'properties': {'width': 10, 'depth': 8},
    })
    assert house.status_code == 201
    current = client.get(base, headers=auth).json()
    a, b = node(10, 40), node(90, 40)
    ab = road(a, b)
    saved = save(*editor, dict(current, nodes=[a, b], edges=[ab]))
    for invalid in [
        dict(nodes=[a, dict(b, y=60)]), dict(nodes=[a, dict(b, x=50, y=50)]),
        dict(nodes=[dict(a, y=45), dict(b, y=45)]), dict(edges=[dict(ab, width_meters=14)]),
    ]:
        assert '中心住宅' in save(*editor, saved | invalid, 422)['detail']
    assert client.patch(f"{base}/nodes/{b['id']}", headers=auth, json={'y': 60}).status_code == 422
    assert client.post(base + '/nodes', headers=auth, json=node(50, 50)).status_code == 422
    assert client.post(base + '/edges', headers=auth, json=road(b, a)).status_code == 422
    assert client.get(base, headers=auth).json() == saved
    # Existing geometry can be edited incrementally after a building was moved.
    item = house.json()
    moved_house = client.patch(base.removesuffix('/road-network') + '/map-objects/' + item['id'],
                               headers=auth, json={'geometry': {'x': 50, 'y': 40}})
    assert moved_house.status_code == 200
    branch = node(10, 90)
    saved = save(*editor, dict(saved, nodes=[a, b, branch], edges=[ab, road(a, branch)]))
    assert len(saved['edges']) == 2
    rejected = client.post(base + '/edges', headers=auth,
                           json=road(a, branch, end_node_id=b['id']))
    assert rejected.status_code == 422


def test_failure_after_flush_rolls_back_whole_edit(editor, monkeypatch):
    client, auth, base = editor
    empty = client.get(base, headers=auth).json()
    a, b = node(4, 2), node(5, 9)
    original = save(*editor, dict(empty, nodes=[a, b], edges=[road(a, b)]))
    c = node(9, 7)
    def fail(*_):
        raise SQLAlchemyError('injected readback failure')
    with monkeypatch.context() as patch:
        patch.setattr(road_network, 'serialize_network', fail)
        save(*editor, dict(original, nodes=[dict(a, x=6), c], edges=[road(a, c)]), 503)
    assert client.get(base, headers=auth).json() == original


def test_new_route_is_used_in_new_world_only(exercise):
    client, auth, demo, root, *_ = exercise
    base = f"/api/v1/communities/{demo['community']['id']}/road-network"
    old = client.get(root, headers=auth).json()['simulation']['world']['road_network']
    draft = deepcopy(client.get(base, headers=auth).json())
    gate = next(n for n in draft['nodes'] if n['name'] == '北门出口')
    extension = node(4.5, 12)
    branch = road(gate, extension)
    draft['nodes'].append(extension)
    draft['edges'].append(branch)
    save(client, auth, base, draft)
    new = client.post(f"/api/v1/scenes/{demo['scene_id']}/drills", headers=auth,
                      json={'name': '路网更新后演练'})
    assert new.status_code == 201, new.text
    created = new.json()['simulation']['world']
    assert any(e['id'] == branch['id'] for e in created['road_network']['edges'])
    assert any(e['id'] == branch['id'] for e in created['spatial_network']['edges'])
    assert client.get(root, headers=auth).json()['simulation']['world']['road_network'] == old


def new_slot(client, auth, community, name, *, blank=True):
    created = client.post(community + '/workshop-slots', headers=auth, json={'name': name, 'blank': blank})
    assert created.status_code == 201, created.text
    return created.json()


def test_scene_scopes_all_road_tools_and_reachability(editor):
    client, auth, base = editor
    community = base.removesuffix('/road-network')
    public = client.get(base, headers=auth).json()
    first = new_slot(client, auth, community, '北门演练')
    second = new_slot(client, auth, community, '东门演练')
    version = first['versions'][-1]['community_version_id']
    selected, sibling = {'scene_id': first['id']}, {'scene_id': second['id']}
    other = client.get(base, headers=auth, params=sibling).json()
    empty = client.get(base, headers=auth, params=selected).json()
    assert len({public['revision'], other['revision'], empty['revision']}) == 3

    def change(method, path, data):
        result = client.request(method, base + path, headers=auth, params=selected, json=data)
        assert result.status_code in (200, 201), result.text
        assert result.json()['community_version_id'] == version
        return result.json()

    a = change('POST', '/nodes', node(8, 12, exit=True))
    b = change('POST', '/nodes', node(8, 20))
    segment = change('POST', '/edges', road(a, b))
    assert change('PATCH', '/nodes/' + b['id'], {'x': 8.25})['x'] == 8.25
    check = base + '/reachability'
    assert client.get(check, headers=auth, params=selected).json()['status'] == 'passed'
    change('PATCH', '/edges/' + segment['id'] + '/status', {'status': 'blocked'})
    report = client.get(check, headers=auth, params=selected).json()
    assert report['blocked_edge_count'] == 1 and report['unreachable_node_ids'] == [b['id']]
    assert client.get(check, headers=auth, params=sibling).json()['total_nodes'] == 0
    preview = client.get('/api/v1/scenes/' + first['id'] + '/exercise-map', headers=auth).json()
    assert preview['community_version_id'] == version
    assert preview['edges'][0]['id'] == segment['id'] and preview['edges'][0]['status'] == 'blocked'

    current = client.get(base, headers=auth, params=selected).json()
    save(client, auth, base, current, 409)
    # Even an otherwise valid revision cannot move IDs between sibling maps.
    assert client.patch(base + '/nodes/' + b['id'], headers=auth, params=sibling, json={'x': 42}).status_code == 404
    assert client.patch(base + '/edges/' + segment['id'] + '/status', headers=auth, params=sibling,
                        json={'status': 'open'}).status_code == 404
    assert client.post(base + '/edges', headers=auth, params=sibling, json=road(a, b)).status_code == 422
    assert client.post(base + '/edit', headers=auth, params=sibling,
                       json=dict(current, revision=other['revision'])).status_code == 422
    edited = client.post(base + '/edit', headers=auth, params=selected,
                         json=dict(empty, revision=current['revision']))
    assert edited.status_code == 200 and edited.json() == empty
    restored = client.post(base + '/edit', headers=auth, params=selected,
                           json=dict(current, revision=empty['revision']))
    assert restored.status_code == 200 and restored.json()['revision'] == current['revision']
    assert client.get(base, headers=auth).json() == public
    assert client.get(base, headers=auth, params=sibling).json() == other


def test_foreign_or_stale_scene_does_not_fall_back_to_public_map(editor):
    client, auth, base = editor
    own = new_slot(client, auth, base.removesuffix('/road-network'), '本区演练')
    second = client.post('/api/v1/communities', headers=auth, json={'name': '同一用户的其他社区'}).json()
    foreign = new_slot(client, auth, '/api/v1/communities/' + second['id'], '跨区演练')
    public = client.get(base, headers=auth).json()
    for scene_id in ['', str(uuid4()), foreign['id']]:
        params = {'scene_id': scene_id}
        assert client.get(base, headers=auth, params=params).status_code == 409
        assert client.post(base + '/nodes', headers=auth, params=params, json=node(8, 12)).status_code == 409
        assert client.get(base + '/reachability', headers=auth, params=params).status_code == 409
    other_auth = {'Authorization': 'Bearer ' + create_access_token('neighbour')}
    assert client.get(base, headers=other_auth, params={'scene_id': own['id']}).status_code == 404
    assert client.get(base, headers=auth).json() == public


def test_private_road_edit_reopens_only_its_scene_and_keeps_the_frozen_drill(exercise):
    client, auth, demo, *_ = exercise
    community = '/api/v1/communities/' + demo['community']['id']
    base = community + '/road-network'
    public = client.get(base, headers=auth).json()
    slot = new_slot(client, auth, community, '北门临时支路', blank=False)
    params = {'scene_id': slot['id']}
    scene = '/api/v1/scenes/' + slot['id']
    current = client.get(base, headers=auth, params=params).json()
    assert {n['id'] for n in current['nodes']}.isdisjoint(n['id'] for n in public['nodes'])

    def open_drill():
        published = client.post(scene + '/publish', headers=auth)
        assert published.status_code == 200, published.text
        created = client.post(scene + '/drills', headers=auth, json={'name': '私有底图演练'})
        assert created.status_code == 201, created.text
        return created.json()

    original = open_drill()
    before = original['simulation']['world']
    assert before['community_version_id'] == slot['versions'][-1]['community_version_id']
    assert {e['id'] for e in before['road_network']['edges']} == {e['id'] for e in current['edges']}

    def scene_status():
        scenes = client.get(community + '/scenes', headers=auth).json()
        return next(s['status'] for s in scenes if s['id'] == slot['id'])

    # A stale edit must roll back the draft transition as well as the road changes.
    assert client.post(base + '/edit', headers=auth, params=params, json=public).status_code == 409
    assert scene_status() == 'published'
    gate = next(n for n in current['nodes'] if n['name'] == '北门出口')
    end = node(4.5, 12)
    branch = road(gate, end)
    current['nodes'].append(end)
    current['edges'].append(branch)
    result = client.post(base + '/edit', headers=auth, params=params, json=current)
    assert result.status_code == 200, result.text
    assert scene_status() == 'draft'
    new = open_drill()['simulation']['world']
    assert any(e['id'] == branch['id'] for e in new['road_network']['edges'])
    old = client.get('/api/v1/drills/' + original['id'], headers=auth).json()['simulation']['world']
    assert old['road_network'] == before['road_network']
    assert client.get(base, headers=auth).json() == public
