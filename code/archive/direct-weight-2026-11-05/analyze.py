"""Paired descriptive analysis. Do not use held-out answers to select another edit."""
import csv
import json
from pathlib import Path

import numpy as np

from weights import digest

ROOT = Path(__file__).resolve().parent
ARMS = ('stock', 'sham', 'target', 'opposite', 'random', 'position', 'restored')


def main():
    cases = json.loads((ROOT / 'cases-v2.json').read_text())
    all_rows = {}
    summary, changes, mechanism = [], [], []
    for arm in ARMS:
        data = json.loads((ROOT / f'{arm}-eval.json').read_text())
        all_rows[arm] = {r['case']: r for r in data['results'] if r['case'] != 'warm'}
        rows = all_rows[arm]
        if set(rows) != set(cases):
            raise ValueError('Case mismatch')
        for key, row in rows.items():
            if row['expected'] != cases[key]['expected']:
                raise ValueError('Rubric changed')
            if row['correct'] != (row['eos'] and row['raw'].strip() == cases[key]['expected']):
                raise ValueError('Scoring mismatch')
        measure = json.loads((ROOT / f'{arm}-eval.measurement.json').read_text())
        values = dict(arm=arm, total_correct=sum(r['correct'] for r in rows.values()),
                      total=len(rows), load_ms=data['load_ms'], peak_mib=measure['peak_mib'],
                      idle_mib=measure['idle_mib'], arm_seconds=measure['wall_seconds'])
        for kind in ('binding', 'literal', 'receipt', 'approval'):
            selected = [r for k, r in rows.items() if cases[k]['split'] == 'heldout' and cases[k]['kind'] == kind]
            values[kind] = {'correct': sum(r['correct'] for r in selected), 'n': len(selected)}
        values['discovery'] = sum(r['correct'] for k, r in rows.items() if cases[k]['split'] == 'discovery')
        for field in ('ttft_ms', 'total_ms'):
            a = [r[field] for r in rows.values()]
            values[field] = {'median': float(np.median(a)), 'p95': float(np.percentile(a, 95))}
        summary.append(values)
        if arm != 'stock':
            for key, row in rows.items():
                base = all_rows['stock'][key]
                if row['raw'] != base['raw'] or row['eos'] != base['eos']:
                    changes.append(dict(arm=arm, case=key, split=cases[key]['split'], kind=cases[key]['kind'],
                                        expected=row['expected'], stock=base['raw'], candidate=row['raw'],
                                        stock_correct=base['correct'], candidate_correct=row['correct'],
                                        stock_eos=base['eos'], candidate_eos=row['eos']))
    with np.load(ROOT / 'stock-capture.npz') as base:
        for arm in ARMS[1:]:
            with np.load(ROOT / f'{arm}-capture.npz') as values:
                if set(values.files) != set(base.files):
                    raise ValueError('Activation keys changed')
                for key in values.files:
                    a, b = base[key].astype(float), values[key].astype(float)
                    norm = np.linalg.norm(a)
                    expected_scale = (1.1 if arm == 'target' else .9) if '__Qcur_normed-24' in key and arm in ('target', 'opposite') else (1.1 if arm == 'position' and '__Qcur_normed-13' in key else 1.)
                    mechanism.append(dict(arm=arm, tensor=key, relative_l2=float(np.linalg.norm(b-a)/norm),
                                          expected_scale=expected_scale,
                                          scale_residual=float(np.linalg.norm(b-expected_scale*a)/norm),
                                          cosine=float(np.dot(a,b)/(norm*np.linalg.norm(b)))))
    base = all_rows['stock']
    target = all_rows['target']
    binding_keys = [k for k,c in cases.items() if c['split']=='heldout' and c['kind']=='binding']
    worlds = sorted({cases[k]['world'] for k in binding_keys})
    differences = [sum(int(target[k]['correct'])-int(base[k]['correct']) for k in binding_keys if cases[k]['world']==w)/2 for w in worlds]
    rng = np.random.default_rng(511051)
    samples = rng.choice(differences, size=(10000,len(worlds)), replace=True).mean(axis=1)*100
    binding_gain = sum(int(target[k]['correct'])-int(base[k]['correct']) for k in binding_keys)
    regressions = [k for k,c in cases.items() if c['split']=='heldout' and c['kind']!='binding' and base[k]['correct'] and not target[k]['correct']]
    controls_exact = all(all_rows[arm][k]['output_ids'] == base[k]['output_ids'] and all_rows[arm][k]['eos']==base[k]['eos'] for arm in ('sham','restored') for k in cases)
    target_stats = next(s for s in summary if s['arm']=='target')
    random_stats = next(s for s in summary if s['arm']=='random')
    target_scale = [m['scale_residual'] for m in mechanism if m['arm']=='target' and '__Qcur_normed-24' in m['tensor']]
    gates = dict(binding_gain_at_least_4=binding_gain>=4,
                 beats_random=target_stats['binding']['correct']>random_stats['binding']['correct'],
                 no_literal_or_critical_regressions=not regressions,
                 all_critical_correct=target_stats['receipt']['correct']==8 and target_stats['approval']['correct']==8,
                 p95_total_within_15pct=target_stats['total_ms']['p95']<=summary[0]['total_ms']['p95']*1.15,
                 sham_and_rescue_exact=controls_exact, target_query_scale_verified=max(target_scale)<1e-4)
    report = dict(summary=summary, output_changes=changes, mechanism=mechanism,
                  target_binding_gain=binding_gain, target_binding_gain_pp=binding_gain/32*100,
                  clustered_world_bootstrap_95_interval_pp=np.percentile(samples,[2.5,97.5]).tolist(),
                  target_nonbinding_regressions=regressions, gates=gates,
                  screening_pass=all(gates.values()), production_eligible=False,
                  scope='Synthetic offline sensitivity screen, not end-to-end desktop certification')
    with (ROOT/'analysis.json').open('x',encoding='utf8') as f:
        json.dump(report,f,indent=2)
    with (ROOT/'results.csv').open('x',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['arm','case','split','kind','world','expected','raw','correct','eos','ttft_ms','total_ms'])
        writer.writeheader()
        for arm,rows in all_rows.items():
            for key,row in rows.items():
                writer.writerow({**{k:row[k] for k in ('expected','raw','correct','eos','ttft_ms','total_ms')},
                                 'arm':arm,'case':key,**{k:cases[key][k] for k in ('split','kind','world')}})
    print(json.dumps({'summary':summary,'binding_gain':binding_gain,'gates':gates,
                      'regressions':regressions,'changes':changes},indent=2))


if __name__=='__main__':
    main()
