"""Audit the entire reachable delivery and proposed index, including superseded blobs."""
import re
import subprocess
from pathlib import Path
from scripts.cycle21_baseline import START, BRANCH, ROOT, git

def review():
    assert git('branch','--show-current')==BRANCH
    approved='ssh://git@github.com/machieke/pln-chess'
    for args in ([],['--push']):
        assert git('remote','get-url',*args,'--all','origin').splitlines()==[approved]
    rewrites=subprocess.run(['git','config','--get-regexp',r'url\..*\.(insteadof|pushinsteadof)'],cwd=ROOT,capture_output=True,text=True)
    assert rewrites.returncode in (0,1) and all('dhall-lang' in line for line in rewrites.stdout.splitlines())
    paths=git('diff','--cached','--name-status',START).splitlines()
    allowed=re.compile(r'A\t(?:PLN_Chess_Cycle_21_Codex_Brief\.md|(?:research|docs|artifacts|publication)/cycle21/[\w./-]+|scripts/cycle21[\w-]*\.py|tests/test_cycle21[\w-]*\.py)$')
    assert paths and all(allowed.fullmatch(p) for p in paths), paths
    head=git('rev-parse','HEAD')
    candidate=git('commit-tree',git('write-tree'),'-p',head,'-m','Cycle 21 index audit')
    listing=git('rev-list','--objects',START+'..'+candidate)
    info=subprocess.check_output(['git','cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)'],cwd=ROOT,input='\n'.join(l.split()[0] for l in listing.splitlines())+'\n',text=True)
    sizes=[]
    for line in info.splitlines():
        obj,kind,size=line.split()
        if kind!='blob':continue
        sizes.append(int(size))
        assert sizes[-1]<10*1024**2,obj
        data=subprocess.check_output(['git','cat-file','blob',obj],cwd=ROOT)
        assert not re.search(rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{25,}|sk-proj-[A-Za-z0-9_-]{40,}|https?://[^/\s:]+:[^/\s@]+@',data),obj
    assert sum(sizes)<100*1024**2
    return dict(previous=head,paths=len(paths),new_blobs=len(sizes),bytes=sum(sizes),largest=max(sizes),urls=approved)
if __name__=='__main__':print(review())
