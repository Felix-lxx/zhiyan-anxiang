"""Private custom maps, draft persistence and migration through the public API."""
from uuid import uuid4

import pytest

from test_road_network_api import headers


@pytest.fixture
def workshop(client):
    auth = headers(client)

    def api(method, path, data=None, status=None):
        result = client.request(method, '/api/v1'+path, json=data, headers=auth)
        if status:
            assert result.status_code == status, result.text[:400]
        else:
            assert result.is_success, result.text[:400]
        return result.json()

    community = api('POST', '/communities/demo', {})
    return api, '/communities/'+community['id']


def test_blank_map_persists_incomplete_work_without_changing_another_slot_or_public_map(workshop):
    api, base = workshop
    main = api('GET', base+'/exercise-map')
    empty = api('POST', base+'/workshop-slots', {'name':'空白社区', 'blank':True}, 201)
    other = api('POST', base+'/workshop-slots', {'name':'副本', 'blank':False}, 201)
    scene = '/scenes/'+empty['id']
    second = '/scenes/'+other['id']
    site = api('GET', scene+'/exercise-map')
    assert not site['objects'] and not site['nodes'] and not site['edges']
    copy = api('GET', second+'/exercise-map')
    assert copy['community_version_id'] != main['community_version_id'] != site['community_version_id']
    for key in ('nodes', 'edges', 'objects'):
        assert sorted(o['name'] for o in copy[key]) == sorted(o['name'] for o in main[key])
        assert {o['id'] for o in copy[key]}.isdisjoint(o['id'] for o in main[key])
    assert [v['id'] for v in api('GET', base)['versions']] == [main['community_version_id']]
    check = {'title':'核对值班情况', 'object_id':None, 'deadline_seconds':75}
    api('PATCH', scene+'/parameters', {'fire_source_type':'custom', 'resident_count':0, 'inspection_tasks':[check]})
    partial = api('PATCH', scene+'/parameters', {'fire_source_type':'custom', 'wind_direction':'东风'})
    assert partial['versions'][-1]['parameters']['inspection_tasks'] == [check]
    reopened = api('POST', base+'/workshop-slots/'+empty['id']+'/open')
    assert reopened == partial
    assert not api('POST', scene+'/validate')['passed']
    api('POST', scene+'/publish', status=422)
    api('POST', scene+'/drills', {'name':'不能启动未发布草稿'}, 422)
    assert api('POST', second+'/validate')['passed']
    assert api('GET', second+'/exercise-map') == copy
    assert api('GET', base+'/exercise-map') == main


@pytest.mark.parametrize(('residents', 'elders'), [(0, 0), (12, 2)])
def test_history_uses_the_frozen_roster_including_placed_elders(workshop, residents, elders):
    api, base = workshop
    slot = api('POST', base+'/workshop-slots', {'name':'清点练习', 'blank':False})
    scene = '/scenes/'+slot['id']
    placements = [dict(kind='elder', x=20, y=43, count=elders)] if elders else []
    api('PATCH', scene+'/parameters', dict(fire_source_type='custom', resident_count=residents, placements=placements))
    api('POST', scene+'/publish')
    drill = api('POST', scene+'/drills', {'name':'开场人数核对'})
    # Editing the template after creation must not change history.
    api('PATCH', scene+'/parameters', dict(fire_source_type='custom', resident_count=7, placements=[]))
    history = api('GET', base+'/drill-history')
    assert history['items'][0]['id'] == drill['id']
    assert history['items'][0]['resident_count'] == history['latest_unfinished']['resident_count'] == residents + elders


