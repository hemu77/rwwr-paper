"""Build a private, reproducible report. Missing secondary arms or missing prose judgments are explicit."""
import collections,hashlib,json,re,statistics,sys
from pathlib import Path
from research_record import put

def write(d,optional,additional):
    rd=lambda n:json.loads((d/n).read_bytes());s=rd('regraded.json');sel=s['selection'];H=s['heads'];G=s['groups'];C=s['confirmation'];fx=rd('fixtures.json');g={r['id']:r for r in fx['long']}
    docs=s['long_docs'];BF=s['discovery_alloff'];BS=s['discovery_stock'];a,b=sel['a'],sel['b']
    def panel(v):return [v[k] for k in ('pair_exact','pair_n','loss','joined','gain','control_exact','control_n')]
    def tab(header,rows):
        return ['| '+' | '.join(header)+' |','|'+'|'.join(['---']*len(header))+'|',*['| '+' | '.join(str(x) for x in r)+' |' for r in rows]]
    q=fx['val'];key=rd('key-primary.json');codes=rd('judgments-primary.json');bl=rd('blind-primary.json');assert key.keys()==bl.keys()==codes.keys()
    single={k:panel(v) for k,v in H.items()};group={k:panel(v) for k,v in G.items()}
    longraw={k:[r for n in names for r in rd(n+'.json')['long']] for k,names in [('stock',['longstocka','longstockb']),('cut',['longcut31'])]}
    sem={}
    for k,rows in longraw.items():
        pairs=[r for r in rows if g[r['id']]['typ']=='pair'];sem[k]=sum(r['finish']=='stop' and re.findall(r'UNKNOWN|[0-9]+',r['text'].upper())==g[r['id']]['gold'][:2] for r in pairs)
        assert all(0<r['pn']<16384-g[r['id']]['cap'] for r in rows), 'server token counts exceed available context'
    matched_tokens={k:{v['id']:v['pn'] for v in rows} for k,rows in longraw.items()}
    assert matched_tokens['stock']==matched_tokens['cut']
    deltas={v['id']:v['pn']-v['independent_tokens'] for v in longraw['stock'] if v['pn']!=v['independent_tokens']}
    stats=dict(positive_control=panel(BF),stock_discovery=panel(BS),singles=single,groups=group,selected=[a,b,sel['group']],
               conf={k:panel(v)+[v.get('rescued_vs_alloff')] for k,v in C.items()},docs=docs,semantic_pairs=sem,
               length=s['input_minmax'],slot_gains=s['win_slots'],slot_losses=s['lost_slots'],optional=optional,additional=additional)
    lines=['# EDITH: where paired values separate, and what happens on long documents','',
           '6 November 2026 • isolated CyVerse A16 • no Dell inference or production deployment. This report separates the physical intervention, the behavior it caused, and the claim it supports. A query head’s output contribution can matter without uniquely owning the behavior.',
           '', '## 1. Intervention and controls','',
           'In the exact stock Qwen3-4B Q4_K_M artifact, the block-24 output projection is a [4096,2560] Q4_K tensor. We zero only the packed scale/minimum coefficients for the 128 input columns of each target query head. On every mask, the independent pinned upstream GGUF dequantizer checks all **10,485,760** decoded coefficients: selected columns must be exactly zero, unselected ones identical to stock. Non-target bytes come unchanged from the hashed source; every candidate readback is hashed. This blocks that head’s residual contribution through the output projection, rather than suppressing its K/V group. No training or re-quantization.',
           '', 'Sham output matched stock. All-off reproduced the historical joined-number symptom. Restored stock reproduced the fresh confirmation responses. These are behavioral controls, not proof of general semantic specialization.',
           '', f"Discovery: stock produced {BS['pair_exact']}/{BS['pair_n']} exact pairs. Muting every head produced {BF['pair_exact']}/{BF['pair_n']} and {BF['joined']} new same-value joins. On **single-head** removals, {sum(v['joined']>0 for v in H.values())}/32 induced at least one such join. Selection used only discovery; ties were retained as ties and broken by the frozen rule. See heads.csv and the case-level raw texts for other errors.",
           '', '![Matched single-head knockout losses](heads.svg)','']
    lines+=tab(['Removed head','Exact pairs','Stock-correct newly joined','Other exact losses','Controls lost'],[[i,v['pair_exact'],v['joined'],v['loss']-v['joined'],v['control_loss']] for i,v in sorted(((int(i),v) for i,v in H.items()))])
    lines+=['','Four-head group removals (heads 4g through 4g+3):']+tab(['Group','Exact /8','New joins','Other losses'],[[i,v['pair_exact'],v['joined'],v['loss']-v['joined']] for i,v in G.items()])
    lines+=['','## 2. Necessity versus restoration on fresh questions','',
            f"Head A={a}, B={b}; chosen four-head group={sel['group']}. 16 fresh pairs, four separators; four negative controls. ‘Restored’ below refers to full stock. ‘Only’ means all the other block-24 heads are muted. A newly joined pair has the *expected numbers in the expected order* with only the boundary missing. Other wrong outputs stay separate.",'']
    lines+=tab(['Arm','Exact pairs /16','New joins vs stock','Total losses','Gains','Controls /4','Recovered wrong full-off pairs'],[[k,v['pair_exact'],v['joined'],v['loss'],v['gain'],v['control_exact'],v.get('rescued_vs_alloff','—')] for k,v in C.items()])
    lines+=['', 'A knockout that changes output isolates a contribution on these cases. A head-only test that rescues cases supports partial sufficiency *in that altered background*. Neither proves exclusivity, full-sentence reasoning, or absence of interactions. Do not prune or steer these heads in EDITH based on this screen.','',
            'Conditional complement study: '+additional+'.']
    if (d/'rescuevalidated.json').is_file():
        rows=[]
        for n in [*[f'rescueg{i}' for i in range(8)],'rescuevalidated',*[p.stem for p in sorted(d.glob('rescueone*.json'))]]:
            v=rd(n+'.json');rows.append([n,','.join(map(str,v['kept'])),v['pair_exact'],v['rescue'],v['control_loss']])
        lines+=['']+tab(['Arm','Heads retained','Exact pairs','Recovered vs all off','Control losses'],rows)
        stats['extra_rescues']=rows
    lines+=['','## 3. Long-document comparison: complete inputs on both models','',
            f"Ten sources, 20 requests per model. Independent prompt lengths {s['input_minmax'][0]:,}–{s['input_minmax'][1]:,} tokens in a 16,384-token context. Prompt hashes checked against full source text for both models; no input truncation warning, and server token counts were compared with independent tokenization. Eight synthetic ledgers contain revised, missing and conflicting facts. Two full public standards, RFC 8259 and RFC 9309, also received short QA and open-prose summaries. Real standards can be in pretraining. These are model tests, not the Windows HUD, PDF extraction or EDITH’s production chunker.",'']
    lines+=tab(['Model','Exact pair /8','Both values correct ignoring formatting /8*','Digest fields /32','All four fields /8','RFC QA /2','Normal stop /20'],[[k,v['grades']['pair'][0],sem[k],v['grades']['digest'][0],v['grades']['digest_all'][0],v['grades']['qa'][0],v['terminal']] for k,v in docs.items()])
    lines+=['','Independent vs server tokenization: both arms reported identical server prompt counts on each input. Differences (server minus independent) were '+str(deltas)+'. Both counts were comfortably below the configured window and all output reserves. This is not an assertion that both tokenizers give identical IDs.',
            '', '*Secondary diagnostic after inspecting format failures: collect exactly two numeric/UNKNOWN values in order; no credit for a numerically wrong or stale value. Not a replacement scorer. Digest field gains stock→cut: '+str(s['win_slots'])+'; losses: '+str(s['lost_slots'])+'. Field index order: Cedar, Willow, cause, next action.',
            '', 'Median wall time per type (seconds); same inputs within type, sometimes different response lengths and cache reuse. Single hardware job; not a deployment latency guarantee.']+tab(['Model','Pair','Digest','RFC lookup','Prose memo'],[[k,*[v['median_seconds'][t] for t in ('pair','digest','qa','prose')]] for k,v in docs.items()])
    rubric={'rfc8259':'UTF-8 and its scope; writer BOM; reader BOM; unique member recommendation; legal top-level scalar',
            'rfc9309':'4xx behavior; 5xx behavior; normal cache duration; unreachable-cache exception; minimum parsing limit',
            'rfc6455':'101 handshake; client masking; server masking; 125-byte control limit; control frames unfragmented; conditional close reply'}
    lines+=['','## 4. Source-grounded prose audit','',
            'The same internal reviewer scored anonymized outputs before opening their model keys. Correct, partial, wrong and incomplete are distinct. This is not independent peer review. Rubrics: '+ '; '.join(rubric[t] for t in ('rfc8259','rfc9309'))+'.','']
    def prose(k,c,shown):return [[shown[i]['doc'],k[i],','.join(v['labels']),shown[i]['finish'],v['note']] for i,v in sorted(c.items())]
    lines+=tab(['Source','Model','Claim labels in rubric order','Finish','Review note'],prose(key,codes,bl))
    lines+=['','## 5. Beyond one context window','',optional+'.']
    if (d/'beyond-context.json').exists():
        z=rd('beyond-context.json');assert not z['gpu_after']
        lines+=[f"Full RFC 6455: {z['bytes']:,} source bytes; {z['text_tokens']:,} tokens; {len(z['chunks'])} contiguous chunks. Joining chunks reproduced the complete decoded source. Both arms mapped identical chunks, then reduced their own notes under 8,192-token call limits. Reading every character is **not** proof that every fact survived the summary.",'']
        metrics={k:[len(v['notes']),sum(x['finish']=='length' for x in v['notes']),round((sum(x['ms'] for x in v['notes'])+v['final']['ms'])/1000,2),v['final']['finish']] for k,v in z['arms'].items()}
        lines+=tab(['Model','Chunks','Capped map notes','Map + reduce seconds','Final finish'],[[k,*v] for k,v in metrics.items()])
        stats['beyond']=dict(tokens=z['text_tokens'],chunks=len(z['chunks']),bytes=z['bytes'],metrics=metrics)
        if (d/'judgments-extended.json').is_file():
            ex=rd('judgments-extended.json');ek=rd('key-extended.json');eb=rd('blind-extended.json');lines+=['','Blinded rubric: '+rubric['rfc6455']+'.']+tab(['Source','Model','Claim labels','Finish','Review note'],prose(ek,ex,eb))
        else:lines+=['Prose judgments unavailable; do not infer factual accuracy from completion.']
    lines+=['','## Evidence and operating boundaries','',
            'Research copies only; no model installed or published. The first guard/source-validation attempts are disclosed in the run notes; no scored calls were made before the canonical RFC header check was fixed. No change to test cases, selection or scoring to repair a negative result.',
            '', 'Files: HEAD_LONG_PROTOCOL.md, HEAD_RESCUE_ADDENDUM.md, fixtures.json, upstream decoder revision and asset digests in STAGING.json, 32 single-head records, eight group records, restoration and long-document outputs, COMPLETE.json, regraded.json, blind judgments, signed-off human-readable interpretation and preservation receipt (SHA-256 digests, not digital signatures).',
            '', 'Sources: [llama.cpp Q4_K dequantization](https://github.com/ggml-org/llama.cpp/blob/3653e6d6d547ec763317d9ecd0ace334a7e21359/ggml/src/ggml-quants.c), [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259), [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309), [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455).']
    put(d/'RESEARCH_REPORT.md','\n'.join(lines)+'\n');put(d/'short-results.json',json.dumps(stats,indent=2))
if __name__=='__main__':write(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
