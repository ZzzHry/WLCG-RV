"""Replay profiles/envelopes, and reuse independent original-data master audit."""
import copy,importlib.util,math
from bootstrap import ROOT
from rfs_pricing import ProfileCache,upper
from validate import check_column,close,enumerate_all

def audit(data,result,tiny=False):
    lines={l['id']:l for l in data['lines']};caches={k:ProfileCache(l) for k,l in lines.items()}
    oracle=enumerate_all(data) if tiny else None;counts=dict(profile_queries=0,derived_pricing=0,native_pricing=0)
    def native(c,profile=None):
        if c['column'] is not None:
            col=check_column(lines[c['line']],c['column'])
            rc=(col['profit'] if c['phase']==2 else 0)-c['human_price']*col['human']-c['robot_price']*col['robot']-c['sigma']
            close(rc,c['reduced_cost'])
            if profile is not None:assert (col['human'],col['robot'])==profile
        if c['optimal']:assert c['solver']['optimal'] and c['solver']['native_status']==101
        b=upper(c)
        if b is not None and c['reduced_cost'] is not None:assert b>=c['reduced_cost']-1e-5
        if oracle is not None:
            cs=oracle[c['line']]
            if profile is not None:cs=[x for x in cs if (x['human'],x['robot'])==profile]
            if c['status']=='infeasible':assert not cs
            if cs:
                optimum=max((x['profit'] if c['phase']==2 else 0)-c['human_price']*x['human']-c['robot_price']*x['robot']-c['sigma'] for x in cs)
                if b is not None:assert b>=optimum-1e-5
                if c['optimal']:close(b,optimum)
    for c in result['initialization']+result.get('initialization_fallback',[]):
        native(c);caches[c['line']].ingest_full(c)
    logs=iter(result.get('rfs_records',[]));mode=result.get('rfs_mode')
    for h in result['history']:
        for c in h['pricing']:
            cache=caches[c['line']]
            if h['phase']==2 and mode in ('envelope','hybrid','hybrid_continue'):
                log=next(logs);assert log['line']==c['line']
                for a,b in zip(log['prices'],[c['human_price'],c['robot_price'],c['sigma']]):close(a,b)
                if log['before_upper'] is not None:close(log['before_upper'],cache.envelope(*log['prices'])[0])
                q=log['profile_certificate']
                if q:
                    p=tuple(log['profile']);assert tuple(q['profile'])==p
                    native(q,p);cache.ingest_profile(p,q);counts['profile_queries']+=1
            if c['solver']['backend']=='rfs_envelope':
                assert c['optimal'] is False
                close(upper(c),cache.envelope(c['human_price'],c['robot_price'],c['sigma'])[0]);counts['derived_pricing']+=1
                if oracle is not None:
                    true=max(x['profit']-c['human_price']*x['human']-c['robot_price']*x['robot']-c['sigma'] for x in oracle[c['line']])
                    assert upper(c)>=true-1e-5
            else:native(c);cache.ingest_full(c);counts['native_pricing']+=1
    assert next(logs,None) is None
    if mode:
        for lid,cache in caches.items():assert cache.export()==result['rfs_cache'][lid]
    p=ROOT/'sub/stage2/stage2_verify.py';source=p.read_text(encoding='utf-8')
    edits=[("if record['complete_exact_pricing']:","if record.get('complete_bound_pricing', record['complete_exact_pricing']):"),
           ("assert all(c['optimal'] for c in certs)","assert all(pricing_upper(c) is not None for c in certs)"),
           ("bound=m['dual_objective']+sum(max(0,c['reduced_cost']) for c in certs)","bound=m['dual_objective']+sum(max(0,pricing_upper(c)) for c in certs)")]
    for a,b in edits:assert source.count(a)==1;source=source.replace(a,b)
    m=importlib.util.module_from_spec(importlib.util.spec_from_file_location('rfs_arithmetic_audit',p));exec(compile(source,str(p),'exec'),m.__dict__);m.pricing_upper=upper
    # Large replay performs no solve; tiny replay solves independently assembled full LP/IP.
    out=m.audit(data,result,enumerate_pricing=tiny);out['rfs_checks']=counts;return out
