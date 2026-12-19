"""Public ALNS and DEAP drivers operating on verified whole assignment plans."""
from dataclasses import dataclass
import random
import time

import numpy as np
from literature_baselines_20261119 import SequenceDecoder


@dataclass
class Plan:
    witness: dict

    def objective(self):
        # The ALNS package minimizes.
        return -self.witness["objective"]

    def assignments(self):
        return {(s["line"], task): (s["station"], mode)
                for s in self.witness["stations"] for task, mode in s["assignments"]}


class Repair:
    """Fix every assignment outside the free tasks, including unselected tasks."""

    def __init__(self, data, deadline, origin):
        self.model = SequenceDecoder(data, seed=11)
        self.native = self.model.native
        self.deadline = deadline
        self.origin = origin
        self.lines = {line["id"]: [(line["id"], t["id"]) for t in line["tasks"]]
                      for line in data["lines"]}
        self.x = [(self.model.indices[var.name], (line, task), (station, mode))
                  for (line, task, station, mode), var in self.model.model.x.items()]
        self.calls = []
        self.trace = []
        self.best = None

    def observe(self, plan, kind):
        if self.best is None or plan.objective() < self.best.objective() - 1e-7:
            self.best = plan
            self.trace.append(dict(seconds=time.perf_counter() - self.origin,
                                   profit=-plan.objective(), kind=kind))

    def initial(self):
        while self.deadline-time.perf_counter() > .3:
            witness, info = self.model.solve(min(4., self.deadline-time.perf_counter()-.15))
            self.calls.append(dict(kind="unrestricted_init", **info))
            if witness is not None:
                plan = Plan(witness)
                self.observe(plan, "unrestricted_init")
                return plan
            if info.get("native_status") == 103:  # proved integer infeasible
                break
        return None

    def free(self, kind, rng):
        names = list(self.lines)
        if kind == "one_line":
            return set(self.lines[rng.choice(names)])
        if kind == "line_pair":
            names = rng.choice(names, size=2, replace=False)
            fraction = .55
        else:
            fraction = .25
        released = set()
        for name in names:
            tasks = self.lines[name]
            indices = rng.choice(len(tasks), max(1, round(fraction*len(tasks))), replace=False)
            released.update(tasks[int(i)] for i in indices)
        return released

    def solve(self, parent, free, kind, quota):
        if time.perf_counter() >= self.deadline - .2:
            return parent
        chosen = parent.assignments()
        lows, highs, start = [], [], []
        for index, task, assignment in self.x:
            selected = int(chosen.get(task) == assignment)
            start.append(selected)
            lows.append((index, 0 if task in free else selected))
            highs.append((index, 1 if task in free else selected))
        self.native.variables.set_lower_bounds(lows)
        self.native.variables.set_upper_bounds(highs)
        starts = self.native.MIP_starts
        if starts.get_num():
            starts.delete()
        starts.add(self.model.cplex.SparsePair(ind=[i for i, _, _ in self.x], val=start),
                   starts.effort_level.solve_fixed)
        available = min(quota, self.deadline - time.perf_counter() - .15)
        if available <= .02:
            return parent
        witness, info = self.model.solve(available)
        candidate = Plan(witness) if witness is not None else parent
        assigned = candidate.assignments()
        if any(assigned.get(t) != chosen.get(t) for tasks in self.lines.values()
               for t in tasks if t not in free):
            raise RuntimeError("Repair changed a fixed task")
        self.calls.append(dict(kind=kind, free_tasks=len(free), parent=-parent.objective(),
                               time_limit=available, **info))
        self.observe(candidate, kind)
        return candidate if candidate.objective() <= parent.objective()+1e-8 else parent


NEIGHBOURHOODS = ("one_line", "line_pair", "all_lines")


