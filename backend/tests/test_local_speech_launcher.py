"""The optional local models must also start from Windows PowerShell 5.1."""
from pathlib import Path
import shutil
import subprocess

import pytest


LAUNCHER = Path(__file__).resolve().parents[2] / 'scripts' / 'qwen-local.ps1'


def test_windows_powershell_decodes_launcher():
    data = LAUNCHER.read_bytes()
    # PS5 uses the system ANSI codepage for scripts that lack the UTF-8 marker.
    assert data.isascii() or data.startswith(b'\xef\xbb\xbf')
    if shell := shutil.which('powershell.exe'):
        result = subprocess.run([shell, '-NoProfile', '-NonInteractive', '-Command',
              '$t=$null;$e=$null;$null=[System.Management.Automation.Language.Parser]::ParseFile('
              '(Resolve-Path scripts/qwen-local.ps1).Path,[ref]$t,[ref]$e);exit $e.Count'],
              cwd=LAUNCHER.parents[1], capture_output=True, timeout=15)
        assert result.returncode == 0


@pytest.mark.parametrize('device', ['cpu', 'auto', 'cuda'])
def test_tts_device_selection(device, monkeypatch):
    monkeypatch.syspath_prepend(str(LAUNCHER.parent))
    from qwen_device import choose_device
    assert choose_device(device, available=True, free_bytes=5 * 1024**3) == ('cpu' if device == 'cpu' else 'cuda')
    if device == 'cuda':
        with pytest.raises(RuntimeError):
            choose_device(device, available=False, free_bytes=0)
    else:
        assert choose_device(device, available=False, free_bytes=0) == 'cpu'
        assert choose_device(device, available=True, free_bytes=2 * 1024**3) == 'cpu'


def test_greedy_graph_never_replaces_sampling_or_unsupported_shapes(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.syspath_prepend(str(LAUNCHER.parent))
    from qwen_graph import compatible

    sample = SimpleNamespace(shape=(1, 2, 1024), dtype='bfloat16', device='cuda')
    options = dict(inputs_embeds=sample, do_sample=False, max_new_tokens=15, return_dict_in_generate=True)
    assert compatible(sample, 15, (), options)
    assert not compatible(sample, 15, (), {**options, 'do_sample': True})
    assert not compatible(sample, 15, (), {**options, 'max_new_tokens': 12})
    assert not compatible(sample, 15, (1,), options)
    assert not compatible(sample, 15, (), {**options, 'num_beams': 3})
    for changed in [dict(shape=(2, 2, 1024)), dict(dtype='float32'), dict(device='cpu')]:
        other = SimpleNamespace(**{**vars(sample), **changed})
        assert not compatible(sample, 15, (), {**options, 'inputs_embeds': other})
