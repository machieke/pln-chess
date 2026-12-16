"""Outcome-blind choice of raw states, relative rays, displacements and splits."""
from copy import deepcopy
from collections import Counter
import chess
import chess.pgn
from pln_chess.common import ROOT, digest, read_json
from research.cycle15.observations import ray, successor, validate_state
from research.cycle19.corpus import SOURCE, root_record
from research.cycle19.records import record, sha
from research.cycle20.observations import eligible
from research.cycle21.registration import groups, ARMS
from .baseline import ART, OUT, LIMITS, FIELDS


def displaced(state, move):
    validate_state(state)
    piece=next(p for p in state['pieces'] if p['id']==move['piece'])
    occupied={tuple(p['cell']) for p in state['pieces']} | set(map(tuple,state['unknown']))
    if piece['kind']=='king' or tuple(move['destination']) in occupied:
        raise ValueError('Primary displacement requires an observed non-king and a known-empty destination')
    return successor(state,move)


def transition(state,primary,preference):
    pieces={p['id']:p for p in state['pieces']}
    path=set(ray(pieces[primary[0]]['cell'],pieces[primary[1]]['cell'])[1])
    empty=sorted({(x,y) for x in range(8) for y in range(8)}-
                 {tuple(p['cell']) for p in pieces.values()}-set(map(tuple,state['unknown'])))
    for kind in dict.fromkeys([preference,'remove-blocker','insert-blocker','irrelevant']):
        for name,p in sorted(pieces.items()):
            if name in primary or p['kind']=='king':continue
            inside=tuple(p['cell']) in path
            if inside!=(kind=='remove-blocker'):continue
            dest=next((c for c in empty if (c in path)==(kind=='insert-blocker')),None)
            if dest is not None:
                move=dict(id='move_'+digest([state['id'],kind,name,dest])[:24],piece=name,destination=list(dest))
                return displaced(state,move),dict(kind=kind,requested_kind=preference,move=move,origin=p['cell'],
                    hypothetical=True,known_empty=True,legality='unassessed',queried_actor=state['actor'],
                    archived_turn=state['actor'],successor_game_turn=None)
    raise ValueError('No admitted structural displacement')


def request_pair(state,main,preference,limit):
    after,change=transition(state,main,preference)
    common=set(eligible(state)) & set(eligible(after))
    pieces={p['id']:p for p in state['pieces']}
    def order(r):
        a,t=map(pieces.get,r)
        return (r!=tuple(main), t['id']!=main[1],t['kind']!='king',a['owner']==t['owner'],r)
    rays=sorted(common,key=order)[:limit]
    assert tuple(main) in rays
    return dict(before=state,after=after,transition=change,rays=rays,primary=main)


def fixture(name,split,variant):
    def p(i,k,s,x,y):return dict(id=i,kind=k,owner=s,cell=[x,y])
    state=dict(id='state_'+name,root='root_'+name,history='hist_'+name,actor='white',unknown=[],
        pieces=[p('a','rook','black',1,4),p('b','rook','black',4,1),p('k','king','white',4,4),
                p('n','knight','white',2,4),p('x','bishop','white',1,1)])
    if variant in ('open','partial'):
        state['pieces'][-2]['cell']=[0,0]
    if variant=='partial':state['unknown']=[[3,4],[7,7]]
    if split=='held':
        for piece in state['pieces']:
            piece['cell']=[7-c for c in piece['cell']]
            piece['owner']='black' if piece['owner']=='white' else 'white'
        state['unknown']=[[7-c for c in cell] for cell in state['unknown']]
        state['actor']='black'
    data=request_pair(state,('a','k'),'remove-blocker' if variant=='mixed' else 'insert-blocker',4)
    return dict(**data,id=state['root'],population='constructed',split=split,variant=variant)


