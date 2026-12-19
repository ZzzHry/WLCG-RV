"""Targeted proof refresh at saved dual anchors; no change to original sources."""
import copy,importlib.util,time
from bootstrap import ROOT
from line_cg import BackendConfig
from rfs_pricing import HybridPricing,upper,finite

class AnchorRepair(HybridPricing):
    def __init__(self,data,cfg,events,enabled=True):
        super().__init__(data,cfg,events,'hybrid');self.lines={l['id']:l for l in data['lines']}
        self.anchors=[];self.repairs=[];self.attempted=set();self.enabled=enabled
    def observe(self,record):
        if record['phase']==2:
            self.anchors.append(dict(iteration=record['iteration'],duals=copy.deepcopy(record['rmp']['duals']),
                dual_objective=record['rmp']['dual_objective'],bounds={c['line']:upper(c) for c in record['pricing']}))
    def evaluate(self,anchor):
        d=anchor['duals'];components={};lower={}
        for lid,cache in self.caches.items():
            args=d['human'],d['robot'],d['convexity'][lid]
            components[lid]=min(anchor['bounds'][lid],cache.envelope(*args)[0])
            c=cache.best(*args)
            assert c is not None
            lower[lid]=c['profit']-args[0]*c['human']-args[1]*c['robot']-args[2]
        ub=anchor['dual_objective']+sum(max(0,b) for b in components.values())
        floor=anchor['dual_objective']+sum(max(0,b) for b in lower.values())
        return ub,floor,components,lower
    def refresh(self,result,iteration,deadline,policy,notify):
        if not self.enabled or result['lower_bound'] is None:return
        started=time.perf_counter();lb=result['lower_bound'];candidates=[]
        for a in self.anchors:
            u,f,bs,ls=self.evaluate(a)
            if f<=lb+policy.allowance(lb):candidates.append((u,a['iteration'],a,f,bs,ls))
        if not candidates:return
        u,_,a,f,bs,ls=min(candidates,key=lambda x:(x[0],x[1]))
        event=dict(at_iteration=iteration,anchor_iteration=a['iteration'],lb=lb,before_upper=u,
                   witness_floor=f,before_components=bs,lower_components=ls,certificate=None,selected_line=None)
        # First exploit newly accumulated facts at old prices, without a solve.
        if u>lb+policy.allowance(lb):
            eligible=[lid for lid in bs if (a['iteration'],lid) not in self.attempted
                      and max(0,bs[lid])-max(0,ls[lid])>policy.reduced_cost_epsilon]
            if not eligible or deadline-time.perf_counter()<.05:return
            lid=min(eligible,key=lambda k:(-(max(0,bs[k])-max(0,ls[k])),k))
            cap=min(10.,.5*max(0,deadline-time.perf_counter()))
            self.attempted.add((a['iteration'],lid));d=a['duals']
            _,cert=self.solve(self.lines[lid],phase=2,human_price=d['human'],robot_price=d['robot'],
                sigma=d['convexity'][lid],policy=policy,time_limit=cap,purpose='anchor_proof_refresh')
            event.update(selected_line=lid,certificate=cert,quota_seconds=cap)
        after,_,post,_=self.evaluate(a)
        event.update(after_upper=after,after_components=post,total_seconds=time.perf_counter()-started)
        self.repairs.append(event)
        result['upper_bound']=min(result['upper_bound'],after) if result['upper_bound'] is not None else after
        notify('anchor_proof_refresh')

def core(engine):
    p=ROOT/'sub/stage9/cg_balanced.py';source=p.read_text(encoding='utf-8')
    edits=[
      ('if not record["complete_exact_pricing"]:', 'record["complete_bound_pricing"] = all(pricing_upper(c) is not None for c in record["pricing"]) and len(record["pricing"]) == len(data["lines"])\n                        if not record["complete_bound_pricing"]:'),
      ('rho = [c["reduced_cost"] for c in record["pricing"]]','rho = [pricing_upper(c) for c in record["pricing"]]'),
      ('if not record["added"]:\n                            result.update(status="numerical_uncertain", termination_reason="positive_rc_without_new_column")\n                            break',
       'if not record["added"]:\n                            result.update(status="pricing_unresolved", termination_reason="positive_upper_retry_until_budget")\n                            continue'),
      ('notify("complete_pricing_bound")','observe_anchor(record)\n                        notify("complete_pricing_bound")'),
      ('                            recover()\n                            if closed():',
       '                            recover()\n                            if not closed():\n                                refresh_anchor(result,iteration,deadline,policy,notify)\n                            if closed():')]
    for old,new in edits:assert source.count(old)==1,(old,source.count(old));source=source.replace(old,new)
    m=importlib.util.module_from_spec(importlib.util.spec_from_file_location('rfs_anchor_core',p))
    exec(compile(source,str(p),'exec'),m.__dict__)
    m.pricing_upper=upper;m.observe_anchor=engine.observe;m.refresh_anchor=engine.refresh
    return m

def run(data,*,time_limit=60,enabled=True,mode='hybrid',progress=None):
    start=time.perf_counter();events=[];cfg=BackendConfig(name='cplex_py',threads=1,seed=11,deadline=start+time_limit)
    engine=AnchorRepair(data,cfg,events,enabled);engine.mode=mode
    try:r=core(engine).run(data,time_limit=max(.001,time_limit-(time.perf_counter()-start)),pricing='warm',init_seconds=.5,
                           quota=False,price_override=engine.solve,progress=progress)
    finally:engine.close()
    r.update(rfs_mode=mode,rfs_records=engine.records,rfs_cache={k:v.export() for k,v in engine.caches.items()},
        rfs_native_events=events,proof_repairs=engine.repairs,proof_anchors=engine.anchors,anchor_repair_enabled=enabled)
    return r