def test_legacy_published_layout_migrates_references_once_and_preserves_old_round(workshop):
    api, base = workshop
    template = next(t for t in api('GET','/scene-templates') if t['code']=='outdoor_patrol')
    source = api('GET', base+'/exercise-map')
    house = next(o for o in source['objects'] if o['name']=='1 号楼')
    gate = next(n for n in source['nodes'] if n['name']=='北门出口')
    via = next(n for n in source['nodes'] if n['name']=='北侧路口')
    road = next(e for e in source['edges'] if '南门' in e['name'])
    layout = dict(fire_source_type='custom', resident_count=3, placements=[
        dict(kind='elder', x=0, y=0, object_id=house['id'], floor=1),
        dict(kind='fire', x=0, y=0, object_id=house['id'], floor=2, fire_type='kitchen'),
        dict(kind='block', x=80, y=84, edge_ids=[road['id']])],
        escape_routes=[dict(building_id=house['id'], exit_node_id=gate['id'], via_node_ids=[via['id']])],
        inspection_tasks=[dict(title='核验楼门', object_id=house['id'], deadline_seconds=90)])
    old = api('POST', base+'/scenes', dict(name='已发布的自由布置', template_id=template['id'], layout=layout))
    scene = '/scenes/'+old['id']
    api('POST', scene+'/publish')
    before = api('POST', scene+'/drills', {'name':'迁移前的演练'})
    action = base+'/workshop-slots/'+old['id']+'/open'
    migrated = api('POST', action)
    assert migrated['status']=='draft' and len(migrated['versions'])==2
    assert migrated['versions'][0]['parameters']==old['versions'][0]['parameters']
    assert migrated['versions'][0]['status']=='published'
    assert api('POST', action)==migrated
    site = api('GET', scene+'/exercise-map')
    names = {o['name']:o['id'] for key in ('objects','nodes','edges') for o in site[key]}
    params = migrated['versions'][-1]['parameters']
    assert all(p['object_id']==names[house['name']] for p in params['placements'][:2])
    assert params['placements'][2]['edge_ids']==[names[road['name']]]
    assert params['inspection_tasks'][0]['object_id']==names[house['name']]
    assert params['escape_routes']==[dict(building_id=names[house['name']], exit_node_id=names[gate['name']],
                                          via_node_ids=[names[via['name']]])]
    assert api('GET', base+'/exercise-map')==source
    api('POST', scene+'/publish')
    after = api('POST', scene+'/drills', {'name':'迁移后的演练'})
    assert after['simulation']['world']['community_version_id']==site['community_version_id']
    assert api('GET', '/drills/'+before['id'])['simulation']['world']==before['simulation']['world']


def test_private_draft_allows_live_population(workshop):
    api, base = workshop
    slot = api('POST', base+'/workshop-slots', dict(name='现场布置', blank=False))
    scene = '/scenes/'+slot['id']
    api('PATCH', scene+'/parameters', dict(fire_source_type='custom', resident_count=0))
    assert api('POST', scene+'/validate')['passed']
    api('POST', scene+'/publish')
    sandbox = api('POST', scene+'/drills', {'name': '现场布置人员'})
    assert sandbox['simulation']['summary']['total'] == 0


def test_private_draft_checks_references_at_publish(workshop):
    api, base = workshop
    slot = api('POST', base+'/workshop-slots', dict(name='发布检查', blank=False))
    scene = '/scenes/'+slot['id']
    def edit(**fields):
        return api('PATCH', scene+'/parameters', dict(fire_source_type='custom', **fields))

    absent = str(uuid4())
    edit(resident_count=3, placements=[dict(kind='elder', x=0, y=0, object_id=absent)])
    assert not api('POST', scene+'/validate')['passed']
    edit(placements=[], inspection_tasks=[dict(title='错误的检查位置', object_id=absent, deadline_seconds=45)])
    api('POST', scene+'/publish', status=422)
    edit(inspection_tasks=[], escape_routes=[dict(exit_node_id=absent)])
    api('POST', scene+'/publish', status=422)
    edit(escape_routes=[])
    api('POST', scene+'/publish')
    before = api('POST', scene+'/drills', {'name':'纯疏散'})
    assert before['simulation']['summary']['total']==3
    site = api('GET', scene+'/exercise-map')
    house = next(o for o in site['objects'] if o['type']=='building')
    api('PATCH', base+'/map-objects/'+house['id']+'?scene_id='+slot['id'], {'name':'独立楼栋'})
    modified = api('POST', base+'/workshop-slots/'+slot['id']+'/open')
    assert modified['status']=='draft' and len(modified['versions'])==2
    api('POST', scene+'/drills', {'name':'未重新发布'}, 422)
    api('POST', scene+'/publish')
    assert api('GET', '/drills/'+before['id'])['simulation']['world']==before['simulation']['world']
    latest = api('POST', scene+'/drills', {'name':'新地图'})
    assert any(o['name']=='独立楼栋' for o in latest['simulation']['world']['objects'])


