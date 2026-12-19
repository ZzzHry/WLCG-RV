"""Portable entry points. Run fresh experiments separately from deposited evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zlib

ROOT = Path(__file__).resolve().parent
METHODS = ['compact','certification','wlcg','wlcg-dp','wlcg-rv','soa','dmshoa','eooa','ardo','zoa']

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')

def worker(a):
    origin = time.perf_counter()
    comparison_origin = a.comparison_origin
    sys.path.insert(0, str(ROOT/'src/RFS'))
    import bootstrap
    # Certification needs the identical stage9/stage6 helper precedence.
    data = json.loads(a.input.read_bytes())
    if a.method in ('compact','certification'):
        if a.method == 'compact':
            from compact_solver import run
            raw = run(data,time_limit=max(.01,a.seconds-5-(time.perf_counter()-origin)))
        else:
            from balanced_bound import run
            raw = run(data,time_limit=max(.01,a.seconds-5-(time.perf_counter()-origin)),cg_fraction=.9,cg_cap_seconds=1000000)
        lb,ub = raw.get('global_lower_bound'),raw.get('global_upper_bound')
    elif a.method in ('wlcg','wlcg-dp','wlcg-rv'):
        from integer_guided import run
        seconds = a.seconds - 2
        if comparison_origin is not None:
            seconds = comparison_origin + a.seconds - 3 - time.perf_counter()
        raw=run(data,{'wlcg':'cg','wlcg-dp':'dp','wlcg-rv':'joint'}[a.method],seconds=max(.01,seconds))
        lb,ub=raw['lb'],raw['ub']
        if raw['base'].get('error'): raise RuntimeError(raw['base']['error'])
    else:
        sys.path.insert(0,str(ROOT/'src/sub/exp/fig8_seed_search_20261128'))
        from adapter import solve
        budget_origin = origin if comparison_origin is None else comparison_origin
        raw=solve(data,a.method,a.seed,budget_origin+a.seconds-3,budget_origin)
        lb=raw['witness']['objective'] if raw['witness'] else None
        ub=None
    from validate import check_witness
    witness=raw.get('witness')
    if witness: check_witness(data,witness,lb)
    if raw.get('error'): raise RuntimeError(raw['error'])
    (a.out/'result.json.zlib').write_bytes(zlib.compress(json.dumps(raw,allow_nan=False).encode()))
    save(a.out/'summary.json',dict(method=a.method,search_seed=a.seed,solver_seed=11,threads=1,
        profit=lb,upper_bound=ub,verified=witness is not None,worker_seconds=time.perf_counter()-origin,
        budget_seconds=a.seconds,input_sha256=hashlib.sha256(a.input.read_bytes()).hexdigest()))

def execute(a):
    a.out=a.out.resolve()
    a.out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    command=[sys.executable,str(ROOT/'run.py'),'_worker','--input',str(a.input.resolve()),
             '--method',a.method,'--seconds',str(a.seconds),'--seed',str(a.seed),'--out',str(a.out)]
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    watchdog_grace = 30
    if a.suite == 'comparison':
        command.extend(['--comparison-origin', str(started)])
        env['PYTHONHASHSEED'] = '0'
        watchdog_grace = 10
    try:
        p=subprocess.run(command,capture_output=True,env=env,timeout=a.seconds+watchdog_grace)
        elapsed=time.perf_counter()-started
        (a.out/'console.txt').write_bytes(p.stdout+p.stderr)
        save(a.out/'accounting.json',dict(outer_seconds=elapsed,budget_seconds=a.seconds,timely=elapsed<=a.seconds,returncode=p.returncode))
        if p.returncode: raise RuntimeError(f'Worker failed; inspect {a.out}/console.txt')
        print((a.out/'summary.json').read_text(encoding='utf-8'),flush=True)
    except subprocess.TimeoutExpired as exc:
        (a.out/'console.txt').write_bytes((exc.stdout or b'')+(exc.stderr or b''))
        save(a.out/'accounting.json',dict(outer_seconds=time.perf_counter()-started,budget_seconds=a.seconds,timely=False,watchdog_terminated=True))
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['doctor','verify','solve','suite','_worker'])
    p.add_argument('--input',type=Path)
    p.add_argument('--method',choices=METHODS,default='wlcg-rv')
    p.add_argument('--seconds',type=float,default=30)
    p.add_argument('--seed',type=int,default=17)
    p.add_argument('--out',type=Path,default=ROOT/'outputs/run')
    p.add_argument('--suite',choices=['certification','robustness','ablation','capacity','comparison'])
    p.add_argument('--comparison-origin',type=float,help=argparse.SUPPRESS)
    a=p.parse_args()
    if a.action=='doctor':
        import importlib.metadata as md
        for name in ['pulp','numpy','matplotlib','cplex']:
            try: print(name,md.version(name))
            except md.PackageNotFoundError: print(name,'not installed as a Python distribution')
        sys.path.insert(0,str(ROOT/'src/code'))
        from solver_backend import load_cplex
        cplex=load_cplex(); solver=cplex.Cplex(); print('CPLEX',solver.get_version()); solver.end()
    elif a.action=='verify':
        records=json.loads((ROOT/'MANIFEST.json').read_bytes())
        for name,digest in records.items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
        print('PASS',len(records),'packaged file hashes')
    elif a.action=='_worker': worker(a)
    elif a.action=='solve':
        if a.input is None:p.error('--input is required')
        if a.seconds<=5:p.error('--seconds must exceed5')
        execute(a)
    else:
        if not a.suite:p.error('--suite is required')
        cases=json.loads((ROOT/f'suites/{a.suite}.json').read_bytes())
        a.out.mkdir(parents=True,exist_ok=False)
        for i,case in enumerate(cases):
            methods=case['methods']; shift=i%len(methods)
            seeds=[17,29,43] if a.suite=='comparison' else [17]
            for seed in seeds:
                for method in methods[shift:]+methods[:shift]:
                    args=argparse.Namespace(input=ROOT/case['input'],method=method,seconds=case['seconds'],seed=seed,
                        suite=a.suite,out=a.out/f"{case['case']}__{method}__s{seed}")
                    execute(args)
            if a.suite=='comparison':
                execute(argparse.Namespace(input=ROOT/case['input'],method='wlcg-rv',seconds=case['seconds'],seed=71,
                    suite=a.suite,out=a.out/f"{case['case']}__wlcg-rv__s71"))

if __name__=='__main__':main()
