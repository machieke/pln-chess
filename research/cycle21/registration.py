"""Structural manifests only. These routines do not call a reasoner or a measurement."""
from collections import Counter
from copy import deepcopy
from pln_chess.common import ROOT,read_json,digest
from research.cycle20.observations import eligible,fixture,models
from research.cycle20.panel import workloads
from research.cycle19.records import record

ARMS=('F','D-AB','S-AA')
POLICIES=('L1','P2','G')
def groups(rays,policy):
    rays=sorted(set(map(tuple,rays)))
    if not 1<=len(rays)<=8:raise ValueError('Admit one through eight distinct rays')
    width={'L1':1,'P2':2,'G':len(rays)}[policy]
    return [rays[i:i+width] for i in range(0,len(rays),width)]

def manifests():
    dev=workloads()
    roots=read_json(ROOT/'artifacts/cycle19/corpus-registration.json')['roots']
    excluded={c['state']['id'] for c in dev}
    held=[]
    for r in sorted(roots,key=lambda r:digest(['cycle21',r['id']])):
        s=r['state'];rays=eligible(s)
        if r['split']=='test' and s['id'] not in excluded and len(rays)>=2:
            held.append(dict(state=s,rays=rays[:8],root=r['id'],population='test',available=len(rays)))
        if len(held)==12:break
    for dense in (False,True):
        s,rays=fixture(dense);s=deepcopy(s)
        s['id']+='21';s['root']+='21';s['history']+='21'
        if dense:
            s['unknown']=[[1,2],[4,2]]
        else:
            s['pieces']=[p for p in s['pieces'] if p['id']!='blocker']
            s['pieces'].append(dict(id='stressblock',kind='knight',owner='white',cell=[3,3]))
        held.append(dict(state=s,rays=rays,population='constructed-test',available=len(rays)))
    def first(pred):return next(i for i,c in enumerate(dev) if pred(c,len(c['rays'])))
    diagnostic=[0, first(lambda c,n:c['population']=='constructed-crossing' and n==2),
                first(lambda c,n:c['population']=='development' and n in (3,4)),
                first(lambda c,n:c['population']=='development' and n>4),
                first(lambda c,n:n==8)]
    benchmark=[[0,'F'],[diagnostic[1],'D-AB'],[diagnostic[2],'S-AA'],[diagnostic[3],'D-AB'],
               [diagnostic[4],'S-AA'],[first(lambda c,n:c['population']=='development' and n==2),'F']]
    return dict(development=dev,held=held,diagnostic=diagnostic,benchmark=benchmark)

def registration():
    m=manifests()
    jobs={}
    def add(phase,job,starts,calls,frames,steps,reads,cpu):
        jobs.setdefault(phase,[]).append([job,starts,calls,frames,steps,reads,cpu])
    a=read_json(ROOT/'artifacts/cycle20/comparison-A-index.json')
    for row in a:
        add('A',row['key'],1,1,1,64,3,2)
        if row['fresh_legacy_differences'] is not None:add('legacy',row['key'],2,2,2,128,3,4)
    for phase,cases in [('development',m['development']),('holdout',m['held'])]:
        seen=set()
        for c in cases:
            for arm in ARMS:
                for p in POLICIES:
                    for g in groups(c['rays'],p):
                        k=digest([c['state']['id'],arm,g])
                        if k in seen:continue
                        seen.add(k);n=len(g)
                        add(phase,k,1,n,n+1,n*64,3*n*n,2+1.6*n)
    for i,arm in m['benchmark']:
        n=len(m['development'][i]['rays'])
        for rep in range(14):add('timing',f'{i}/{arm}/{rep}',n,n,2*n,64*n,3*n*n,3*n)
        for p in POLICIES:add('development-timing',f'{i}/{arm}/{p}',n,n,2*n,64*n,3*n*n,3*n)
    for case in m['diagnostic']:
        for arm in (ARMS if case==m['diagnostic'][1] else ('D-AB',)):
            n=len(m['development'][case]['rays'])
            add('diagnosis',f'{case}/{arm}',1,8,9,512,24*n,45)
    for k in range(2):
        add('capacity',str(k),1,8,9,512,192,50);add('fine',str(k),1,32,33,32,768,80)
    for name,b in [('anchors and smoke',24),('integrity and races',110),('tests',60),('publication',45)]:
        add('controls',name,b,b,2*b,64*b,12*b,4*b)
    return m,dict(columns=['job','starts','derivations','frames','selected_allowance','selectors','estimated_cpu_seconds'],
        jobs=jobs,totals={p:[round(sum(r[i] for r in rows),2) for i in range(1,7)] for p,rows in jobs.items()})

if __name__=='__main__':
    dest=ROOT/'artifacts/cycle21/registration'
    m,plan=registration();record(dest/'workloads.json',m);record(dest/'admission.json',plan)
    cases={(c['state']['id'],len(c['rays'])):c for c in m['development']}
    table={};losses=[]
    for r in read_json(ROOT/'artifacts/cycle20/combined-workloads.json'):
        n=r['size'];c=cases[r['state'],n];t=table.setdefault(n,Counter());t['workspaces']+=1
        for i,p in enumerate(r['c']):
            t['targets']+=1;t['local']+=p['local'].startswith('supported');t['combined']+=p['combined'].startswith('supported')
            if p['local']!=p['combined']:
                j=i//2;ray=sorted(c['rays'])[j]
                losses.append(dict(state=r['state'],size=n,arm=r['arm'],ray=ray,target=('Clear','Attack')[i%2],local=p['local'],
                    combined=p['combined'],combined_receipt=r['receipt'],legacy_receipt=r['fresh_separate_receipts'][4*j+2+i%2]))
    assert len(losses)==302 and len(m['development'])*3==105
    record(dest/'scope-baseline.json',dict(table=table,losses=losses));print(plan['totals'],m['diagnostic'],m['benchmark'])
