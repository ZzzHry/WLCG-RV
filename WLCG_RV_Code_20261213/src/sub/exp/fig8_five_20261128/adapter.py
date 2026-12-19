"""Three additional 2026 search kernels using the frozen shared MIP decoder."""
import importlib.util
from pathlib import Path
import random
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = HERE.parent/"fig8_2026_papers_20261128"


def load(path,name):
    spec = importlib.util.spec_from_file_location(name,path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


previous = load(PREVIOUS/"adapter.py","frozen_decoder_adapter")


def solve(data,method,seed,deadline,origin):
    random.seed(seed)
    np.random.seed(seed)
    decoder = previous.Decoder(data,deadline,origin,population=10)
    if decoder.anchor is None:
        decoder.repair.native.end()
        return dict(witness=None,trace=[],initial=None,calls=decoder.repair.calls)
    # All original station costs are nonnegative. Ignoring them and discarding
    # negative task margins gives a safe profit upper bound.
    upper = 1+sum(max(0,task["value"]-min(mode["cost"] for mode in task["modes"].values()))
                  for line in data["lines"] for task in line["tasks"])
    assert all(min(s.values()) >= 0 for line in data["lines"] for s in line["stations"])
    started = time.perf_counter()
    phase_trace = []

    def progress():
        value = float(np.clip((time.perf_counter()-started)/(deadline-1-started),0.,1.))
        if not phase_trace or int(value*10)>int(phase_trace[-1]*10):
            phase_trace.append(value)
        return value

    def objective(vector):
        cost = upper+decoder.evaluate(vector)
        assert np.isfinite(cost) and cost > 0
        return cost

    try:
        if method=="eooa":
            kernel = load(HERE/"sources/Enhanced-Osprey-Optimization-Algorithm-EOOA-Python-code/EOOA_timed.py","eooa_kernel")
            kernel.progress = progress
            kernel.EOOA(10,100000,0.,1.,4*decoder.N,objective)
        else:
            from kernels import ardo,zoa
            if method=="ardo":
                ardo(10,100000,0.,1.,4*decoder.N,objective,progress)
            elif method=="zoa":
                zoa(10,10000000,0.,1.,4*decoder.N,objective,progress)
            else:
                raise ValueError(method)
    except previous.Deadline:
        pass
    finally:
        decoder.repair.native.end()
    return dict(witness=decoder.repair.best.witness,initial=decoder.anchor.witness,
                population_profit=decoder.population_profit,trace=decoder.repair.trace,
                evaluations=decoder.evaluations,requests=decoder.requests,
                masks_improving_anchor=sum(v>decoder.anchor.witness["objective"]+1e-6
                                           for v in decoder.cache.values()),
                calls=decoder.repair.calls,activity=decoder.activity,
                positive_cost_shift=upper,phase_trace=phase_trace)
