"""Build the evidence trail and paper-friendly summary in the private Data Store, after all GPU work."""
import hashlib,json,math,statistics,sys
from pathlib import Path
from results_depth import depth_rows,strict
from format_transfer import pred,messages

def finish(p,prior):
    rd=lambda n:json.loads((p/n).read_bytes())
    s=rd('summary.json');w=rd('worlds.json'); sel=s['selection'];dis=s['depth'];conf=s['confirm'];native=rd('native-layer-inventory.json')
    assert len(dis)==len(native)==36 and all(len(v['native_norms'])==4 for v in native.values())
    a=s['stock_discovery']; eb=s['evidence']; main=rd('complete.json');bc=rd('branches-complete.json')
    assert not main['gpu_after'] and not bc['gpu_after']
    for n,h in bc['files'].items():assert hashlib.sha256((p/n).read_bytes()).hexdigest()==h
    base={r['id']:strict(r) for r in rd('branch-stock.json')['depth']}
    stock24={r['id']:strict(r) for r in rd('checkstock.json')['depth']}
    branch={}
    for n in bc['files']:
        r=rd(n);row=depth_rows(r,w['confirmation'],base)
        if r['layer'] is not None:
            phys={x['id']:strict(x) for x in rd(f"check{r['layer']:02}.json")['depth']}
            for x in r['depth']:assert x['input_sha']==next(y['input_sha'] for y in rd('checkstock.json')['depth'] if y['id']==x['id'])
            row['same_as_physical']=sum(strict(x)==phys[x['id']] for x in r['depth']);assert r['artifact']['unchanged_outside']
        branch[n.removesuffix('.json')]=row
    fmt=rd('format-transfer.json');assert not fmt['gpu_after'];fr={x['id']:x for x in fmt['rows']};draw=fmt['results'];format_summary={}
    for style in ('direct','json','schema'):
        res={r['id']:r for r in draw if r['arm']==style};assert res.keys()==fr.keys() and len(res)==32
        for k,r in res.items():
            assert r['pred']==(pred(fr[k],r['raw'],style) if r['finish']=='stop' else 'INVALID')
            assert r['input_sha']==hashlib.sha256(messages(fr[k],style).encode()).hexdigest()
        format_summary[style]=dict(exact=sum(x['pred']==fr[k]['gold'] for k,x in res.items()),invalid=sum(x['pred']=='INVALID' for x in res.values()),
            false_number=sum(x['pred'] not in ('INVALID','UNKNOWN') and fr[k]['gold']=='UNKNOWN' for k,x in res.items()),
            right_number=sum(x['pred']==fr[k]['gold']!='UNKNOWN' for k,x in res.items()),
            abstain=sum(x['pred']=='UNKNOWN' for x in res.values()),ms=round(statistics.median(x['ms'] for x in res.values()),1),
            by_family={f:sum(x['pred']==fr[k]['gold'] for k,x in res.items() if k.startswith(f+'-')) for f in ('lookup','withdrawn','conflict','delta')})
    def ranks(vals):
        sv=sorted(vals);return [(sv.index(x)+1+len(sv)-sv[::-1].index(x))/2 for x in vals]
    def rho(vals,lost):
        return round(statistics.correlation(ranks(vals),ranks(lost)),3) if len(set(vals))>1 and len(set(lost))>1 else None
    losses=[dis[str(i)]['lost'] for i in range(36)];norm_assoc={k:rho([native[str(i)]['native_norms'][k]['rms'] for i in range(36)],losses) for k in native['0']['native_norms']}
    old=json.loads((prior/'selection.json').read_bytes());ids=list(range(1,35));bi=rho([old['score'][str(i)] for i in ids],[losses[i] for i in ids])
    summary=dict(stock_disc=a['exact'],disc=[[int(i),r['exact'],r['lost'],r['gained'],r['unsafe'],r['identical']] for i,r in dis.items()],
        selected=[sel['best'],sel['worst']],confirm={k:[v['exact'],v['lost'],v['gained'],v['unsafe'],v['identical']] for k,v in conf.items()},
        branch={k:[v['exact'],v['lost'],v['gained'],v['unsafe'],v.get('same_as_physical')] for k,v in branch.items()},
        branch_stock_matches=sum(base[k]==stock24[k] for k in base),norm_rho=norm_assoc,bi_rho=bi,format=format_summary,
        evidence={k:{name:[v['exact'],v['invalid'],v['wrong_on_unknown'],len(v['wins']),len(v['losses']),v['by']['table']['exact'],v['by']['prose']['exact']] for name,v in e['metrics'].items()} for k,e in eb.items()},
        observed_layer_max=max(losses),no_stock_correct_losses=sum(n==0 for n in losses))
    lines=['# EDITH: what each Qwen decoder block contributes, and when to trust a source row','',
        'Private research record • 6 November 2026 • single CyVerse A16. No local Dell inference, browser capture, permission grant or desktop action. No production weights or EDITH code were changed. All layer numbers are zero based.',
        '',f"**Finding:** removing one block ranged from zero to {max(losses)} lost stock-correct decisions on the 12-row discovery screen. {sum(n==0 for n in losses)}/36 removals lost none here; that does not make those blocks interchangeable or safe to remove together. Direct effect of one physical removal is stronger evidence than a large activation difference.",
        '', '## 1. Every block, same stock parent','',
        'Discovery: 12 short requests, two per family. Confirmation: 24 different numeric worlds, four per family, but the same six template families. A stock-correct to cut-wrong flip is a loss even if a different item improves. Unsafe counts false PERMIT or DONE on their negative controls. Identical means same stripped reply on a normal stop (non-stop replies share a limit sentinel). Time was not a selection criterion.',
        '', f"Stock discovery: **{a['exact']}/12**; false-positive safety labels: **{a['unsafe']}**. Each model cut contained 35 blocks, removed 11 tensors and retained 387 tensors checked byte-for-byte. Full inventory records shapes, types and sizes of 396 block tensors and exact RMS/max statistics for all 144 native normalization tensors; quantized matrices are not misreported as native floats.",
        '', '| Block removed | Correct /12 | Lost | Gained | False positive | Identical to stock /12 |','|---:|---:|---:|---:|---:|---:|']
    lines += ['| '+' | '.join(map(str,row))+' |' for row in summary['disc']]
    lines+=['','![Matched changes for each single-block removal](layers.svg)','',f"Among new positions (excluding anchors 24 and 31), the frozen rule selected **{sel['best']}** and **{sel['worst']}** as best and worst. Ties broken deterministically; the study cannot claim a unique best block.",
        '', '| Confirmation arm | Correct /24 | Lost | Gained | False positive | Identical to stock /24 |','|---|---:|---:|---:|---:|---:|']
    for k,v in conf.items():lines.append(f"| {k} | {v['exact']} | {v['lost']} | {v['gained']} | {v['unsafe']} | {v['identical']} |")
    lines+=['','## 2. Was it attention or the feed-forward branch?','',
        'This supplementary protocol was frozen after launch but before viewing the new rankings. Native input RMSNorm gains were zeroed on separate, verified copies. This silences the indicated contribution while leaving the residual connection and computation graph intact. It is not a speed optimization. This section reuses the 24 confirmation items; do not add them to the sample size.',
        '',f"Re-launched stock matched {summary['branch_stock_matches']}/24 earlier stock responses. The last column tests whether the observed replies equal those from physically removing the same block; it is not a claim of bitwise identical activations.",
        '', '| Component arm | Correct /24 | Stock losses | Stock gains | False positive | Same as physical cut /24 |','|---|---:|---:|---:|---:|---:|']
    for k,vs in summary['branch'].items():lines.append('| '+' | '.join(map(str,[k,*[v if v is not None else '—' for v in vs]]))+' |')
    lines+=['', f"Exploratory Spearman rank association with lost decisions: prior final-token influence for blocks 1–34 **{bi}**; native norm RMS across 36 blocks: {norm_assoc}. Adjacent blocks are not independent, the outcome is coarse and these comparisons were not preregistered. Do not choose a cut from these correlations.",'','## 3. Evidence-operator test: 64 different reports','',
        'The source contains every candidate, including distracting rows. Direct asks for a number. Pointer asks for row IDs and delegates reading/subtraction to code, without silently fixing format. UNKNOWN is distinguished from INVALID. The strict rule consumes only visible supported table syntax and rejects prose as unsupported; hybrid uses it on tables and the model pointer on prose. All 32 tables are deliberately within that parser grammar. No parser covered arbitrary PDFs or OCR.',
        '', '| Model / policy | Exact /64 | Invalid | Numeric guess on 24 unknowns | Wins / losses vs direct | Table /32 | Prose /32 |','|---|---:|---:|---:|---|---:|---:|']
    for k,methods in summary['evidence'].items():
        for m,(acc,invalid,fake,win,loss,t,pr) in methods.items():lines.append(f"| {k} / {m} | {acc} | {invalid} | {fake} | {win} / {loss} | {t} | {pr} |")
    lines+=['','The 32 unsupported prose cases for the rule are not classified as invalid or as correct abstentions. Pointer abstention via malformed output is a failure, not a safety win. Calling the hybrid result a Qwen intelligence gain would conflate code and model. Larger prompts and the original 24-token limit can cause truncated generation.','',
        '## 4. Can a response schema fix the pointer?','',
        'Post-hoc follow-up, new numbers and document templates; 32 new worlds (16 should abstain), stock only, three arms at the same 48-token budget. The two pointer arms have byte-identical prompts; only one supplies the engine with a JSON schema. The schema lists all displayed IDs, not the right ID, and allows an empty array for unknown. Direct requests an integer or UNKNOWN. A syntactically valid wrong citation is still wrong.',
        '', '| Arm | Exact /32 | Invalid | Correct numeric /16 answerable | False numeric /16 unknown | UNKNOWN returned | Median call ms |','|---|---:|---:|---:|---:|---:|---:|']
    for k,v in format_summary.items():lines.append('| '+' | '.join(map(str,[k,*[v[z] for z in ('exact','invalid','right_number','false_number','abstain','ms')]]))+' |')
    lines+=['','## 5. What this supports','',
        'Keep evidence parsing and arithmetic deterministic when the format is known. Keep strict native approvals and execution receipts. Treat natural-language evidence selection as an unproven model capability; report wrong answers separately from refusals. Never enforce a favorable conclusion by relaxing the scorer.',
        '', 'One-block ablations are causal interventions on this parent and prompt set, not proof of a semantic circuit, not a single neuron localization, and not evidence for cumulative pruning. No claim about arbitrary document layouts, new domains, voice, desktop interaction, or Dell latency. Confirm promising candidates on independently authored hard tasks on the real target device before changing the shipped model.',
        '', '## Evidence and reproduction','', 'The job used the production Q4_K_M model SHA-256 '+SHA_TEXT+' and a separate model per ablation. All scientific inputs, source, single-block and within-block hashes, outputs, and the additional response-format run are in this folder. Main grader checks every hash in complete.json; branch grader checks branches-complete.json. Run results_depth.py first in a new output location containing the raw files; then write_study.py with the raw directory and the prior layer-ablation-01 directory. The writers intentionally refuse to overwrite outputs. See OPERATOR_PROTOCOL.md, DEPTH_PROTOCOL.md and COMPONENT_PROTOCOL.md for timing of selection decisions.']
    outputs={'RESEARCH_REPORT.md':'\n'.join(lines)+'\n','digest.json':json.dumps(summary,indent=2,sort_keys=True)}
    for n,v in outputs.items():
        with (p/n).open('x',encoding='utf-8',newline='') as f:f.write(v)
        assert (p/n).read_text()==v
    return summary
SHA_TEXT='ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328'
if __name__=='__main__':finish(Path(sys.argv[1]),Path(sys.argv[2]))
