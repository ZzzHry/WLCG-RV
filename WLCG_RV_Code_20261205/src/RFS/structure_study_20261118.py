"""Frozen, serial paired study of local size, coupling and line structure.

No algorithm edits, no RL, no outcome-based instance selection. Run --prepare,
then --batch. Every worker is isolated; evidence audit is outside solve budget.
"""
from __future__ import annotations
import argparse, copy, hashlib, importlib.util, json, math, random
import subprocess, sys, time, traceback, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import bootstrap
from study import dump, sha

SEEDS = [731, 947]
METHODS = ['compact', 'bound_warm', 'hybrid', 'repair']
CONFIGS = ['base20', 'size30', 'size40', 'tight', 'loose', 'chain', 'dense', 'rich', 'fatigue']
OUT = HERE/'structure_20261118'


def load_generator():
    spec = importlib.util.spec_from_file_location('study_generator', ROOT/'experiments/generate_instances.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def make_local(seed, n, variant='base'):
    """Nested tasks per line, fixed K=8 and C=20; variants change one factor."""
    from line_cg import validate_column
    gen = load_generator()
    full, meta = gen.generate(total_tasks=160, lines=4, total_stations=32,
                              seed=seed, graph='layered', mode_profile='rich', fatigue=.6)
    data = copy.deepcopy(full); witnesses = []
    for li, line in enumerate(data['lines']):
        line['tasks'] = line['tasks'][:n]
        ids = {t['id'] for t in line['tasks']}
        line['precedence'] = [e for e in line['precedence'] if set(e)<=ids]
        if variant == 'chain':
            line['precedence'] = [[a['id'], b['id']] for a,b in zip(line['tasks'], line['tasks'][1:])]
        if variant == 'dense':
            edges = {tuple(e) for e in line['precedence']}; rng = random.Random(seed*100+li)
            for i,a in enumerate(line['tasks']):
                for b in line['tasks'][i+1:]:
                    if rng.random()<.22: edges.add((a['id'], b['id']))
            line['precedence'] = sorted(map(list, edges), key=lambda e:tuple(map(int,e)))
        for task in line['tasks']:
            preferred = ('H','R','J')[((int(task['id'])-1)//3)%3]
            if variant != 'rich':
                rng = random.Random(seed*100000+int(task['id']))
                task['modes'] = {m:v for m,v in task['modes'].items() if m==preferred or rng.random()<.55}
        line['required_tasks'] = [t['id'] for t in line['tasks'][:round(.2*n)]]
        line['min_recovery'] = math.ceil(.35*sum(t['weight'] for t in line['tasks']))
        if variant == 'fatigue': line['fatigue_limit'] = .45
        stations = [dict(line=line['id'], station=s+1, assignments=[]) for s in range(8)]
        for rank, task in enumerate(line['tasks']):
            preferred = ('H','R','J')[((int(task['id'])-1)//3)%3]
            stations[min(7,rank*8//n)]['assignments'].append([task['id'],preferred])
        witnesses.append(validate_column(line,stations))
    data.update(name=f'paired_local{n}_L4_seed{seed}_{variant}', human_limit=32, robot_limit=32)
    gen.compact.validate_data(data)
    return data, witnesses


def freeze_sources():
    paths = list(HERE.glob('*.py')) + [ROOT/'experiments/generate_instances.py', ROOT/'sub/compact_solver.py']
    for folder in ['sub/stage9','sub/stage3','sub/stage6','sub/stage1','code/dwcg','code/milp']:
        paths += list((ROOT/folder).glob('*.py'))
    paths += [ROOT/'sub/line_cg.py',ROOT/'sub/validate.py',ROOT/'sub/stage2/stage2_verify.py',ROOT/'code/solver_backend.py']
    manifest = {}
    for p in sorted(set(paths)):
        rel=p.relative_to(ROOT); manifest[rel.as_posix()]=sha(p)
        dest=OUT/'frozen'/rel; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(p.read_bytes())
    return manifest


def feasibility(data, folder):
    """Independent zero-objective compact feasibility check, no warm start exported."""
    import pulp
    from line_cg import compact, BackendConfig, use_backend, make_solver
    from bp_solution import verify_integer_assignments
    events=[]; begin=time.perf_counter()
    with use_backend(BackendConfig(name='cplex_py',threads=1,seed=11,deadline=begin+4),events):
        model=compact.build_model(data); model.problem.setObjective(pulp.LpAffineExpression())
        model.problem.solve(make_solver(role='preflight_feasibility'))
    info=model.problem.backend_result; witness=None
    if info['has_incumbent']:
        stations=[dict(line=l['id'],station=s,assignments=[[i,m] for (li,i,ss,m),v in model.x.items()
                    if li==l['id'] and ss==s and v.value()>.5]) for l in data['lines'] for s in range(1,9)]
        witness=verify_integer_assignments(data,stations)
    result=dict(solver=info,witness=witness,seconds=time.perf_counter()-begin,
                rule='all cases retained, no witness or MIP start supplied to comparison workers')
    dump(folder,result); return 'feasible' if witness else 'infeasible' if info['status']=='infeasible' else 'unresolved'


def prepare():
    from line_cg import solve_line, BackendConfig, use_backend
    OUT.mkdir(exist_ok=False)
    for d in ['inputs','calibration','preflight','runs','tiny']: (OUT/d).mkdir()
    sources=freeze_sources()
    dump(OUT/'PREPARATION_PROTOCOL.json',dict(seeds=SEEDS,configs=CONFIGS,methods=METHODS,
        sizes=[20,30,40],lines=4,stations_per_line=8,cycle_time=20,fatigue=.6,
        calibration_seconds_per_line=2,capacity='sum calibrated local incumbent resources minus one each; minimum one',
        tighter='baseline minus one extra H and R, minimum one',loose='H=R=32',
        task_pairing='first n tasks of the same 40-task per-line rich latent bank; baseline fixed per-task mode mask',
        factor_pairing='same base20 task values/mode parameters; only declared factor changes',
        budgets={'main':30,'size40_extension':60},threads=1,solver_seed=11,reserve=2,
        selection='none; preflight outcomes do not remove cases; no RL; development mechanism study, n=2 independent task seeds',
        accounting='same in-worker deadline, import/persistence reserve 2s, parent records external elapsed and overshoots',
        source_sha256=sources))
    manifest=[]
    for seed in SEEDS:
        caps={}
        for n in [20,30,40]:
            data,witnesses=make_local(seed,n); certs=[]
            with use_backend(BackendConfig(name='cplex_py',threads=1,seed=11),[]):
                for line,w in zip(data['lines'],witnesses):
                    col,cert=solve_line(line,time_limit=2,purpose='study_capacity_calibration')
                    certs.append(cert)
                    if col is None: col=w
                    caps.setdefault(n,[0,0]);caps[n][0]+=col['human'];caps[n][1]+=col['robot']
            caps[n]=[max(1,v-1) for v in caps[n]]
            dump(OUT/'calibration'/f'n{n}_s{seed}.json',dict(certificates=certs,capacities=caps[n],
                all_optimal=all(c['optimal'] for c in certs),fallback_used=any(c['column'] is None for c in certs)))
        for config in CONFIGS:
            n=30 if config=='size30' else 40 if config=='size40' else 20
            variant=config if config in ['chain','dense','rich','fatigue'] else 'base'
            data,_=make_local(seed,n,variant)
            h,r=caps[n]
            if config=='tight': h,r=max(1,h-1),max(1,r-1)
            if config=='loose': h=r=32
            data.update(human_limit=h,robot_limit=r,name=f'{config}_s{seed}')
            case=f'{config}_s{seed}'; path=OUT/'inputs'/f'{case}.json';dump(path,data)
            state=feasibility(data,OUT/'preflight'/f'{case}.json')
            row=dict(case=case,seed=seed,config=config,tasks_per_line=n,variant=variant,
                input_sha256=sha(path),feasibility_preflight=state,metadata=load_generator().metadata(data))
            manifest.append(row);dump(OUT/'MANIFEST.json',manifest)
            print('PREPARED',case,'H/R',h,r,state,flush=True)
    # Assert controlled comparisons and nested task banks before running anything.
    for seed in SEEDS:
        get=lambda c:json.loads((OUT/'inputs'/f'{c}_s{seed}.json').read_bytes())
        b=get('base20')
        for config in ['tight','loose']:
            assert get(config)['lines']==b['lines']
        for config in ['chain','dense','rich','fatigue']:
            d=get(config);assert [d[k] for k in ['human_limit','robot_limit']]==[b[k] for k in ['human_limit','robot_limit']]
            for a,l in zip(b['lines'],d['lines']):
                x,y=copy.deepcopy(a),copy.deepcopy(l)
                if config in ['chain','dense']:x.pop('precedence');y.pop('precedence')
                elif config=='fatigue':x.pop('fatigue_limit');y.pop('fatigue_limit')
                else:
                    for t,u in zip(x['tasks'],y['tasks']):
                        assert all(u['modes'][m]==v for m,v in t['modes'].items())
                        t.pop('modes');u.pop('modes')
                assert x==y,(seed,config)
        for small,big in [('base20','size30'),('size30','size40')]:
            for a,l in zip(get(small)['lines'],get(big)['lines']):assert a['tasks']==l['tasks'][:len(a['tasks'])]
    protocol=json.loads((OUT/'PREPARATION_PROTOCOL.json').read_bytes())
    protocol.update(instances=manifest,expected_main_runs=72,expected_extension_runs=8,
                    prepare_complete=True,controlled_pairing_assertions='PASS')
    dump(OUT/'PROTOCOL.json',protocol)
    print('FROZEN 18 inputs, 80 planned comparison runs',flush=True)


def worker(a):
    start=time.perf_counter();a.out.mkdir(exist_ok=False)
    raw=a.input.read_bytes();(a.out/'instance.json').write_bytes(raw);data=json.loads(raw)
    trace=[]
    def progress(kind,lb,ub,details):
        e=dict(seconds=time.perf_counter()-start,kind=kind,lb=lb,ub=ub,**details)
        trace.append(e);dump(a.out/'live_progress.json',e)
    if a.method=='compact':
        from compact_solver import run
        r=run(data,time_limit=max(.001,a.seconds-2-(time.perf_counter()-start)),log_dir=a.out/'logs')
        lb,ub=r['global_lower_bound'],r['global_upper_bound'];proven=r['global_integer_optimal_proven']
        # No incumbent callback: no invented compact anytime trajectory.
        summary=dict(rounds=None,phase1_rounds=None,phase2_rounds=None,columns=None,
            profile_queries=0,repair_calls=0,repair_seconds=0,repair_bound_reduction=0,
            native_calls=len(r['solver_events']),native_solver_seconds=sum(e['solver_time'] for e in r['solver_events']),
            lp_proven=None,lp_objective=None,error=None)
    else:
        from anchor_repair_v4 import run
        r=run(data,time_limit=max(.001,a.seconds-2-(time.perf_counter()-start)),
              mode='hybrid' if a.method=='repair' else a.method,enabled=a.method=='repair',progress=progress)
        lb,ub=r['lower_bound'],r['upper_bound'];proven=r['global_integer_optimal_proven']
        rounds=[h for h in r['history'] if h['pricing']]
        events=r['rfs_native_events']+r['solver_events']
        summary=dict(rounds=len(rounds),phase1_rounds=sum(h['phase']==1 for h in rounds),
            phase2_rounds=sum(h['phase']==2 for h in rounds),columns=r['columns'],
            profile_queries=sum(e.get('profile_certificate') is not None for e in r['rfs_records']),
            repair_calls=sum(e['certificate'] is not None for e in r['proof_repairs']),
            repair_seconds=sum(e['total_seconds'] for e in r['proof_repairs']),
            repair_bound_reduction=sum(e['before_upper']-e['after_upper'] for e in r['proof_repairs']),
            native_calls=len(events),native_solver_seconds=sum(e['solver_time'] for e in events),
            lp_proven=r['lp_optimal_proven'],lp_objective=r['lp_objective'],error=r['error'])
    elapsed=time.perf_counter()-start
    summary.update(method=a.method,budget_seconds=a.seconds,lb=lb,ub=ub,
        gap_percent=None if lb is None or ub is None else 100*max(0,ub-lb)/max(1,abs(lb)),
        proven=proven,status=r['status'],worker_seconds=elapsed,
        first_verified_lb_seconds=next((e['seconds'] for e in trace if e['lb'] is not None),None),
        input_sha256=sha(a.input))
    dump(a.out/'trace.json',trace)
    (a.out/'result.json.zlib').write_bytes(zlib.compress(json.dumps(r,allow_nan=False).encode()))
    summary['certificate_sha256']=sha(a.out/'result.json.zlib');dump(a.out/'summary.json',summary)
    if summary['error']:raise RuntimeError(summary['error'])


def audit_run(folder):
    from validate import check_witness,close
    data=json.loads((folder/'instance.json').read_bytes())
    r=json.loads(zlib.decompress((folder/'result.json.zlib').read_bytes()))
    s=json.loads((folder/'summary.json').read_bytes())
    if s['method']=='compact':
        if r['witness']:check_witness(data,r['witness'],s['lb'])
        if s['proven']:
            assert r['solver_result']['optimal'];close(s['lb'],s['ub'])
        if s['lb'] is not None and s['ub'] is not None:assert s['ub']>=s['lb']-1e-5
        check=dict(status='PASS',scope='original-data witness, native bound/status; no enumeration')
    else:
        from verify_anchor_v4 import audit
        check=audit(data,r,tiny=False)
    assert sha(folder/'instance.json')==s['input_sha256']
    assert sha(folder/'result.json.zlib')==s['certificate_sha256']
    dump(folder/'audit.json',check)


def batch():
    protocol=json.loads((OUT/'PROTOCOL.json').read_bytes());rows=[]
    for budget,configs in [(30,CONFIGS),(60,['size40'])]:
        for ci,config in enumerate(configs):
            for si,seed in enumerate(SEEDS):
                order=METHODS[(ci+si)%4:]+METHODS[:(ci+si)%4]
                if si:order=list(reversed(order))
                for method in order:
                    case=f'{config}_s{seed}';folder=OUT/'runs'/f'{case}__{method}__b{budget}'
                    if (folder/'accounting.json').exists() and (folder/'audit.json').exists():
                        rows.append(json.loads((folder/'accounting.json').read_bytes()));continue
                    for rel,h in protocol['source_sha256'].items():assert sha(ROOT/rel)==h,rel
                    print('START',folder.name,flush=True);begin=time.perf_counter()
                    cmd=[sys.executable,__file__,'--worker','--out',str(folder),'--input',str(OUT/'inputs'/f'{case}.json'),
                         '--method',method,'--seconds',str(budget)]
                    p=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=budget+20)
                    e2e=time.perf_counter()-begin
                    (OUT/'runs'/f'{folder.name}.stdout.txt').write_text(p.stdout+p.stderr,encoding='utf-8')
                    if p.returncode:raise RuntimeError(p.stdout+p.stderr)
                    row=json.loads((folder/'summary.json').read_bytes())
                    row.update(case=case,config=config,seed=seed,e2e_seconds=e2e,timely=e2e<=budget)
                    dump(folder/'accounting.json',row)
                    p=subprocess.run([sys.executable,__file__,'--audit',str(folder)],cwd=ROOT,capture_output=True,
                                     text=True,encoding='utf-8',errors='replace',timeout=120)
                    (folder/'audit.stdout.txt').write_text(p.stdout+p.stderr,encoding='utf-8')
                    if p.returncode:raise RuntimeError(p.stdout+p.stderr)
                    rows.append(row);dump(OUT/'SUMMARY.json',rows)
                    print('DONE',folder.name,'LB',row['lb'],'gap%',row['gap_percent'],'proof',row['proven'],
                          'rounds',row['rounds'],'e2e',round(e2e,2),flush=True)
    dump(OUT/'SUMMARY.json',rows)
    dump(OUT/'COMPLETE.json',dict(runs=len(rows),audits_pass=True,timely=sum(r['timely'] for r in rows),
        late=sum(not r['timely'] for r in rows),source_hashes_unchanged=True))


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--batch',action='store_true')
    p.add_argument('--worker',action='store_true');p.add_argument('--out',type=Path);p.add_argument('--input',type=Path)
    p.add_argument('--method',choices=METHODS);p.add_argument('--seconds',type=float);p.add_argument('--audit',type=Path)
    a=p.parse_args()
    if a.prepare:prepare()
    elif a.batch:batch()
    elif a.audit:audit_run(a.audit)
    elif a.worker:worker(a)
