import pytest
from fastapi import HTTPException

from app.services.scene_assistant import offline_reply
from app.services.assistant_focus import resolve_focus


def test_valve_focus_uses_only_snapshot_devices():
    valve = {'id': 'east:gas-valve', 'label': '东侧厨房燃气阀'}
    device = {'id': valve['id'], 'state': 'open'}
    indoor = {'equipment_layouts': [{'gas_valve': valve}], 'devices': [device]}
    data = {'simulation': {'environment': {'indoor': indoor}}}
    selection = {'kind': 'object', 'id': valve['id'], 'label': '伪造状态', 'detail': '已关闭'}
    focus = resolve_focus(data, selection)
    assert focus['label'] == valve['label'] and '打开' in focus['detail']
    reply, _ = offline_reply('现在下一步应该做什么？', {'selection': focus, 'historical': False})
    assert '东侧厨房燃气阀' in reply and '打开' in reply and '[S6]' in reply
    device['state'] = 'closed'
    assert '已关闭' in resolve_focus(data, selection)['detail']
    indoor['devices'] = []
    with pytest.raises(HTTPException) as exc:
        resolve_focus(data, selection)
    assert exc.value.status_code == 422