def test_other_community_and_fixed_scenes_are_not_editable_as_custom_maps(workshop):
    api, base = workshop
    fixed = next(t for t in api('GET','/scene-templates') if t['code']=='kitchen_fire')
    case = api('POST', base+'/scenes', dict(name='固定演练', template_id=fixed['id']))
    api('POST', base+'/workshop-slots/'+case['id']+'/open', status=422)
    slot = api('POST', base+'/workshop-slots', dict(name='仅本社区', blank=False))
    other = api('POST', '/communities', {'name':'另外的小区'})
    api('POST', '/communities/'+other['id']+'/workshop-slots/'+slot['id']+'/open', status=422)
    assert api('POST', base+'/workshop-slots/'+slot['id']+'/open')==slot


def test_blank_slot_can_draw_an_entire_community_then_reopen_publish_and_run(workshop):
    api, base = workshop
    home = api('GET', base+'/exercise-map')
    slot = api('POST', base+'/workshop-slots', dict(name='手绘社区', blank=True))
    suffix = '?scene_id='+slot['id']
    path = '/scenes/'+slot['id']
    original = api('GET', path+'/exercise-map')
    assert original['objects']==[] and not original['nodes']
    building = api('POST', base+'/map-objects'+suffix, dict(name='临街住宅', object_type='building',
        geometry=dict(x=50, y=30), properties=dict(width=8, depth=6, floors=2)))
    api('POST', base+'/map-objects'+suffix, dict(name='路边广场', object_type='assembly_point',
        geometry=dict(x=8, y=8)))
    road = base+'/road-network'
    gate = api('POST', road+'/nodes'+suffix, dict(name='西门', x=12, y=10, is_exit=True))
    junction = api('POST', road+'/nodes'+suffix, dict(name='楼下', x=50, y=45, is_exit=False))
    api('POST', path+'/publish', status=422)
    api('POST', road+'/edges'+suffix, dict(name='小区主路', start_node_id=gate['id'],
                                          end_node_id=junction['id'], width_meters=4, status='open'))
    api('PATCH', path+'/parameters', dict(fire_source_type='custom', resident_count=1,
        placements=[dict(kind='elder', object_id=building['id'], floor=2, x=50, y=30, needs_escort=False)],
        escape_routes=[dict(building_id=building['id'], exit_node_id=gate['id'], via_node_ids=[junction['id']])],
        inspection_tasks=[dict(title='核对临街住宅', object_id=building['id'], deadline_seconds=60)]))
    saved = api('POST', base+'/workshop-slots/'+slot['id']+'/open')
    assert len(saved['versions'])==1
    assert api('GET', path+'/exercise-map')['community_version_id']==original['community_version_id']
    api('POST', path+'/publish')
    run = api('POST', path+'/drills', dict(name='疏散和巡查'))
    assert run['simulation']['summary']['total']==2
    active = api('PATCH', '/drills/'+run['id']+'/state', dict(action='start'))
    assert any(t['title']=='核对临街住宅' and t['status']=='pending' for t in active['tasks'])
    api('PATCH', road+'/nodes/'+junction['id']+suffix, dict(x=52, y=46))
    switched = api('POST', base+'/workshop-slots/'+slot['id']+'/open')
    assert switched['status']=='draft' and len(switched['versions'])==2
    assert api('GET', '/drills/'+run['id'])['simulation']['world']==active['simulation']['world']
    assert api('GET', base+'/exercise-map')==home


def test_legacy_draft_open_rolls_back_all_copies_on_error(workshop, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from app.services import workshop_slots
    api, base = workshop
    original = api('GET', base+'/exercise-map')
    template = next(t for t in api('GET','/scene-templates') if t['code']=='outdoor_patrol')
    old = api('POST', base+'/scenes', dict(name='待移入存档', template_id=template['id'],
                                          layout=dict(fire_source_type='custom')))
    action = base+'/workshop-slots/'+old['id']+'/open'
    def fail(*args, **kwargs):
        raise SQLAlchemyError('simulated interrupted migration')
    with monkeypatch.context() as patch:
        patch.setattr(workshop_slots, 'save_draft', fail)
        api('POST', action, status=503)
    assert api('GET', '/scenes/'+old['id']+'/exercise-map')==original
    copy = api('POST', action)
    assert len(copy['versions'])==1
    assert copy['versions'][0]['community_version_id']!=original['community_version_id']
    assert api('POST', action)==copy