def census():
    older=read_json(ROOT/'artifacts/cycle19/corpus-registration.json')['roots']
    c19={v['game_identity']:v for v in older}
    c21=read_json(ROOT/'artifacts/cycle21/registration/workloads.json')
    c21roots={s:{r['state']['root'] for r in c21[s]} for s in ('development','held')}
    legal=read_json(ROOT/'artifacts/cycle10/datasets/dataset.json')['games']
    past16={r['game_identity'] for c in (16,17) for r in read_json(ROOT/f'artifacts/cycle{c}/corpus-registration.json')['roots']}
    source_receipt=read_json(SOURCE.parent/'receipt.json')
    assert sha(SOURCE)==source_receipt['downloads']['data']['sha256']
    roots=[]; log=[]; used=set(); counts=Counter()
    with SOURCE.open() as stream:
        for index in range(1,129):
            game=chess.pgn.read_game(stream)
            if game is None:break
            if game.errors:raise ValueError('Invalid archive')
            moves=list(game.mainline_moves())
            gid=digest([game.headers.get('Event'),game.headers.get('Round'),[m.uci() for m in moves]])
            old=c19.get(gid,{})
            train=old.get('split') in ('A','B')
            split='development' if counts['development']<12 else 'held'
            scan=dict(index=index,game=gid,split_candidate=split,examined=0)
            log.append(scan)
            if gid in used or (split=='held' and train):
                scan['status']='duplicate' if gid in used else 'training-ancestry';continue
            used.add(gid);board=game.board()
            for ply,move in enumerate(moves[:200],1):
                board.push(move);scan['examined']=ply
                k=board.king(board.turn)
                if k is None:continue
                attackers=sorted(a for a in board.pieces(chess.ROOK,not board.turn)
                    if sorted((abs(chess.square_file(a)-chess.square_file(k)),abs(chess.square_rank(a)-chess.square_rank(k))))==[0,3])
                if not attackers:continue
                a=attackers[0]
                r=root_record(game,moves,board,gid,index,ply,a,k,'orthogonal')
                requested=('remove-blocker','insert-blocker','irrelevant')[counts[split]%3]
                try:data=request_pair(r['state'],(r['attacker'],r['target']),requested,4 if counts[split]%4==0 else 2)
                except ValueError:continue
                legacy=[g for g in legal if digest([g['headers'].get('Event'),g['headers'].get('Round'),g['moves']])==gid]
                roots.append(dict(**data,id=r['id'],split=split,population='archive',game=gid,index=index,ply=ply,
                    fen=r['fen'],source_move_prefix=r['source_move_prefix'],headers=r['source_headers'],
                    archive_turn=r['state']['actor'],overlap=dict(c19=old.get('split'),c19_training=train,
                    c21=[s for s,v in c21roots.items() if r['id'] in v],c16_or_17=gid in past16,
                    prior_legal_archive=True,matched_legal_games=[v.get('id') for v in legacy])))
                scan['status']='admitted';counts[split]+=1;break
            else:scan['status']='no-admitted-geometry'
            if counts['held']==12:break
    for split in ('development','held'):
        for variant in ('mixed','partial','open'):
            roots.append(fixture(split+'_'+variant,split,variant))
    return dict(roots=roots,census=log,archive_counts=dict(counts),source=str(SOURCE.relative_to(ROOT)),
                source_sha256=sha(SOURCE),source_receipt=sha(SOURCE.parent/'receipt.json'),license=source_receipt['source']['license'],
                attribution=source_receipt['attribution'],max_games=128,max_plies=200)


def register():
    manifest=census()
    record(ART/'registration/roots.json',manifest)
    jobs=[]
    for r in manifest['roots']:
        for state in ('before','after'):
            for arm in ARMS:
                for policy in ('L1','P2'):
                    gs=groups(r['rays'],policy)
                    jobs.append(dict(root=r['id'],split=r['split'],state=state,arm=arm,policy=policy,groups=gs))
    # Secondary config continues only pending prefixes. Projection is conservative for its step demand.
    n=sum(len(j['groups']) for j in jobs)
    rays=sum(sum(map(len,j['groups'])) for j in jobs)
    primary=[n,rays,n+rays,64*rays,12*rays,4*n+3*rays]
    secondary=[n,2*rays,n+2*rays,128*rays,24*rays,5*n+6*rays]
    # Long-lived checkpoints plus explicitly bounded panels outside the main cohort.
    extras={'parity':[210,420,630,26880,2520,1900],'losses':[18,272,290,9600,5200,1100],
            'timing':[180,360,600,23040,4200,1600],'controls-tests-reproduction':[180,220,550,14080,4300,1500]}
    estimates={'primary':primary,'secondary':secondary,**extras}
    totals=[sum(col) for col in zip(*estimates.values())]
    assert all(v<.8*cap for v,cap in zip(totals,LIMITS)),totals
    record(ART/'registration/jobs.json',dict(jobs=jobs,fields=FIELDS,estimates=estimates,totals=totals,limits=LIMITS,
            smoke=read_json(OUT/'starting-smoke/verified.json')))


if __name__=='__main__':register()
