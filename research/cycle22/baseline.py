"""Research identities, pristine source inventory and separate Cycle 22 metering."""
import json
import os
from pathlib import Path
from contextlib import closing
from pln_chess.common import ROOT, digest, read_json
from pln_chess.pln import Runtime
from research.cycle19.records import record, sha
from research.cycle21.meter import Ledger, FIELDS, Refusal
from scripts.cycle21_baseline import git, inventory
from scripts import cycle15_evidence as packs

START = '19875995cd24457786b95a1c47caaf4bd3989fd0'
BRANCH = 'cycle22-native-king-exposure'
ART = ROOT / 'artifacts/cycle22'
OUT = Path(os.environ.get('C22_OUT', '/data/pln-chess-cycle22-evidence'))
LIMITS = (6000, 6000, 10000, 350000, 100000, 24000)


class Meter(Ledger):
    def __init__(self, root, phase):
        sealed = ROOT / 'publication/cycle22/manifest.json'
        if sealed.exists() and Path(root).resolve().is_relative_to(Path(read_json(sealed)['original_local_root']).resolve()):
            raise ValueError('Use a new ledger outside the sealed evidence')
        super().__init__(root, phase)

    def admit(self, starts, derivations, frames, selected, selectors, cpu):
        demand = (starts, derivations, frames, selected, selectors, cpu)
        if min(demand) < 0:
            raise ValueError('Negative native resource demand')
        fraction = 1 if self.phase.startswith(('verify','publish')) else .8
        with closing(self.connect()) as db:
            db.execute('begin immediate')
            used = db.execute('select ' + ','.join(f'coalesce(sum({k}),0)' for k in FIELDS) + ' from attempts').fetchone()
            refused = any(u+d > cap*fraction for u,d,cap in zip(used,demand,LIMITS))
            row = db.execute('insert into attempts values(NULL,?,?,?,?,?,?,?,?,?,?)',
                (self.phase, 'refused' if refused else 'reserved', json.dumps(demand), '{}', *((0,)*6 if refused else demand))).lastrowid
            db.commit()
        if refused:
            raise Refusal(f'Native resource admission denied at attempt {row}')
        return row

    def summary(self):
        return dict(super().summary(), limits=dict(zip(FIELDS,LIMITS)))


def baseline(final=False):
    assert git('rev-parse', START)==START and git('branch','--show-current')==BRANCH
    assert git('remote','get-url','origin')==git('remote','get-url','--push','origin')=='ssh://git@github.com/machieke/pln-chess'
    value,_=inventory()
    manifest=ROOT/'publication/cycle21/manifest.json'
    m=packs.load(manifest)
    prior=Path(m['original_local_root'])
    assert packs.verify(prior,m)['passed']
    for asset in m['assets']:
        assert sha(prior/'packs'/asset['name'])==asset['sha256']
    files={p:sha(ROOT/p) for p in git('ls-tree','-r','--name-only',START).splitlines()}
    # Compare against the actual tracked baseline, including deletions and local edits.
    assert not git('diff','--diff-filter=MDCRT',START,'--')
    result=dict(start=START,branch=BRANCH,remote=value['urls'],protected=len(files),files_digest=digest(files),
                historical=value['historical'],cycle21_manifest=sha(manifest),models=value['model_versions'],
                legal_checkpoint=value['checkpoint'],operational_source=value['operational_source'],runtime=Runtime().manifest)
    if final:
        assert digest(result)==digest(read_json(ART/'registration/baseline.json'))
        record(OUT/'verification/protected-final.json', result)
    else:
        record(OUT/'registration/protected.json',files)
        record(ART/'registration/baseline.json',result)


if __name__=='__main__':
    import sys
    baseline('--final' in sys.argv)
