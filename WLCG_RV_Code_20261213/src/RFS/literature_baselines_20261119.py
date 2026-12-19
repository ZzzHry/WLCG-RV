"""Explicitly adapted GA-MIP and WOA-MIP baselines, not paper reproductions.

The GA-MIP architecture is motivated by 10.1016/j.jii.2026.101156.
WOA follows the three original operators in 10.1016/j.advengsoft.2016.01.008.
All problem-specific encoding, decoder constraints and settings are ours.
"""
from __future__ import annotations
import heapq
import importlib
import math
import time

import bootstrap
import numpy as np
from line_cg import compact, verify_integer_assignments
from solver_backend import load_cplex
from validate import check_witness


class SequenceDecoder:
    """Persistent original MILP plus a candidate total order on each line.

For a selected task i, q_rank equals its workstation index S_i. The q
variables are nondecreasing. Unselected tasks leave q free in [0,K]. Thus
selection, modes, fatigue, station costs and global resources remain optimized
by CPLEX. The extra total order restricts the original feasible set only.
"""
    def __init__(self, data, seed=11):
        self.data = data
        self.model = compact.build_model(data)
        self.cplex = load_cplex()
        api = importlib.import_module('pulp.apis.cplex_api')
        if hasattr(api.CPLEX_PY, 'err'):
            api = importlib.reload(api)
        self.adapter = api.CPLEX_PY(msg=False, threads=1)
        self.adapter.buildSolverModel(self.model.problem)
        self.native = self.adapter.solverModel
        for setter in [self.native.set_results_stream, self.native.set_log_stream,
                       self.native.set_warning_stream, self.native.set_error_stream]:
            setter(None)
        p = self.native.parameters
        p.threads.set(1)
        p.parallel.set(1)
        p.randomseed.set(seed)
        p.mip.tolerances.mipgap.set(0.)
        p.mip.tolerances.absmipgap.set(0.)
        p.mip.tolerances.integrality.set(1e-7)
        p.simplex.tolerances.feasibility.set(1e-8)
        p.simplex.tolerances.optimality.set(1e-8)
        self.variables = {v.name: v for v in self.model.problem.variables()}
        self.indices = {name: index for index, name in enumerate(self.native.variables.get_names())}
        self.dimension = sum(len(line['tasks']) for line in data['lines'])
        self.parts = []
        offset = 0
        for li, line in enumerate(data['lines']):
            n = len(line['tasks'])
            names = [f'seq_q_{li}_{r}' for r in range(n)]
            self.native.variables.add(names=names, lb=[0.]*n, ub=[len(line['stations'])]*n)
            qs = self.native.variables.get_indices(names)
            self.parts.append((line, slice(offset, offset+n), qs))
            offset += n
        self.sequence_rows = []

    def order(self, line, keys):
        ids = [task['id'] for task in line['tasks']]
        scores = dict(zip(ids, keys))
        indegree = dict.fromkeys(ids, 0)
        successors = {i: [] for i in ids}
        for i, j in line.get('precedence', []):
            indegree[j] += 1
            successors[i].append(j)
        ready = [(scores[i], i) for i in ids if not indegree[i]]
        heapq.heapify(ready)
        order = []
        while ready:
            _, i = heapq.heappop(ready)
            order.append(i)
            for j in successors[i]:
                indegree[j] -= 1
                if not indegree[j]:
                    heapq.heappush(ready, (scores[j], j))
        assert len(order) == len(ids)
        return order

    def set_sequence(self, genome):
        if self.sequence_rows:
            self.native.linear_constraints.delete(self.sequence_rows)
        self.sequence_rows = []
        if genome is None:
            return None
        rows, senses, rhs, names, orders = [], [], [], [], []
        for li, (line, segment, qs) in enumerate(self.parts):
            lid = line['id']
            order = self.order(line, genome[segment])
            orders.append(order)
            K = len(line['stations'])
            for rank, i in enumerate(order):
                xs = [(self.indices[v.name], s) for (l, task, s, mode), v in self.model.x.items()
                      if l == lid and task == i]
                inds, vals = zip(*xs)
                q = qs[rank]
                y = self.indices[self.model.y[lid, i].name]
                rows += [self.cplex.SparsePair(list(inds)+[q], list(vals)+[-1.]),
                         self.cplex.SparsePair([q]+list(inds)+[y], [1.]+[-v for v in vals]+[K])]
                senses += ['L', 'L']
                rhs += [0., K]
                names += [f'seq_lower_{li}_{rank}', f'seq_upper_{li}_{rank}']
                if rank:
                    rows.append(self.cplex.SparsePair([qs[rank-1], q], [1., -1.]))
                    senses.append('L'); rhs.append(0.); names.append(f'seq_order_{li}_{rank}')
        self.native.linear_constraints.add(lin_expr=rows, senses=senses, rhs=rhs, names=names)
        self.sequence_rows = names
        return orders

    def solve(self, seconds, orders=None):
        if seconds <= .01:
            return None, {'status': 'no_budget'}
        self.native.parameters.timelimit.set(seconds)
        begin = time.perf_counter()
        self.native.solve()
        solution = self.native.solution
        info = dict(native_status=solution.get_status(), status=solution.get_status_string(),
                    native_seconds=time.perf_counter()-begin,
                    has_incumbent=bool(solution.is_primal_feasible()))
        witness = None
        if info['has_incumbent']:
            values = solution.get_values()
            records = []
            for line in self.data['lines']:
                for station in range(1, len(line['stations'])+1):
                    records.append(dict(line=line['id'], station=station,
                        assignments=[[i, m] for (l, i, s, m), v in self.model.x.items()
                                     if l == line['id'] and s == station and values[self.indices[v.name]] > .5]))
            objective = solution.get_objective_value() + float(self.model.problem.objective.constant)
            witness = verify_integer_assignments(self.data, records, expected=objective)
            check_witness(self.data, witness, objective)
            if orders is not None:
                for line, order in zip(self.data['lines'], orders):
                    stations = {i: s['station'] for s in witness['stations'] if s['line'] == line['id']
                                for i, _ in s['assignments']}
                    selected = [stations[i] for i in order if i in stations]
                    assert selected == sorted(selected), (line['id'], selected)
            info['objective'] = objective
        return witness, info

    def close(self):
        self.native.end()