def run_alns(repair, initial, rng):
    from alns import ALNS
    from alns.accept import HillClimbing
    from alns.select import RouletteWheel

    engine = ALNS(rng)

    def destroy_operator(kind):
        def destroy(state, rng):
            return state, repair.free(kind, rng), kind
        return destroy

    def rebuild(destroyed, rng):
        state, free, kind = destroyed
        return repair.solve(state, free, kind, 1.)

    for kind in NEIGHBOURHOODS:
        engine.add_destroy_operator(destroy_operator(kind), name=kind)
    engine.add_repair_operator(rebuild)
    selection = RouletteWheel([5, 3, 1, 0], .8, len(NEIGHBOURHOODS), 1)
    result = engine.iterate(initial, selection, HillClimbing(),
                            lambda *_: time.perf_counter() >= repair.deadline-.2)
    assert abs(result.best_state.objective()-repair.best.objective()) < 1e-6
    return dict(operator_outcomes={k: list(map(int, v)) for k, v in
                                  result.statistics.destroy_operator_counts.items()})


def run_ea(repair, initial, rng):
    from deap import algorithms, base, creator, tools

    creator.create("Fig8Fitness", base.Fitness, weights=(1.,))
    creator.create("Fig8Individual", list, fitness=creator.Fig8Fitness)
    toolbox = base.Toolbox()
    toolbox.register("evaluate", lambda child: (-child[0].objective(),))
    # Immutable plans can be shared. Each child gets a new container and fitness.
    def clone(ind):
        child = creator.Fig8Individual(ind)
        child.fitness.values = ind.fitness.values
        return child

    def mutate(child, kind=None):
        kind = kind or str(rng.choice(NEIGHBOURHOODS))
        child[0] = repair.solve(child[0], repair.free(kind, rng), "mutation_"+kind, 1.)
        return child,

    def mate(left, right):
        first, second = sorted([left[0], right[0]], key=lambda p: p.objective())
        a, b = first.assignments(), second.assignments()
        free = {t for t in a.keys() | b.keys() if a.get(t) != b.get(t)}
        # Solve over the disagreement set, retaining decisions shared by both parents.
        if free:
            left[0] = repair.solve(first, free, "agreement_crossover", 1.)
        else:
            left[0] = repair.solve(first, repair.free("line_pair", rng), "identical_parents_mutation", 1.)
        return left, right

    def survivors(individuals, count):
        ranked = tools.selBest(individuals, len(individuals))
        distinct, duplicates, seen = [], [], set()
        for child in ranked:
            key = frozenset(child[0].assignments().items())
            if key in seen:
                duplicates.append(child)
            else:
                distinct.append(child)
                seen.add(key)
        return (distinct + duplicates)[:count]

    toolbox.register("clone", clone)
    toolbox.register("mutate", mutate)
    toolbox.register("mate", mate)
    toolbox.register("select", survivors)
    population = [creator.Fig8Individual([initial]) for _ in range(4)]
    for child, kind in zip(population[1:], NEIGHBOURHOODS):
        child[0] = repair.solve(initial, repair.free(kind, rng), "population_"+kind, 1.)
    population_best = -repair.best.objective()
    generations = 0
    while time.perf_counter() < repair.deadline-.2:
        population, _ = algorithms.eaMuPlusLambda(
            population, toolbox, mu=4, lambda_=2, cxpb=.45, mutpb=.55, ngen=1, verbose=False)
        generations += 1
    assert abs(min(p[0].objective() for p in population)-repair.best.objective()) < 1e-6
    return dict(generations=generations, population_initial_best=population_best)


def run(data, method, seed, deadline, origin):
    rng = np.random.default_rng(seed)
    random.seed(seed)  # DEAP uses the standard-library RNG for varOr and parent draws.
    if method == "alns":
        import alns
    else:
        from deap import algorithms
    repair = Repair(data, deadline, origin)
    try:
        initial = repair.initial()
        details = {}
        if initial is not None:
            routine = run_alns if method == "alns" else run_ea
            details = routine(repair, initial, rng)
        return dict(initial=initial.witness if initial else None,
                    witness=repair.best.witness if repair.best else None,
                    trace=repair.trace, calls=repair.calls, details=details)
    finally:
        repair.native.end()
