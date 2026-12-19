"""Frozen serial development experiment with per-run evidence and replay."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys,time,zlib
from bootstrap import ROOT
HERE=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,r):
    t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');t.replace(p)
def worker(a):
    start=time.perf_counter();a.out.mkdir(exist_ok=False);raw=a.input.read_bytes();(a.out/'instance.json').write_bytes(raw)
    data=json.loads(raw);trace=[]
    def progress(kind,lb,ub,details):trace.append(dict(seconds=time.perf_counter()-start,kind=kind,lb=lb,ub=ub,**details))
    remaining=max(.01,a.seconds-2-(time.perf_counter()-start))
    if a.method=='original':
        from cg_balanced import run
        r=run(data,time_limit=remaining,pricing='warm',init_seconds=.5,quota=False,progress=progress)
    else:
        from rfs_cg import run
        r=run(data,mode=a.method,time_limit=remaining,progress=progress)
    dump(a.out/'trace.json',trace)
    blob=zlib.compress(json.dumps(r,allow_nan=False).encode());(a.out/'result.json.zlib').write_bytes(blob)
    lb,ub=r['lower_bound'],r['upper_bound']
    g=lambda l,u:1. if l is None or u is None else min(1.,max(0.,u-l)/max(1.,abs(l)))
    area=0.;last=0.;gap=1.
    for e in trace:
        t=min(a.seconds,e['seconds']);area+=gap*max(0,t-last);last=t
        if e['seconds']<=a.seconds:gap=g(e['lb'],e['ub'])
    area+=gap*max(0,a.seconds-last)
    records=r.get('rfs_records',[])
    row=dict(method=a.method,budget_seconds=a.seconds,lb=lb,ub=ub,gap_percent=None if lb is None or ub is None else 100*max(0,ub-lb)/max(1,abs(lb)),
             proven=r['global_integer_optimal_proven'],status=r['status'],error=r['error'],gap_area=area/a.seconds,
             worker_seconds=time.perf_counter()-start,cg_seconds=r['wall_seconds'],rounds=sum(bool(h['pricing']) for h in r['history']),
             native_pricing_calls=sum(e['role']=='pricing' for e in r.get('rfs_native_events',r['solver_events'])),
             profile_queries=sum(e['profile_certificate'] is not None for e in records),
             derived_pricing=sum(e.get('reason')!='whole_line_fallback' for e in records),
             profile_positive=sum(e.get('reason')=='profile_positive_column' for e in records),
             pricing_calls=r['pricing_calls'],columns=r['columns'],input_sha256=sha(a.out/'instance.json'),certificate_sha256=sha(a.out/'result.json.zlib'))
    dump(a.out/'summary.json',row)
    if r['error']:raise RuntimeError(r['error'])
def audit_one(folder):
    from rfs_verify import audit
    data=json.loads((folder/'instance.json').read_bytes());r=json.loads(zlib.decompress((folder/'result.json.zlib').read_bytes()))
    check=audit(data,r,tiny=False);dump(folder/'audit.json',check)
    print('AUDIT PASS',flush=True)
def main(a):
    a.out.mkdir(exist_ok=False);inputs=a.out/'inputs';inputs.mkdir()
    cases=[('n80_s32','sub/stage12/evidence/formal600/tasks080_lines04_conflict_candidate_seed32__balanced_bound/instance.json'),
           ('n120_s32','sub/stage12/evidence/formal600/tasks120_lines06_conflict_candidate_seed32__balanced_bound/instance.json'),
           ('hard120_s407','RL/expanded_validation_20261114/evidence/v3/inputs/n120_s407.json')]
    methods=['original','bound_warm','envelope','hybrid'];manifest={}
    files=list(HERE.glob('*.py'))+list((ROOT/'sub/stage9').glob('*.py'))+list((ROOT/'sub/stage3').glob('*.py'))
    files += [ROOT/'sub/line_cg.py',ROOT/'sub/stage6/profile_pp.py',ROOT/'code/solver_backend.py']+list((ROOT/'code/dwcg').glob('*.py'))+list((ROOT/'code/milp').glob('*.py'))
    for p in files:
        rel=p.relative_to(ROOT);manifest[rel.as_posix()]=sha(p);q=a.out/'frozen'/rel;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(p.read_bytes())
    for name,rel in cases:(inputs/f'{name}.json').write_bytes((ROOT/rel).read_bytes())
    dump(a.out/'PROTOCOL.json',dict(cases=cases,methods=methods,budget_seconds=a.seconds,reserve_seconds=2,threads=1,solver_seed=11,
                                  order='serial; rotate methods per case; reverse rotation for repeat',source_sha256=manifest,
                                  repetitions=a.repeats,scope='development only; no RL; no profile postprocessing in any arm',
                                  profile_cap_seconds=.35,profile_fraction_of_line_quota=.15,at_most_one_attempt_per_profile=True))
    rows=[]
    for rep in range(a.repeats):
        for ci,(case,_) in enumerate(cases):
            order=methods[ci:]+methods[:ci]
            if rep%2:order=list(reversed(order))
            for method in order:
                for rel,h in manifest.items():assert sha(ROOT/rel)==h,rel
                folder=a.out/f'{case}__{method}__r{rep+1}';cmd=[sys.executable,__file__,'--worker','--method',method,'--input',str(inputs/f'{case}.json'),'--seconds',str(a.seconds),'--out',str(folder)]
                print('START',folder.name,flush=True);t=time.perf_counter()
                p=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=a.seconds+15)
                elapsed=time.perf_counter()-t
                (a.out/(folder.name+'.stdout.txt')).write_text(p.stdout+p.stderr,encoding='utf-8')
                assert p.returncode==0,p.stdout+p.stderr
                s=json.loads((folder/'summary.json').read_bytes());s.update(case=case,repeat=rep+1,e2e_seconds=elapsed,timely=elapsed<=a.seconds)
                dump(folder/'accounting.json',s)
                p=subprocess.run([sys.executable,__file__,'--audit',str(folder)],capture_output=True,text=True,cwd=ROOT,timeout=120)
                (folder/'audit.stdout.txt').write_text(p.stdout+p.stderr,encoding='utf-8');assert p.returncode==0,p.stdout+p.stderr
                rows.append(s);dump(a.out/'SUMMARY.json',rows)
                print('DONE',json.dumps(s,ensure_ascii=False),flush=True)
    dump(a.out/'COMPLETE.json',dict(runs=len(rows),audits_pass=True))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path);p.add_argument('--seconds',type=float,default=30);p.add_argument('--repeats',type=int,default=1)
    p.add_argument('--worker',action='store_true');p.add_argument('--method');p.add_argument('--input',type=Path);p.add_argument('--audit',type=Path);a=p.parse_args()
    if a.audit:audit_one(a.audit)
    elif a.worker:worker(a)
    else:main(a)
