"""Read GGUF metadata/native F32 tensors. Never dequantize or modify the source."""
import hashlib
import json
import math
import struct
import re
import os
from pathlib import Path

import numpy as np

RESEARCH_DIR = Path(__file__).resolve().parent


FORMATS = {0: 'B', 1: 'b', 2: 'H', 3: 'h', 4: 'I', 5: 'i', 6: 'f', 7: '?', 10: 'Q', 11: 'q', 12: 'd'}
# Native type: (elements per block, bytes per block); reject unhandled types.
BLOCKS = {0: (1, 4), 1: (1, 2), 2: (32, 18), 3: (32, 20), 6: (32, 22),
          7: (32, 24), 8: (32, 34), 10: (256, 84), 11: (256, 110),
          12: (256, 144), 13: (256, 176), 14: (256, 210), 15: (256, 292)}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()


def read_directory(path):
    size = Path(path).stat().st_size
    with Path(path).open('rb') as f:
        def unpack(fmt):
            length = struct.calcsize('<' + fmt)
            data = f.read(length)
            if len(data) != length:
                raise ValueError('Truncated GGUF header')
            return struct.unpack('<' + fmt, data)[0]

        def string():
            length = unpack('Q')
            if length > 16 * 1024 * 1024 or length > size - f.tell():
                raise ValueError('Invalid GGUF string bounds')
            return f.read(length).decode('utf8')

        def value(kind, depth=0):
            if kind in FORMATS:
                return unpack(FORMATS[kind])
            if kind == 8:
                return string()
            if kind == 9 and depth == 0:
                subtype, length = unpack('I'), unpack('Q')
                if length > 2_000_000 or subtype == 9:
                    raise ValueError('Invalid GGUF array')
                if subtype in FORMATS:
                    count = struct.calcsize('<' + FORMATS[subtype]) * length
                    if count > size - f.tell():
                        raise ValueError('Invalid GGUF array bounds')
                    f.seek(count, 1)
                else:
                    for _ in range(length):
                        value(subtype, depth + 1)
                return {'array_type': subtype, 'length': length}
            raise ValueError(f'Unsupported metadata type {kind}')

        if f.read(4) != b'GGUF' or unpack('I') != 3:
            raise ValueError('Expected little-endian GGUF v3')
        count, kv_count = unpack('Q'), unpack('Q')
        if not 0 < count < 10000 or kv_count > 10000:
            raise ValueError('Invalid GGUF counts')
        metadata = {}
        for _ in range(kv_count):
            key = string()
            if key in metadata:
                raise ValueError('Duplicate metadata key')
            metadata[key] = value(unpack('I'))
        alignment = metadata.get('general.alignment', 32)
        if type(alignment) is not int or alignment <= 0 or alignment > 65536 or alignment & (alignment - 1):
            raise ValueError('Invalid alignment')
        tensors = {}
        for _ in range(count):
            name, ndims = string(), unpack('I')
            if name in tensors or not 1 <= ndims <= 4:
                raise ValueError('Duplicate tensor or invalid dimensions')
            shape = [unpack('Q') for _ in range(ndims)]
            kind, offset = unpack('I'), unpack('Q')
            if kind not in BLOCKS or not all(0 < dim <= 10_000_000 for dim in shape):
                raise ValueError('Unhandled tensor type or invalid shape')
            block, width = BLOCKS[kind]
            if shape[0] % block or offset % alignment:
                raise ValueError('Invalid block alignment')
            length = math.prod(shape) // block * width
            tensors[name] = {'shape': shape, 'type': kind, 'offset': offset, 'bytes': length}
        data_offset = (f.tell() + alignment - 1) // alignment * alignment
        end = data_offset
        for tensor in sorted(tensors.values(), key=lambda t: t['offset']):
            start = data_offset + tensor['offset']
            if start < end or start + tensor['bytes'] > size:
                raise ValueError('Overlapping or out-of-bounds tensor bounds')
            tensor['absolute_offset'] = start
            end = start + tensor['bytes']
    return {'metadata': metadata, 'tensors': tensors, 'data_offset': data_offset, 'file_bytes': size}


