"""Isolated CG variant: use proven pricing upper bounds without fake optimal flags."""
import importlib.util,time,math
from dataclasses import asdict
from bootstrap import ROOT
from line_cg import BackendConfig
from rfs_pricing import HybridPricing,upper

def core():
    p=ROOT/'sub/stage9/cg_balanced.py';source=p.read_text(encoding='utf-8')
    edits=[
      ('if not record["complete_exact_pricing"]:', 'record["complete_bound_pricing"] = all(pricing_upper(c) is not None for c in record["pricing"]) and len(record["pricing"]) == len(data["lines"])\n                        if not record["complete_bound_pricing"]:'),
      ('rho = [c["reduced_cost"] for c in record["pricing"]]','rho = [pricing_upper(c) for c in record["pricing"]]'),
      ('result.update(status="numerical_uncertain", termination_reason="positive_rc_without_new_column")','result.update(status="pricing_unresolved", termination_reason="positive_upper_without_new_column")'),
    ]
    for old,new in edits:
        assert source.count(old)==1,(old,source.count(old));source=source.replace(old,new)
    spec=importlib.util.spec_from_file_location('rfs_cg_core',p);m=importlib.util.module_from_spec(spec)
    exec(compile(source,str(p),'exec'),m.__dict__);m.pricing_upper=upper
    return m

def run(data,mode='hybrid',time_limit=30,progress=None,log_dir=None):
    started=time.perf_counter();events=[]
    cfg=BackendConfig(name='cplex_py',deadline=started+time_limit,threads=1,seed=11,log_dir=str(log_dir) if log_dir else None)
    engine=HybridPricing(data,cfg,events,mode)
    try:
        r=core().run(data,time_limit=max(.001,time_limit-(time.perf_counter()-started)),pricing='warm',init_seconds=.5,quota=False,
                     progress=progress,log_dir=log_dir,price_override=engine.solve)
    finally:engine.close()
    r.update(rfs_mode=mode,rfs_records=engine.records,rfs_cache={k:v.export() for k,v in engine.caches.items()},
             rfs_native_events=events,rfs_wall_seconds=time.perf_counter()-started)
    return r