def run(data, method, seconds=28., seed=17, population=6, decode_seconds=1.5,
        progress=None):
    """GA or WOA random keys -> precedence-safe orders -> persistent MILP.

Both algorithms receive an unrestricted 4-second initialization charged to
their own allowance; it is also retained as a fallback incumbent. No CG pool,
oracle solution, preflight witness or post-budget polishing is supplied.
"""
    assert method in ('ga_mip_adapt', 'woa_mip_adapt')
    started = time.perf_counter()
    deadline = started+seconds
    rng = np.random.default_rng(seed)
    decoder = SequenceDecoder(data)
    best, trace, calls = None, [], []
    evaluations = 0
    generations = 0

    def accept(witness, kind):
        nonlocal best
        if witness is not None and (best is None or witness['objective'] > best['objective']+1e-7):
            best = witness
            event = dict(seconds=time.perf_counter()-started, lb=best['objective'], kind=kind)
            trace.append(event)
            if progress:
                progress(event)

    try:
        initial, info = decoder.solve(max(.01, min(4., deadline-time.perf_counter()-.35)))
        info.update(kind='unrestricted_initialization',seconds=time.perf_counter()-started)
        calls.append(info)
        accept(initial, 'unrestricted_initialization')
        positions = rng.uniform(0., 1., (population, decoder.dimension))
        # One deterministic precedence-compatible starting order; others random.
        if initial is None:
            positions[0] = np.linspace(0., 1., decoder.dimension)
        else:
            offset = 0
            for line in data['lines']:
                stations = {i: s['station'] for s in initial['stations'] if s['line'] == line['id']
                            for i, _ in s['assignments']}
                for j, task in enumerate(line['tasks']):
                    positions[0, offset+j] = stations.get(task['id'], len(line['stations'])+1)/(len(line['stations'])+2)
                offset += len(line['tasks'])
        fitness = np.full(population, -math.inf)
        cache = {}

        def evaluate(keys):
            nonlocal evaluations
            if time.perf_counter() >= deadline-.45:
                return None
            signature = tuple(tuple(decoder.order(line, keys[segment])) for line, segment, _ in decoder.parts)
            if signature in cache:
                return cache[signature]
            orders = decoder.set_sequence(keys)
            remaining = deadline-time.perf_counter()-.35
            if remaining < .1:
                return None
            witness, info = decoder.solve(min(decode_seconds, remaining)*.98, orders)
            evaluations += 1
            info.update(kind='sequence_decoder', evaluation=evaluations,
                        seconds=time.perf_counter()-started, orders=orders)
            calls.append(info)
            accept(witness, 'sequence_decoder')
            value = -math.inf if witness is None else witness['objective']
            cache[signature] = value
            return value

        for index in range(population):
            value = evaluate(positions[index])
            if value is None:
                break
            fitness[index] = value
        while time.perf_counter() < deadline-.45:
            generations += 1
            old_positions, old_fitness = positions.copy(), fitness.copy()
            leader_index = int(np.argmax(old_fitness))
            leader = old_positions[leader_index].copy()
            completed = 0
            for index in range(population):
                if method == 'ga_mip_adapt':
                    def tournament():
                        candidates = rng.choice(population, 3, replace=False)
                        return old_positions[max(candidates, key=lambda i: old_fitness[i])]
                    child = tournament().copy()
                    if rng.random() < .9:
                        donor = tournament()
                        a, b = sorted(rng.choice(decoder.dimension+1, 2, replace=False))
                        child[a:b] = donor[a:b]
                    mutate = rng.random(decoder.dimension) < max(.03, 1./decoder.dimension)
                    child[mutate] = rng.random(np.count_nonzero(mutate))
                else:
                    # Original WOA encircling/search/spiral equations. Time,
                    # rather than unknown iteration count, schedules a:2 -> 0.
                    fraction = min(1., max(0., (time.perf_counter()-started)/seconds))
                    a = 2.*(1.-fraction)
                    A = 2.*a*rng.random()-a
                    C = 2.*rng.random()
                    if rng.random() < .5:
                        target = leader if abs(A) < 1. else old_positions[rng.integers(population)]
                        child = target-A*np.abs(C*target-old_positions[index])
                    else:
                        ell = rng.uniform(-1.-fraction, 1.)
                        child = np.abs(leader-old_positions[index])*math.exp(ell)*math.cos(2.*math.pi*ell)+leader
                    child = np.clip(child, 0., 1.)
                value = evaluate(child)
                if value is None:
                    break
                completed += 1
                if method == 'woa_mip_adapt' or value >= fitness[index]:
                    positions[index], fitness[index] = child, value
            # Retain an elite in both populations. Global incumbent is retained
            # independently of feasibility of a particular total-order genome.
            worst = int(np.argmin(fitness))
            if old_fitness[leader_index] > fitness[worst]:
                positions[worst], fitness[worst] = leader, old_fitness[leader_index]
            if not completed:
                break
    finally:
        decoder.close()
    return dict(method=method, algorithm_seed=seed, lb=None if best is None else best['objective'],
                witness=best, trace=trace, calls=calls, evaluations=evaluations,
                generations=generations, seconds=time.perf_counter()-started,
                reproduction='architecture/operator adaptation; not a reproduction of a 2025/2026 paper')
