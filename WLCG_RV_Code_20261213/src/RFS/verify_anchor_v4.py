"""Chronological proof refresh replay, plus existing independent master audit."""
import importlib.util
from pathlib import Path
from validate import close
from rfs_pricing import upper

def replay(data,result,event,caches,native):
    anchor=next(h for h in result['history'] if h['iteration']==event['anchor_iteration'])
    assert anchor['phase']==2 and anchor['iteration']<event['at_iteration']
    assert anchor.get('complete_bound_pricing')
    d=anchor['rmp']['duals'];base=anchor['rmp']['dual_objective']
    original={c['line']:upper(c) for c in anchor['pricing']}
    assert set(original)==set(caches) and all(v is not None for v in original.values())
    def evaluate():
        components={};lower={}
        for lid,cache in caches.items():
            ph,pr,s=d['human'],d['robot'],d['convexity'][lid]
            components[lid]=min(original[lid],cache.envelope(ph,pr,s)[0])
            c=cache.best(ph,pr,s);assert c is not None
            lower[lid]=c['profit']-ph*c['human']-pr*c['robot']-s
        return base+sum(max(0,b) for b in components.values()),base+sum(max(0,b) for b in lower.values()),components,lower
    u,f,bs,ls=evaluate();close(u,event['before_upper']);close(f,event['witness_floor'])
    allowance=max(result['policy']['global_absolute_tolerance'],result['policy']['global_relative_tolerance']*max(1,abs(event['lb'])))
    assert f<=event['lb']+allowance+1e-8
    for lid in bs:close(bs[lid],event['before_components'][lid]);close(ls[lid],event['lower_components'][lid])
    c=event['certificate']
    if c:
        assert c['purpose']=='anchor_proof_refresh' and c['phase']==2 and c['caps'] is None
        assert c['line']==event['selected_line']
        close(c['human_price'],d['human']);close(c['robot_price'],d['robot']);close(c['sigma'],d['convexity'][c['line']])
        native(c);caches[c['line']].ingest_full(c)
    after,_,post,_=evaluate();close(after,event['after_upper'])
    assert after<=u+1e-5
    for lid in post:close(post[lid],event['after_components'][lid])
    return after

def audit(data,result,tiny=False):
    p=Path(__file__).with_name('rfs_verify.py');source=p.read_text(encoding='utf-8')
    old="    for h in result['history']:\n        for c in h['pricing']:"
    new="    checked_repair_bounds=[]\n    for h in result['history']:\n        for event in result.get('proof_repairs',[]):\n            if event['at_iteration']==h['iteration']:\n                checked_repair_bounds.append(replay_repair(data,result,event,caches,native))\n        for c in h['pricing']:"
    assert source.count(old)==1;source=source.replace(old,new)
    old="    m=importlib.util.module_from_spec(importlib.util.spec_from_file_location('rfs_arithmetic_audit',p));"
    new="    source=source.replace('    bounds = []','    bounds = list(verified_repair_bounds)')\n    m=importlib.util.module_from_spec(importlib.util.spec_from_file_location('rfs_arithmetic_audit',p));"
    assert source.count(old)==1;source=source.replace(old,new)
    source=source.replace("m.pricing_upper=upper","m.pricing_upper=upper;m.verified_repair_bounds=checked_repair_bounds")
    m=importlib.util.module_from_spec(importlib.util.spec_from_file_location('rfs_proof_replay',p))
    exec(compile(source,str(p),'exec'),m.__dict__);m.replay_repair=replay
    out=m.audit(data,result,tiny=tiny)
    events=result.get('proof_repairs',[])
    assert all(any(h['iteration']==e['at_iteration'] for h in result['history']) for e in events)
    assert len({(e['anchor_iteration'],e['selected_line']) for e in events if e['certificate']})==sum(e['certificate'] is not None for e in events)
    out['proof_refreshes']=len(events)
    return out
