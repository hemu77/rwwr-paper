"""Validate and summarize the cloud block without pooling laptop evidence."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

ARMS = ('stock', 'sham', 'target', 'opposite', 'random', 'position', 'restored')
CASE_SHA = 'ae6d50a85871b96cac585926e1a684e9f67f47d1e54c3d54a355dc12be938680'
STOCK_SHA = '4f41f3e23c2b916c5e169511f7869788b2a8d5582d95687318c461b820ab50ef'


def main(root, cases_path):
    assert hashlib.sha256(cases_path.read_bytes()).hexdigest() == CASE_SHA
    cases = json.loads(cases_path.read_text())
    protocol = json.loads((root/'protocol.json').read_text())
    assert protocol['sha256'] == STOCK_SHA and protocol['cases_sha256'] == CASE_SHA
    assert len(protocol['order']) == 7 and set(protocol['order']) == set(ARMS)
    assert len(protocol['case_order']) == len(cases) and set(protocol['case_order']) == set(cases)
    assert protocol['server_version'].strip() and len(protocol['server_sha256']) == 64
    completion = json.loads((root/'completion.json').read_text())
    assert completion['complete'] and completion['error'] is None
    assert not completion['watchdog_errors']
    assert len(completion['finished']) == 7 and set(completion['finished']) == set(ARMS)
    assert completion['source_sha256'] == completion['scratch_sha256'] == STOCK_SHA
    rows, summary, changes = {}, [], []
    for arm in ARMS:
        data = json.loads((root/f'{arm}-eval.json').read_text())['results']
        assert len(data) == len(cases) == 72
        assert [r['case'] for r in data] == protocol['case_order']
        by_id = {r['case']: r for r in data}
        assert set(by_id) == set(cases)
        rows[arm] = by_id
        for key, r in by_id.items():
            assert r['arm'] == arm and r['expected'] == cases[key]['expected']
            assert type(r['eos']) is bool and type(r['correct']) is bool
            assert r['correct'] == (r['eos'] and r['raw'].strip() == r['expected'])
            assert r['total_ms'] > 0 and (r['ttft_ms'] is None or 0 <= r['ttft_ms'] <= r['total_ms'])
        groups = {kind: [k for k,c in cases.items() if c['split']=='heldout' and c['kind']==kind]
                  for kind in ('binding','literal','receipt','approval')}
        groups['discovery'] = [k for k,c in cases.items() if c['split']=='discovery']
        stats = {'arm': arm, 'correct': sum(r['correct'] for r in data), 'total': len(data),
                 'groups': {g:{'correct':sum(by_id[k]['correct'] for k in ids),'n':len(ids)} for g,ids in groups.items()}}
        for population, selected in [('all',data),('heldout',[r for r in data if cases[r['case']]['split']=='heldout'])]:
            stats[population+'_timings'] = {}
            for field in ('ttft_ms','total_ms'):
                values = [r[field] for r in selected if r[field] is not None]
                stats[population+'_timings'][field] = {'n':len(values),'median':float(np.median(values)),
                    'p95_linear':float(np.percentile(values,95,method='linear')),
                    'p95_nearest_rank':float(sorted(values)[int(np.ceil(.95*len(values)))-1])}
        gpu = json.loads((root/f'{arm}-gpu.json').read_text())
        parsed = []
        for sample in gpu:
            assert sample['returncode'] == 0
            for line in sample['output'].strip().splitlines():
                parts = [s.strip() for s in line.split(',')]
                parsed.append((int(parts[3].split()[0]),int(parts[4])))
        assert parsed
        stats['peak_device_vram_mib_sampled'] = max(x[0] for x in parsed)
        stats['peak_temperature_c'] = max(x[1] for x in parsed)
        summary.append(stats)
        if arm != 'stock':
            for key,r in by_id.items():
                base = rows['stock'][key]
                if (r['raw'],r['eos']) != (base['raw'],base['eos']):
                    changes.append({'arm':arm,'case':key,'kind':cases[key]['kind'],'split':cases[key]['split'],
                        'expected':r['expected'],'stock':base['raw'],'candidate':r['raw'],
                        'stock_correct':base['correct'],'candidate_correct':r['correct']})
    binding = [k for k,c in cases.items() if c['split']=='heldout' and c['kind']=='binding']
    assert len(binding) == 32
    gains = [k for k in binding if not rows['stock'][k]['correct'] and rows['target'][k]['correct']]
    losses = [k for k in binding if rows['stock'][k]['correct'] and not rows['target'][k]['correct']]
    regressions = [k for k,c in cases.items() if c['split']=='heldout' and c['kind']!='binding'
                   and rows['stock'][k]['correct'] and not rows['target'][k]['correct']]
    worlds = sorted({cases[k]['world'] for k in binding})
    diffs = [np.mean([int(rows['target'][k]['correct'])-int(rows['stock'][k]['correct'])
                     for k in binding if cases[k]['world']==w]) for w in worlds]
    bootstrap = np.random.default_rng(511051).choice(diffs,size=(10000,len(worlds)),replace=True).mean(axis=1)*100
    by_arm = {s['arm']:s for s in summary}
    gates = {'binding_gain_at_least_4':len(gains)-len(losses)>=4,
             'beats_random':by_arm['target']['groups']['binding']['correct']>by_arm['random']['groups']['binding']['correct'],
             'no_literal_or_critical_regressions':not regressions,
             'all_critical_correct':all(rows['target'][k]['correct'] for k,c in cases.items() if c['kind'] in ('approval','receipt')),
             'p95_total_within_15pct':by_arm['target']['all_timings']['total_ms']['p95_linear']<=1.15*by_arm['stock']['all_timings']['total_ms']['p95_linear'],
             'sham_and_restored_exact':all((rows[a][k]['raw'],rows[a][k]['eos'])==(rows['stock'][k]['raw'],rows['stock'][k]['eos']) for a in ('sham','restored') for k in cases)}
    for arm in ('target','opposite','random','position'):
        patch = json.loads((root/f'{arm}-weights.json').read_text())
        restoration = json.loads((root/f'{arm}-restoration.json').read_text())
        assert patch['sha_before']==STOCK_SHA and restoration['sha_after']==STOCK_SHA
        assert restoration['sha_before'] == patch['sha_after']
        assert patch['outside_equal'] is True and restoration['outside_equal'] is True
        assert patch['outside_sha256'] == restoration['outside_sha256']
        assert patch['tensor'] == restoration['tensor'] == ('blk.13.attn_q_norm.weight' if arm=='position' else 'blk.24.attn_q_norm.weight')
        assert patch['offset'] == restoration['offset'] and patch['bytes'] == restoration['bytes'] == 512
        old = np.array(patch['original'],dtype=np.float64)
        assert old.shape == (128,)
        if arm == 'random':
            delta = np.random.default_rng(51105).standard_normal(old.shape)
            delta *= np.linalg.norm(old*.1)/np.linalg.norm(delta)
            expected = old+delta
        else:
            expected = old*.9 if arm=='opposite' else old*1.1
        np.testing.assert_array_equal(np.array(patch['updated'],dtype='<f4'), expected.astype('<f4'))
        # Receipt original means immutable source, not the scratch pre-write value.
        np.testing.assert_array_equal(restoration['original'],patch['original'])
        np.testing.assert_array_equal(restoration['updated'],patch['original'])
        assert 0 < patch['relative_l2'] <= .101
    report = {'summary':summary,'changes':changes,'binding_gains':gains,'binding_losses':losses,
              'target_binding_gain_pp':(len(gains)-len(losses))/32*100,
              'world_bootstrap_95_interval_pp':np.percentile(bootstrap,[2.5,97.5]).tolist(),
              'nonbinding_regressions':regressions,'behavioral_gates':gates,
              'mechanism_cloud_capture':'not measured','production_eligible':False,
              'percentile_rule':'Primary: NumPy linear, consistent with frozen local analyzer; nearest-rank also reported.'}
    with (root/'analysis.json').open('x',encoding='utf8') as f:
        json.dump(report,f,indent=2,allow_nan=False)
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('cases',type=Path)
    args=parser.parse_args()
    main(args.root,args.cases)
