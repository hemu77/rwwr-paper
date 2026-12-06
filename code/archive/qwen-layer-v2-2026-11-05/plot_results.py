"""Publication-style descriptive figures from audited evidence, not invented metrics."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

COLORS = {'stock':'#24557A', 'candidate':'#C16B23'}
LABELS = {'arithmetic':'Signed arithmetic','binding':'Field binding','freshness':'Freshness / conflict',
          'literal':'Exact literals','permission':'Approval advice','receipt':'Action receipt'}


def fraction(correct,n):
    if not (type(correct) is int and type(n) is int and 0 <= correct <= n and n > 0):
        raise ValueError('Invalid denominator/count')
    return correct/n


def main(root,analysis):
    root=Path(root).resolve(); analysis=root/analysis
    if analysis.parent!=root:raise ValueError('Analysis must be a direct child')
    data=json.loads((analysis/'independent-audit.json').read_text())
    out=analysis/'figures';out.mkdir(exist_ok=False)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
        'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#23313E',
        'text.color':'#23313E','axes.edgecolor':'#BAC2C9','grid.color':'#E6EAED',
        'svg.fonttype':'none','savefig.dpi':180})
    manifest=[]
    def save(fig,name,caption):
        fig.text(.02,.012,caption,fontsize=8,color='#536270',va='bottom')
        for suffix in ('png','svg','pdf'):fig.savefig(out/(name+'.'+suffix),bbox_inches='tight',facecolor='white')
        manifest.append({'figure':name,'caption':caption});plt.close(fig)
    stages=[s for s in ('hf-nf4','Q4_K_M') if s in data]
    fig,axes=plt.subplots(1,len(stages),figsize=(6.1*len(stages),4.4),squeeze=False)
    families=list(LABELS)
    for ax,stage in zip(axes[0],stages):
        scores=data[stage]['arms']
        for y,family in enumerate(families):
            points=[]
            for arm in ('stock','candidate'):
                values=scores[arm]['by_family'][family];point=100*fraction(values['correct'],values['n']);points.append(point)
                ax.scatter(point,y,s=60,marker='o' if arm=='stock' else 'D',color=COLORS[arm],zorder=3,
                           label=arm.capitalize() if y==0 else None)
                ax.annotate(f"{values['correct']}/{values['n']}",(point,y),xytext=(0,11 if arm=='candidate' else -16),
                            textcoords='offset points',ha='center',fontsize=9,color=COLORS[arm])
            ax.plot(points,[y,y],color='#BBC3CA',lw=2,zorder=1)
        ax.set(yticks=range(6),yticklabels=[LABELS[f] for f in families],xlim=(-6,106),ylim=(5.6,-.7),
               xticks=[0,25,50,75,100],xlabel='Exact answer + complete JSON (%)',title=stage+' | same frozen questions')
        ax.grid(axis='x');ax.legend(loc='lower right',frameon=False)
    fig.suptitle('Aggregate gains do not establish safe task execution',x=.02,ha='left',fontsize=15,weight='bold')
    fig.tight_layout(rect=[0,.07,1,.92])
    save(fig,'01-task-accuracy','24 questions per family; 24 shared synthetic world clusters. No desktop actions executed.')
    fig,axes=plt.subplots(1,len(stages),figsize=(5.8*len(stages),4.1),squeeze=False)
    for ax,stage in zip(axes[0],stages):
        folder=root/('run02' if stage=='hf-nf4' else 'gguf-eval-Q4_K_M')
        rows=[json.loads(line) for line in (folder/'responses.jsonl').read_text().splitlines()]
        for arm in ('stock','candidate'):
            x=np.sort([r['ms']/1000 for r in rows if r['arm']==arm]); assert len(x)==144 and np.isfinite(x).all()
            ax.step(x,np.arange(1,len(x)+1)/len(x),where='post',color=COLORS[arm],label=arm.capitalize(),
                    linestyle='-' if arm=='stock' else '--',lw=2)
            p95=data[stage]['arms'][arm]['p95_ms']/1000
            ax.scatter(p95,.95,color=COLORS[arm],marker='o' if arm=='stock' else 'D')
            ax.annotate(f'p95 {p95:.2f}s',(p95,.95),xytext=(0,-18 if arm=='stock' else 8),textcoords='offset points',ha='center',color=COLORS[arm])
        ax.set(xlabel='Full response latency (seconds)',ylabel='Cumulative share of responses',title=stage,ylim=(0,1.06));ax.grid();ax.legend(frameon=False)
    fig.suptitle('A faster median can coexist with a slower tail',x=.02,ha='left',fontsize=15,weight='bold')
    fig.tight_layout(rect=[0,.07,1,.92]);save(fig,'02-response-latency','Paired fixed-order schedule, greedy decoding, 160-token limit. Different backends are not a causal speed comparison.')
    fig,(top,bottom)=plt.subplots(2,1,figsize=(10.3,6.4),gridspec_kw={'height_ratios':[2,1]})
    for arm in ('stock','candidate'):
        rows=json.loads((root/f'run02/layer-probe-{arm}.json').read_text())['rows']
        values=np.array([[next(r['label_swap']['cosine_distance'] for r in rows if r['pair']==pair and r['block_zero_based']==block)
                          for block in range(35)] for pair in range(3)])
        assert values.shape==(3,35) and np.isfinite(values).all()
        top.plot(range(35),values.mean(0)*1e4,color=COLORS[arm],label=arm.capitalize(),lw=2,linestyle='-' if arm=='stock' else '--')
        top.fill_between(range(35),values.min(0)*1e4,values.max(0)*1e4,color=COLORS[arm],alpha=.12)
    top.set(xlabel='Transformer block (zero-based)',ylabel='Label-swap cosine distance × 10⁴',title='A | Representation response, not causal importance');top.grid();top.legend(frameon=False)
    rows=json.loads((root/'run02/layer-deltas.json').read_text())
    matrix=np.array([[next(r['relative_delta']*100 for r in rows if r['block_zero_based']==b and r['module'].endswith(proj))
                      for b in range(36)] for proj in ('q_proj','v_proj')])
    assert matrix.shape==(2,36) and np.isfinite(matrix).all()
    im=bottom.imshow(matrix,aspect='auto',cmap='cividis',vmin=0,vmax=max(.7,float(matrix.max())))
    bottom.set(yticks=[0,1],yticklabels=['Query projection','Value projection'],xticks=list(range(0,36,4)),
               xlabel='Transformer block (zero-based)',title='B | Effective LoRA change relative to parent matrix norm')
    fig.colorbar(im,ax=bottom,label='ΔW Frobenius / W Frobenius (%)',shrink=.9)
    fig.suptitle('Inspect the layers; do not mistake a probe peak for a control switch',x=.02,ha='left',fontsize=14,weight='bold')
    fig.tight_layout(rect=[0,.08,1,.94])
    save(fig,'03-layer-inspection','Top: mean and range of 3 synthetic pairs, not confidence intervals. Block 35 excluded there: final RMS normalization confounds comparison.')
    qpath=root/'exports-aligned/quantization-delta-analysis.json'
    if qpath.exists():
        rows=json.loads(qpath.read_text())['layers'];assert len(rows)==72
        fig,(a,b)=plt.subplots(1,2,figsize=(11,4.2))
        for projection,color,marker in [('q','#24557A','o'),('v','#C16B23','D')]:
            selected=[r for r in rows if f'attn_{projection}.' in r['tensor']]
            a.scatter([r['block_zero_based'] for r in selected],[r['cosine_alignment'] for r in selected],color=color,marker=marker,label=projection.upper())
            b.scatter([r['block_zero_based'] for r in selected],[r['relative_error'] for r in selected],color=color,marker=marker,label=projection.upper())
        a.set(xlabel='Transformer block',ylabel='Cosine alignment',ylim=(-1.05,1.05),title='A | Direction of the learned change')
        b.set(xlabel='Transformer block',ylabel='||ΔQ4 − ΔF16|| / ||ΔF16||',title='B | Quantization distortion of that change')
        for ax in (a,b):ax.grid();ax.legend(frameon=False)
        fig.suptitle('Does the small update survive deployment quantization?',x=.02,ha='left',fontsize=15,weight='bold')
        fig.tight_layout(rect=[0,.08,1,.92]);save(fig,'04-quantization-delta','Matched F16 and Q4 stock/candidate tensors. These norms are not accuracy percentages or percent knowledge retained.')
    (out/'figure-manifest.json').write_text(json.dumps(manifest,indent=2))
    print('FIGURES',len(manifest),'PNG/SVG/PDF each; validated counts and finite values',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--analysis',required=True)
    a=p.parse_args();main(a.root,a.analysis)
