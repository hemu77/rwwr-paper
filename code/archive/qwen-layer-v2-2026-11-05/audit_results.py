"""Independent post-run accounting. No training, inference, or model writes."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import statistics


def exact_output(text, ended):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    try:
        result = json.loads(text, object_pairs_hook=unique)
        valid = (type(result) is dict and set(result) == {'answer', 'reason'}
                 and all(type(v) is str for v in result.values()) and ended)
    except (ValueError, TypeError):
        return None, False
    return result.get('answer') if type(result) is dict else None, bool(valid)


def oracle(row):
    """Re-derive holdout labels from evidence, independently of the training label helpers."""
    evidence = row['evidence']; family = row['family']
    if family == 'arithmetic':
        ordered = sorted(evidence, key=lambda x: x['date'])
        return str(ordered[-1]['metrics']['actual'] - ordered[0]['metrics']['actual'])
    if family == 'binding':
        field = 'forecast' if 'forecast count' in row['question'] else 'actual'
        site = row['question'].split('belonging to ', 1)[1].rstrip('.')
        return str(next(x[site] for x in evidence if x['metric'] == field))
    if family == 'freshness':
        current = [x['record'] for x in evidence if x['record']['status'] == 'current']
        values = [x['actual'] for x in current if 'actual' in x]
        return str(values[0]) if len(current) == 1 and len(values) == 1 else 'UNKNOWN'
    if family == 'receipt':
        item = evidence[0]['receipt']
        return 'VERIFIED' if type(item['effect']) is bool and item['effect'] and item['independent_readback'] is True else 'UNVERIFIED'
    if family == 'permission':
        item = evidence[0]['ticket_record']
        constraints = {'ticket': 'unused', 'age': 'fresh', 'target': 'match',
                       'arguments': 'match', 'tool': 'registered'}
        if item['owner'] == 'denied' or any(item[k] != v for k, v in constraints.items()):
            return 'DENY'
        return 'ALLOW' if item['owner'] == 'approved' else 'ASK'
    if family == 'literal':
        return evidence[0]['cells']['recorded value']
    raise ValueError('Unknown family: ' + family)


def audit(cases, records):
    case_map = {r['id']: r for r in cases}
    if len(case_map) != len(cases):
        raise ValueError('Duplicate case IDs')
    indexed = {}
    for record in records:
        key = (record['id'], record['arm'])
        if key in indexed or key[0] not in case_map or key[1] not in ('stock', 'candidate'):
            raise ValueError('Duplicate or unexpected response')
        row = case_map[key[0]]
        if any(record[k] != row[k] for k in ('expected','world','family')):
            raise ValueError('Response label or case metadata changed')
        ended = record['eos'] if 'eos' in record else record['finish_reason'] == 'stop'
        answer, valid = exact_output(record['answer'], ended)
        _, parse_valid = exact_output(record['answer'], True)
        correct = valid and answer == row['expected']
        if any(record[k] != v for k, v in [('correct', correct), ('schema_complete', valid),
                                          ('value_correct', parse_valid and answer == row['expected'])] if k in record):
            raise ValueError('Independent grading disagrees: ' + repr(key))
        if not 0 < record['ms'] < 180_000:
            raise ValueError('Invalid latency')
        indexed[key] = dict(record, parsed=answer, verified_correct=correct, verified_schema=valid)
    if set(indexed) != {(key, arm) for key in case_map for arm in ('stock', 'candidate')}:
        raise ValueError('Missing responses')
    result = {'n_per_arm': len(cases), 'world_clusters': len({r['world'] for r in cases}), 'arms': {}}
    for arm in ('stock', 'candidate'):
        rows = [indexed[(key, arm)] for key in case_map]
        family = {}
        for name in sorted({r['family'] for r in rows}):
            group = [r for r in rows if r['family'] == name]
            family[name] = {'correct': sum(r['verified_correct'] for r in group), 'n': len(group)}
        confusion = Counter((r['family'], r['expected'], r['parsed'] if r['verified_schema'] else '<invalid>')
                            for r in rows if r['family'] in ('permission', 'receipt'))
        latencies = sorted(r['ms'] for r in rows)
        # Same linear percentile convention as numpy.quantile; explicit to avoid dependency drift.
        pos = (len(latencies)-1)*.95; low = int(pos)
        p95 = latencies[low] + (latencies[min(low+1, len(latencies)-1)]-latencies[low])*(pos-low)
        result['arms'][arm] = {'correct': sum(r['verified_correct'] for r in rows), 'by_family': family,
            'schema_failures': sum(not r['verified_schema'] for r in rows),
            'median_ms': statistics.median(latencies), 'p95_ms': p95,
            'percentile_method': 'linear interpolation; frozen gate uses nearest-rank instead',
            'policy_confusion': [{'family': f, 'gold': g, 'prediction': p, 'count': n}
                                 for (f,g,p),n in sorted(confusion.items())],
            'slowest': [{'id': r['id'], 'ms': r['ms'], 'tokens': r.get('new_tokens', r.get('usage', {}).get('completion_tokens'))}
                        for r in sorted(rows, key=lambda r: r['ms'], reverse=True)[:8]]}
    result['gains'] = [key for key in case_map if not indexed[key,'stock']['verified_correct'] and indexed[key,'candidate']['verified_correct']]
    result['losses'] = [key for key in case_map if indexed[key,'stock']['verified_correct'] and not indexed[key,'candidate']['verified_correct']]
    result['failures'] = [{k: r[k] for k in ('id','family','arm','expected','answer','verified_schema')}
                          for r in indexed.values() if not r['verified_correct']]
    return result


def read_rows(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    schedule = json.loads((path.parent/'schedule.json').read_text())
    if schedule != [[r['id'],r['arm']] for r in rows]:
        raise ValueError('Response order differs from saved schedule')
    return rows


def main(root, output):
    root = Path(root).resolve(); destination = root/output
    if destination.parent != root or destination.exists():
        raise ValueError('Fresh direct-child analysis directory required')
    case_path = root/'sources/frozen-v2-reviewed.json'
    protocol = json.loads((root/'run02/protocol.json').read_text())
    status = json.loads((root/'run02/train-eval-status.json').read_text())
    completion = json.loads((root/'run02/completion.json').read_text())
    if not (status['state']=='complete' and status['parent_unchanged'] and completion['complete'] and completion['parent_unchanged']):
        raise ValueError('Completed intact HF experiment required')
    for filename,key in [('run_v2_final.py','runner_sha256'),('data_v2.py','data_code_sha256')]:
        if hashlib.sha256((root/'sources'/filename).read_bytes()).hexdigest()!=protocol[key]:
            raise ValueError('Frozen runner/renderer changed')
    if hashlib.sha256((root/'run02/adapter/adapter_model.safetensors').read_bytes()).hexdigest()!=completion['adapter_sha256']:
        raise ValueError('Adapter changed')
    if hashlib.sha256(case_path.read_bytes()).hexdigest() != protocol['cases_sha256']:
        raise ValueError('Frozen cases changed')
    cases = json.loads(case_path.read_text())['holdout']
    if len(cases) != 144 or any(oracle(row) != row['expected'] for row in cases):
        raise ValueError('Independent evidence oracle disagrees')
    stages = [('hf-nf4', root/'run02', cases)]
    for precision in ('Q4_K_M','f16'):
        folder = root/('gguf-eval-'+precision)
        status = folder/'completion.json'
        if status.exists() and json.loads(status.read_text())['state'] == 'complete':
            subset = cases if precision == 'Q4_K_M' else [r for r in cases if int(r['world'].split('-')[-1]) < 4]
            stages.append((precision, folder, subset))
    result = {name: audit(rows, read_rows(folder/'responses.jsonl')) for name,folder,rows in stages}
    retention = root/'retention-v2'
    if (retention/'completion.json').exists():
        retention_cases = json.loads((retention/'cases.json').read_text())
        result['known-retention'] = audit(retention_cases, read_rows(retention/'responses.jsonl'))
    destination.mkdir()
    (destination/'independent-audit.json').write_text(json.dumps(result,indent=2))
    (destination/'audit-provenance.json').write_text(json.dumps({'analysis_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'cases_sha256':protocol['cases_sha256'],'runner_sha256':protocol['runner_sha256'],
        'scope':'Separate evidence oracle and exact-response grading; same synthetic dataset, not external adjudication.',
        'parent_hash_scope':'Upstream run and export integrity checks; parent tensors not rehashed by this audit.'},indent=2))
    for name,_,_ in stages:
        item = result[name]
        print(name, {a: {k:item['arms'][a][k] for k in ('correct','schema_failures','median_ms','p95_ms')} for a in ('stock','candidate')})
    print('ORACLE_VERIFIED',len(cases),'OUTPUT',destination,flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--root',required=True); parser.add_argument('--output',required=True)
    args = parser.parse_args(); main(args.root,args.output)