def read_f32(path, directory, name):
    tensor = directory['tensors'][name]
    if tensor['type'] != 0:
        raise ValueError('Only native F32 is allowed; dequantization is not raw-parent recovery')
    if tensor['bytes'] > 1024 * 1024:
        raise ValueError('This inspection is bounded to small native F32 tensors')
    with Path(path).open('rb') as f:
        f.seek(tensor['absolute_offset'])
        data = f.read(tensor['bytes'])
    if len(data) != tensor['bytes']:
        raise ValueError('Short tensor read')
    result = np.frombuffer(data, dtype='<f4').copy()
    if not np.isfinite(result).all():
        raise ValueError('Nonfinite tensor')
    return result


def outside_digest(path, start, length):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for offset, count in [(0, start), (start + length, Path(path).stat().st_size - start - length)]:
            f.seek(offset)
            while count:
                chunk = f.read(min(count, 8 * 1024 * 1024))
                if not chunk:
                    raise ValueError('Unexpected EOF in byte audit')
                h.update(chunk)
                count -= len(chunk)
    return h.hexdigest()


def edit_research_copy(source, copy, name, values, expected_sha):
    """Bounded manual F32 change. Caller must unload the model before editing."""
    source, copy = Path(source), Path(copy)
    if (copy.is_symlink() or copy.name != 'scratch-model.gguf'
            or copy.resolve().parent != RESEARCH_DIR.resolve()
            or os.path.samefile(source, copy)):
        raise ValueError('Only the separate research scratch file may be edited')
    if not re.fullmatch(r'blk\.(?:[0-9]|[12][0-9]|3[0-5])\.attn_q_norm\.weight', name):
        raise ValueError('Only declared query-norm tensors may be edited')
    if digest(copy) != expected_sha:
        raise ValueError('Scratch hash mismatch; do not overwrite unexpected content')
    directory = read_directory(source)
    if read_directory(copy) != directory:
        raise ValueError('GGUF metadata/layout changed')
    original = read_f32(source, directory, name)
    new = np.asarray(values, dtype='<f4')
    if new.shape != original.shape or not np.isfinite(new).all():
        raise ValueError('Invalid native weight shape or values')
    relative = float(np.linalg.norm(new.astype(float) - original) / np.linalg.norm(original))
    if not np.isfinite(relative) or relative > 0.101:
        raise ValueError('Intervention exceeds predeclared 10 percent L2 bound')
    tensor = directory['tensors'][name]
    start, length = tensor['absolute_offset'], tensor['bytes']
    outside = outside_digest(source, start, length)
    if outside_digest(copy, start, length) != outside:
        raise ValueError('Non-target bytes already differ; refusing edit')
    with copy.open('r+b') as f:
        f.seek(start)
        if f.write(new.tobytes()) != length:
            raise OSError('Incomplete tensor write')
        f.flush()
        os.fsync(f.fileno())
    if outside_digest(copy, start, length) != outside:
        raise RuntimeError('Non-target bytes changed')
    np.testing.assert_array_equal(read_f32(copy, directory, name), new)
    return {'tensor': name, 'offset': start, 'bytes': length, 'original': original.tolist(),
            'updated': new.tolist(), 'relative_l2': relative, 'sha_before': expected_sha,
            'sha_after': digest(copy), 'outside_sha256': outside, 'outside_equal': True}


def inspect(path, out):
    directory = read_directory(path)
    rows = []
    for name, tensor in directory['tensors'].items():
        if tensor['type'] != 0:
            continue
        a = read_f32(path, directory, name).astype(np.float64)
        rows.append({'name': name, **tensor, 'min': float(a.min()), 'max': float(a.max()),
                     'rms': float(np.sqrt(np.mean(a * a))), 'median_abs': float(np.median(abs(a))),
                     'top_abs_indices': np.argsort(abs(a))[-8:][::-1].tolist(),
                     'top_abs_values': a[np.argsort(abs(a))[-8:][::-1]].tolist(),
                     'sha256': hashlib.sha256(a.astype('<f4').tobytes()).hexdigest()})
    report = {'path': str(path), 'sha256': digest(path), 'directory': directory, 'native_f32': rows,
              'scope': 'Actual stored F32 values only; quantized matrices not reconstructed. No weight writes.'}
    with Path(out).open('x', encoding='utf8') as f:
        json.dump(report, f, indent=2)
    print(json.dumps({'sha256': report['sha256'], 'native_f32_tensors': len(rows),
                      'qk_norms': [r for r in rows if 'attn_q_norm' in r['name'] or 'attn_k_norm' in r['name']]}))


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('model', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    inspect(args.model, args.output)
