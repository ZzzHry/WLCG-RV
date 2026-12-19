"""Untimed all-run diagnostic: final pool versus pool + existing cache witnesses.

Exact resource-state DP; these post-budget results MUST NOT replace timed incumbents.
No new line/profile pricing, no change to input or optimization algorithm.
"""
import copy,json,sys,time,zlib
from pathlib import Path
import bootstrap
from study import dump,sha
from line_cg import column_key
from bp_solution import verify_integer_assignments
from validate import check_column,check_witness
from structure_study_20261118 import OUT

def exact_pool_dp(data,pool):
    states={(0,0):(0.,[])};layers=[]
    for line in data['lines']:
        nxt={}
        for (h,r),(value,path) in states.items():
            for index,c in enumerate(pool[line['id']]):
                key=(h+c['human'],r+c['robot']);v=value+c['profit']
                if key[0]>data['human_limit'] or key[1]>data['robot_limit']:continue
                if key not in nxt or v>nxt[key][0]+1e-9:nxt[key]=(v,path+[index])
        states=nxt;layers.append(len(states))
    if not states:return dict(optimal=True,feasible=False,objective=None,witness=None,state_counts=layers)
    objective,path=max(states.values(),key=lambda v:v[0]);stations=[]
    for line,index in zip(data['lines'],path):stations+=pool[line['id']][index]['stations']
    witness=verify_integer_assignments(data,stations,expected=objective);check_witness(data,witness,objective)
    return dict(optimal=True,feasible=True,objective=objective,witness=witness,state_counts=layers,choice_indices=path)

def main():
    target=OUT/'pool_diagnostic';target.mkdir(exist_ok=False)
    runs=[r for r in json.loads((OUT/'SUMMARY.json').read_bytes()) if r['method']!='compact']
    dump(target/'PROTOCOL.json',dict(runs=[f"{r['case']}__{r['method']}__b{int(r['budget_seconds'])}" for r in runs],
        source_sha256=sha(Path(__file__)),engine='independent exact finite resource-state dynamic programming',
        comparison=['saved_RMP_pool','saved_pool_plus_existing_cache_columns'],
        scope='post-budget diagnosis on ALL 60 CG runs; no new pricing, no performance claim, no replacement of timed results'))
    tiny_checks=[]
    for folder in sorted((OUT/'tiny').iterdir()):
        if not folder.is_dir():continue
        d=json.loads((folder/'instance.json').read_bytes());full=json.loads((folder/'full_pool.json').read_bytes())
        truth=json.loads((folder/'full_IP.json').read_bytes());actual=exact_pool_dp(d,full)
        assert actual['optimal'] and abs(actual['objective']-truth['objective'])<1e-5
        tiny_checks.append(dict(case=folder.name,DP=actual['objective'],full_IP=truth['objective'],status='PASS'))
    assert len(tiny_checks)==7;dump(target/'DP_TINY_CROSSCHECKS.json',tiny_checks)
    rows=[]
    for s in runs:
        name=f"{s['case']}__{s['method']}__b{int(s['budget_seconds'])}";folder=OUT/'runs'/name
        r=json.loads(zlib.decompress((folder/'result.json.zlib').read_bytes()));data=json.loads((folder/'instance.json').read_bytes())
        evidence={};aug=copy.deepcopy(r['pool'])
        for line in data['lines']:
            lid=line['id'];keys={column_key(c) for c in aug[lid]}
            for c in r['rfs_cache'][lid]['columns']:
                check_column(line,c)
                if column_key(c) not in keys:aug[lid].append(c);keys.add(column_key(c))
        row=dict(case=s['case'],config=s['config'],method=s['method'],budget=s['budget_seconds'],timed_lb=s['lb'],timed_ub=s['ub'],
                 saved_columns=sum(map(len,r['pool'].values())),augmented_columns=sum(map(len,aug.values())))
        for label,pool in [('pool',r['pool']),('pool_cache',aug)]:
            begin=time.perf_counter();solved=exact_pool_dp(data,pool)
            if solved['witness']:
                lb=solved['witness']['objective'];check_witness(data,solved['witness'],lb)
                if s['ub'] is not None:assert lb<=s['ub']+1e-5
            else:lb=None
            evidence[label]=solved;row[label+'_lb']=lb;row[label+'_optimal']=solved['optimal']
            row[label+'_seconds']=time.perf_counter()-begin
            row[label+'_gain']=None if lb is None or s['lb'] is None else lb-s['lb']
        dump(target/(name+'.json'),evidence);rows.append(row);dump(target/'SUMMARY.json',rows)
    dump(target/'VALIDATION.json',dict(status='PASS',runs=len(rows),exact_pool_DP_solves=2*len(rows),
        all_witnesses_independently_validated=True,timed_results_unchanged=True,tiny_DP_vs_enumerated_full_IP_checks=len(tiny_checks)))
    print('POOL DIAGNOSTIC PASS',len(rows),flush=True)

if __name__=='__main__':sys.stdout.reconfigure(encoding='utf-8');main()
