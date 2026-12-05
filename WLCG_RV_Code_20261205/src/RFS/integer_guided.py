"""Timed pool DP and single-line reoptimization with exact other-line DP values."""
import copy, inspect, json, math, sys, time, zlib
from pathlib import Path
import bootstrap
import pulp
import anchor_repair_v4 as anchor
from diagnose_structure_pool_20261118 import exact_pool_dp
from line_cg import column_key, local_data, validate_column, compact, verify_integer_assignments
from solver_backend import BackendConfig, use_backend, make_solver
from validate import check_witness


def resource_states(data, pool, excluded):
    states = {(0, 0): (0.0, [])}
    for line in data['lines']:
        if line['id'] == excluded:
            continue
        following = {}
        for (h, r), (value, path) in states.items():
            for index, column in enumerate(pool[line['id']]):
                key = (h + column['human'], r + column['robot'])
                candidate = value + column['profit']
                if key[0] > data['human_limit'] or key[1] > data['robot_limit']:
                    continue
                if key not in following or candidate > following[key][0]:
                    following[key] = (candidate, path + [(line['id'], index)])
        states = following
    return states


def joint_solve(data, line, pool, seconds):
    started = time.perf_counter()
    states = resource_states(data, pool, line['id'])
    model = compact.build_model(local_data(line))
    options = list(states.items())
    selectors = [pulp.LpVariable(f'other_state_{i}', cat='Binary') for i in range(len(options))]
    model.problem += pulp.lpSum(selectors) == 1, 'one_other_line_combination'
    model.problem += pulp.lpSum(model.h.values()) + pulp.lpSum(key[0]*y for (key,_),y in zip(options,selectors)) <= data['human_limit'], 'joint_h'
    model.problem += pulp.lpSum(model.r.values()) + pulp.lpSum(key[1]*y for (key,_),y in zip(options,selectors)) <= data['robot_limit'], 'joint_r'
    model.problem.setObjective(model.problem.objective + pulp.lpSum(v[0]*y for (_,v),y in zip(options,selectors)))
    events = []
    with use_backend(BackendConfig(name='cplex_py', threads=1, seed=11, deadline=started+seconds), events):
        model.problem.solve(make_solver(role='integer_guided'))
    info = model.problem.backend_result
    column = None
    combined = None
    if info['has_incumbent']:
        stations = [dict(line=line['id'], station=s,
            assignments=[[i,m] for (lid,i,ss,m),v in model.x.items() if ss==s and v.value()>.5])
            for s in range(1,len(line['stations'])+1)]
        column = validate_column(line, stations)
        chosen = next(i for i,y in enumerate(selectors) if y.value()>.5)
        records = list(column['stations'])
        for lid,index in options[chosen][1][1]:
            records += pool[lid][index]['stations']
        combined = verify_integer_assignments(data, records, expected=info['objective'])
        check_witness(data, combined, info['objective'])
    return column, dict(line=line['id'], states=len(states), solver=info, column=column,
                        combined_witness=combined, seconds=time.perf_counter()-started)


def run(data, method, seconds=28, progress=None):
    started = time.perf_counter()
    deadline = started + seconds
    events = []
    cfg = BackendConfig(name='cplex_py', threads=1, seed=11, deadline=deadline)
    engine = anchor.AnchorRepair(data, cfg, events, False)
    engine.mode = 'bound_warm'
    recoveries = []
    trace = []

    def notify(kind, lb, ub):
        event = dict(seconds=time.perf_counter()-started, kind=kind, lb=lb, ub=ub)
        trace.append(event)
        if progress:
            progress(event)

    def hook(original_data, pool, result, accept):
        if time.perf_counter() > deadline-.35:
            return
        recovered = exact_pool_dp(original_data, pool)
        recoveries.append(dict(seconds=time.perf_counter()-started, objective=recovered['objective']))
        accept(recovered['witness'])

    # Apply the existing audited CG controller, adding a callback after a new column.
    source = inspect.getsource(anchor.core)
    insertion = '''    edits.append(('        pool[l].append(column)', '        pool[l].append(column)\\n        if all(pool.values()): integer_hook(data,pool,result,accept)'))
'''
    source = source.replace('    for old,new in edits:', insertion+'    for old,new in edits:')
    namespace = vars(anchor).copy()
    exec(source, namespace)
    controller = namespace['core'](engine) if method != 'cg' else anchor.core(engine)
    controller.integer_hook = hook
    cg_seconds = max(.01, seconds-.6)
    if method in ('dp70', 'joint'):
        cg_seconds *= .7
    try:
        result = controller.run(data, time_limit=cg_seconds, pricing='warm', init_seconds=.5,
            quota=False, price_override=engine.solve,
            progress=lambda kind,lb,ub,details: notify(kind,lb,ub))
    finally:
        engine.close()
    result.update(rfs_mode='bound_warm',rfs_records=engine.records,
        rfs_cache={k:v.export() for k,v in engine.caches.items()},rfs_native_events=events,
        proof_repairs=engine.repairs,proof_anchors=engine.anchors,anchor_repair_enabled=False)
    base = copy.deepcopy(result)
    pool = copy.deepcopy(result['pool'])
    lb, ub = result['lower_bound'], result['upper_bound']
    witness = result['witness']

    def recover(kind):
        nonlocal lb,witness
        recovered = exact_pool_dp(data,pool)
        if recovered['objective'] is not None and (lb is None or recovered['objective']>lb+1e-7):
            lb,witness = recovered['objective'],recovered['witness']
        notify(kind,lb,ub)

    if method != 'cg':
        recover('final_pool_dp')
    calls = []
    if method == 'joint':
        # Optimistic whole-line profit bound plus achievable other-line value.
        ranked = []
        for line in data['lines']:
            states = resource_states(data,pool,line['id'])
            potential = -math.inf
            for h in range(len(line['stations'])+1):
                for r in range(len(line['stations'])+1):
                    value = engine.caches[line['id']].bound((h,r))
                    for (oh,orr),(other,_) in states.items():
                        if h+oh<=data['human_limit'] and r+orr<=data['robot_limit']:
                            potential=max(potential,value+other)
            ranked.append((potential,line['id'],line))
        order=sorted(ranked,key=lambda item:(-item[0],item[1]))
        for index,(potential,_,line) in enumerate(order):
            remaining=deadline-time.perf_counter()-.35
            if remaining<.2 or lb is not None and potential<=lb+1e-6:
                continue
            quota=remaining/(len(order)-index)
            try:
                column,cert=joint_solve(data,line,pool,quota)
            except TimeoutError:
                break
            cert['before_lb']=lb
            if column is not None and column_key(column) not in {column_key(c) for c in pool[line['id']]}:
                pool[line['id']].append(column)
            recover('integer_guided_recovery')
            cert['after_lb']=lb
            calls.append(cert)
    if witness:
        check_witness(data,witness,lb)
    if lb is not None and ub is not None:
        assert lb<=ub+1e-5
    return dict(method=method,base=base,pool=pool,lb=lb,ub=ub,witness=witness,
        gap_percent=None if lb is None or ub is None else 100*max(0,ub-lb)/max(1,abs(lb)),
        proven=lb is not None and ub is not None and ub-lb<=1e-5,
        dp_recoveries=recoveries,joint_calls=calls,trace=trace,seconds=time.perf_counter()-started)
