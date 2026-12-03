import json

import pytest

from app.evaluation.knowledge import evaluate


def test_combined_sets_use_one_reproducible_evaluation_entry_without_external_calls():
    from pathlib import Path
    root = Path(__file__).parents[1] / 'evaluation'
    result = evaluate([root / 'knowledge_cases.json', root / 'semantic_cases.json'])
    assert result['case_count'] == 34
    assert result['positive_count'] == 22 and result['negative_count'] == 12
    assert result['scope'] == 'retrieval_only' and result['semantic_service'] is False
    assert len(result['case_hash']) == 64
    assert result['negative_empty_rate'] == 1


def test_duplicate_cases_are_rejected_instead_of_inflating_the_sample_count(tmp_path):
    path = tmp_path / 'cases.json'
    path.write_text(json.dumps([{'query': '社区通知', 'scenario': 'all', 'expected': []}]), encoding='utf8')
    with pytest.raises(ValueError, match='重复'):
        evaluate([path, path])
