"""Author search kernels with a common fixed-anchor original-model MIP decoder."""
import importlib.util
import json
from pathlib import Path
import random
import sys
import time
import types

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT/"RFS"), str(HERE.parent/"fig8_open_20261128")]
import bootstrap
from search import Repair


class Deadline(Exception):
    pass


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


class Decoder:
    def __init__(self, data, deadline, origin, population=10):
        self.repair = Repair(data, deadline, origin)
        self.anchor = self.repair.initial()
        self.tasks = [t for tasks in self.repair.lines.values() for t in tasks]
        self.population = population
        self.N = len(self.tasks)
        self.cache = {}
        self.evaluations = 0
        self.requests = 0
        self.population_profit = None
        self.activity = []

    def evaluate(self, vector):
        if time.perf_counter() >= self.repair.deadline-1.:
            raise Deadline()
        self.requests += 1
        vector = np.asarray(vector)
        assert vector.shape == (4*self.N,) and np.isfinite(vector).all()
        scores = vector.reshape(4, self.N).mean(axis=0)
        free = frozenset(self.tasks[i] for i in range(self.N) if scores[i]<.5)
        if free not in self.cache:
            plan = self.repair.solve(self.anchor, free, "mask_repair", .75)
            self.cache[free] = -plan.objective()
            self.evaluations += 1
        value = self.cache[free]
        self.activity.append(dict(request=self.requests, unique_masks=self.evaluations,
                                  free_tasks=len(free), profit=value,
                                  seconds=time.perf_counter()-self.repair.origin))
        if self.requests == self.population:
            self.population_profit = self.repair.best.witness["objective"]
        return -value

    def discrete(self, sol, _, return_details=False):
        ids = list(range(self.N))
        rank = {t:i/max(1,self.N-1) for i,t in enumerate(sol["job_sequence_base"])}
        vector = [rank[i] for i in ids]
        vector += [sol["room_assignment"][i][op]/7 for op in (1,2,3) for i in ids]
        value = self.evaluate(vector)
        return (value, value, None) if return_details else value


def solve(data, method, seed, deadline, origin):
    random.seed(seed)
    np.random.seed(seed)
    d = Decoder(data, deadline, origin)
    if d.anchor is None:
        d.repair.native.end()
        return dict(witness=None, trace=[], initial=None, calls=d.repair.calls)
    try:
        if method == "soa":
            kernel = module(HERE/"sources/SOA/kernel_safe.py", "soa_kernel")
            kernel.SOA(d, 0., 1., 4*d.N, d.population, 100000, "profit_model")
        elif method == "dmshoa":
            cfg = types.ModuleType("config.config")
            for key,value in dict(MSHOA_POP_SIZE=d.population, MAX_ITERATIONS_MSHOA=100000,
                                  MSHOA_LOWER_BOUND=-5., MSHOA_UPPER_BOUND=5.,
                                  MSHOA_K=.3, APRS=list(range(8)), ORS=list(range(8)),
                                  ARRS=list(range(8)), VERBOSE_MODE=False).items():
                setattr(cfg,key,value)
            scheduler = types.ModuleType("simulation.scheduler")
            scheduler.calculate_schedule_fitness = d.discrete
            sys.modules["config.config"] = cfg
            sys.modules["simulation.scheduler"] = scheduler
            kernel = module(HERE/"sources/Surgical-Scheduling-GA-dPSO-SBOA-dMSHOA/algorithms/dmshoa.py","dmshoa_kernel")
            kernel.run({},list(range(d.N)),seed)
        else:
            raise ValueError(method)
    except Deadline:
        pass
    finally:
        d.repair.native.end()
    return dict(witness=d.repair.best.witness, initial=d.anchor.witness,
                population_profit=d.population_profit, trace=d.repair.trace,
                evaluations=d.evaluations, requests=d.requests,
                masks_improving_anchor=sum(v>d.anchor.witness["objective"]+1e-6 for v in d.cache.values()),
                calls=d.repair.calls, activity=d.activity)
