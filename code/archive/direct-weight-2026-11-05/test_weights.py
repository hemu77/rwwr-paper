import struct
from pathlib import Path

import numpy as np
import pytest

from weights import read_directory, read_f32, edit_research_copy, digest


def string(value):
    data = value.encode()
    return struct.pack('<Q', len(data)) + data


def fixture(path, *, offset=0, kind=0):
    data = b'GGUF' + struct.pack('<IQQ', 3, 1, 2)
    data += string('general.alignment') + struct.pack('<II', 4, 32)
    data += string('ignored.array') + struct.pack('<IIQ', 9, 8, 2)
    data += string('hello') + string('world')
    data += string('blk.0.attn_q_norm.weight')
    data += struct.pack('<IQIQ', 1, 256 if kind == 12 else 4, kind, offset)
    data += bytes((-len(data)) % 32)
    data += bytes(144) if kind == 12 else np.array([1, 2, 3, 4], dtype='<f4').tobytes()
    path.write_bytes(data)


def test_native_f32_values_and_alignment(tmp_path):
    path = tmp_path / 'tiny.gguf'
    fixture(path)
    directory = read_directory(path)
    assert directory['data_offset'] % 32 == 0
    assert directory['metadata']['general.alignment'] == 32
    assert directory['metadata']['ignored.array'] == {'array_type': 8, 'length': 2}
    np.testing.assert_array_equal(read_f32(path, directory, 'blk.0.attn_q_norm.weight'), [1, 2, 3, 4])


def test_quantized_payload_is_not_presented_as_raw_f32(tmp_path):
    path = tmp_path / 'tiny.gguf'
    fixture(path, kind=12)
    directory = read_directory(path)
    with pytest.raises(ValueError, match='native F32'):
        read_f32(path, directory, 'blk.0.attn_q_norm.weight')


def test_out_of_bounds_and_wrong_magic_fail_closed(tmp_path):
    path = tmp_path / 'tiny.gguf'
    fixture(path, offset=4096)
    with pytest.raises(ValueError, match='bounds'):
        read_directory(path)
    path.write_bytes(b'NOPE' + bytes(32))
    with pytest.raises(ValueError, match='GGUF'):
        read_directory(path)


def test_nonfinite_native_weight_is_rejected(tmp_path):
    path = tmp_path / 'bad.gguf'
    fixture(path)
    raw = bytearray(path.read_bytes())
    raw[-4:] = struct.pack('<f', float('nan'))
    path.write_bytes(raw)
    with pytest.raises(ValueError, match='Nonfinite'):
        read_f32(path, read_directory(path), 'blk.0.attn_q_norm.weight')


def test_edit_preserves_other_bytes_and_restores_exactly(tmp_path, monkeypatch):
    import weights
    monkeypatch.setattr(weights, 'RESEARCH_DIR', tmp_path)
    source, copy = tmp_path / 'stock.gguf', tmp_path / 'scratch-model.gguf'
    fixture(source)
    copy.write_bytes(source.read_bytes())
    original = digest(source)
    changed = edit_research_copy(source, copy, 'blk.0.attn_q_norm.weight', [1.1, 2.2, 3.3, 4.4], original)
    assert changed['sha_after'] != original
    assert changed['outside_equal']
    np.testing.assert_allclose(read_f32(copy, read_directory(copy), 'blk.0.attn_q_norm.weight'), [1.1, 2.2, 3.3, 4.4])
    restored = edit_research_copy(source, copy, 'blk.0.attn_q_norm.weight', [1, 2, 3, 4], changed['sha_after'])
    assert restored['sha_after'] == digest(source) == original


def test_edit_refuses_wrong_target_shape_hash_and_nan(tmp_path, monkeypatch):
    import weights
    monkeypatch.setattr(weights, 'RESEARCH_DIR', tmp_path)
    source, copy = tmp_path / 'stock.gguf', tmp_path / 'scratch-model.gguf'
    fixture(source)
    copy.write_bytes(source.read_bytes())
    original = digest(source)
    for dest, values, expected in [(source, [1, 2, 3, 4], original),
                                   (copy, [1, 2], original),
                                   (copy, [1, 2, 3, float('nan')], original),
                                   (copy, [1, 2, 3, 4], 'bad')]:
        with pytest.raises(ValueError):
            edit_research_copy(source, dest, 'blk.0.attn_q_norm.weight', values, expected)
    assert digest(source) == digest(copy) == original


@pytest.mark.parametrize('duplicate', [False, True])
def test_overlapping_or_duplicate_tensor_rejected(tmp_path, duplicate):
    path = tmp_path / 'overlap.gguf'
    data = b'GGUF' + struct.pack('<IQQ', 3, 2, 0)
    for name in ['a', 'a' if duplicate else 'b']:
        data += string(name) + struct.pack('<IQIQ', 1, 4, 0, 0)
    data += bytes((-len(data)) % 32) + bytes(16)
    path.write_bytes(data)
    with pytest.raises(ValueError, match='Duplicate|Overlapping'):
        read_directory(path)
