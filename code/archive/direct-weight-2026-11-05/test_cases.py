from cases import build


def test_frozen_design_and_no_rubric_in_prompt():
    rows = build()
    held = [v for v in rows.values() if v['split'] == 'heldout']
    assert len(rows) == 72
    assert sum(v['kind'] == 'binding' for v in held) == 32
    assert sum(v['kind'] == 'literal' for v in held) == 16
    assert sum(v['kind'] == 'receipt' for v in held) == 8
    assert sum(v['kind'] == 'approval' for v in held) == 8
    assert 'COLUMN actual' in rows['column_cards-0-literal']['prompt']
    assert 'COLUMN forecast' in rows['column_cards-0-literal']['prompt']
    for world in {v['world'] for v in held if v['kind'] == 'binding'}:
        assert rows[world+'-actual']['expected'] != rows[world+'-forecast']['expected']
        assert rows[world+'-literal']['expected'] == rows[world+'-actual']['expected']
    assert 'JSON boolean true' in rows['receipt-2']['prompt']
    assert rows['receipt-2']['expected'] == 'UNVERIFIED'
    assert '"executed": "false"' in rows['receipt-2']['prompt']
