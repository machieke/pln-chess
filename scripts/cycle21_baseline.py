"""Verify the baseline bytes used for registration and again after source freeze."""
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
from pln_chess.common import ROOT, digest, read_json
from pln_chess.pln import Runtime
from pln_chess.cycle6.inference import production_code_hash
from research.cycle19.records import record, sha
from scripts import cycle14_evidence as c14, cycle15_evidence as transport

START = 'cc67434449a2c2611e5d5e92f4a780605de7ad45'
BRANCH = 'cycle21-native-workspace-policy'
REG = ROOT/'artifacts/cycle21/registration'
OUT = Path(os.environ.get('C21_OUT','/data/pln-chess-cycle21-evidence'))


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def inventory():
    rt = Runtime()
    rt.verify()
    locked = read_json(ROOT/'artifacts/cycle20/registration/baseline.json')
    cp = ROOT/'artifacts/cycle12/model/C12-default.json'
    assert sha(cp) == locked['legal_checkpoint_sha256']
    assert read_json(cp)['version'] == locked['legal_semantic_identity']
    assert production_code_hash() == locked['operational_source']
    assert rt.manifest == locked['runtime'] and sys.version.split()[0]=='3.12.12'
    assert not git('diff', START, '--', *['artifacts/cycle'+str(i) for i in range(1,21)])
    protected = {p:sha(ROOT/p) for p in git('ls-tree','-r','--name-only', START).splitlines()}
    result = {}
    for i in range(14,21):
        path = ROOT/f'publication/cycle{i}/manifest.json'
        if i==14:
            check = c14.verify(Path('/data/pln-chess-cycle6-delivery'), c14.load_manifest(path))
            packs = []
        else:
            m = transport.load(path)
            base = Path(m['original_local_root'])
            check = transport.verify(base,m)
            packs = []
            for a in m['assets']:
                pack = base/'packs'/a['name']
                assert sha(pack)==a['sha256'],pack
                packs.append(a['sha256'])
        assert check['passed'],i
        result[i]=dict(manifest=sha(path),files_verified=check,pack_hashes=packs)
    return dict(start=START,branch=BRANCH,urls={k:git('remote','get-url',*a,'--all','origin') for k,a in [('fetch',[]),('push',['--push'])]},
        protected=len(protected),protected_map=digest(protected),runtime=rt.manifest,python=sys.version.split()[0],
        operational_source=production_code_hash(),checkpoint=sha(cp),semantic=read_json(cp)['version'],historical=result,
        model_versions={k:v['model']['version'] for k,v in read_json(ROOT/'artifacts/cycle19/learning/models.json').items() if k in ('D-AB','S-AA')},
        evidence={p:protected[p] for p in protected if p.startswith(('artifacts/cycle20/','publication/cycle20/'))}),protected


if __name__=='__main__':
    value,files=inventory()
    if '--final' in sys.argv:
        assert value==read_json(REG/'baseline.json') or digest(value)==digest(read_json(REG/'baseline.json'))
        record(OUT/'verification/protected-final.json',dict(passed=True,files=len(files),identity=digest(files)))
    else:
        record(OUT/'registration/protected.json',files)
        record(REG/'baseline.json',value)
