"""Full-domain resource-profile envelopes and hybrid Phase II pricing."""
import math,time,copy
from bootstrap import ROOT
from line_cg import NumericPolicy,validate_column
from persistent_line import LinePricing
from profile_pp import solve_line as profile_solve

def finite(x):return x is not None and math.isfinite(x) and abs(x)<1e19
def upper(cert):
    b=cert['solver'].get('best_bound')
    return b if finite(b) else None

class ProfileCache:
    def __init__(self,line):
        self.line=line;self.K=len(line['stations']);self.affine=[];self.profile_bounds={};self.infeasible=set();self.columns={};self.queries={}
    def add_column(self,col):
        if col is None:return
        p=col['human'],col['robot']
        if p in self.infeasible:raise ValueError('Infeasible profile contradicts witness')
        if p not in self.columns or col['profit']>self.columns[p]['profit']:self.columns[p]=copy.deepcopy(col)
    def ingest_full(self,cert):
        self.add_column(cert['column'])
        b=upper(cert)
        if cert['phase']==2 and b is not None:
            # F(h,r) <= pricingUB + sigma + old_piH*h + old_piR*r.
            self.affine.append(dict(constant=b+cert['sigma'],human=cert['human_price'],robot=cert['robot_price']))
    def ingest_profile(self,p,cert):
        self.queries[p]=self.queries.get(p,0)+1
        if cert['column'] is not None:
            assert (cert['column']['human'],cert['column']['robot'])==p
        if cert['status']=='infeasible':
            if p in self.columns:raise ValueError('Profile infeasibility contradicts witness')
            self.infeasible.add(p)
        else:
            self.add_column(cert['column']);b=upper(cert)
            if b is not None:self.profile_bounds[p]=min(self.profile_bounds.get(p,math.inf),b)
    def bound(self,p):
        if p in self.infeasible:return -math.inf
        h,r=p;vals=[a['constant']+a['human']*h+a['robot']*r for a in self.affine]
        if p in self.profile_bounds:vals.append(self.profile_bounds[p])
        b=min(vals,default=math.inf)
        if p in self.columns and b<self.columns[p]['profit']-1e-5:raise ValueError('Profile upper below witness')
        return b
    def envelope(self,ph,pr,sigma):
        # Domain is 0..K for EACH resource, even if global H/R are smaller.
        values=[(self.bound((h,r))-ph*h-pr*r-sigma,(h,r)) for h in range(self.K+1) for r in range(self.K+1) if (h,r) not in self.infeasible]
        return max(values,default=(-math.inf,None))
    def best(self,ph,pr,sigma):
        return max(self.columns.values(),key=lambda c:c['profit']-ph*c['human']-pr*c['robot']-sigma,default=None)
    def export(self):
        return dict(K=self.K,affine=self.affine,profile_bounds=[dict(profile=list(p),bound=b) for p,b in self.profile_bounds.items()],
                    infeasible=[list(p) for p in sorted(self.infeasible)],columns=list(self.columns.values()),
                    queries=[dict(profile=list(p),attempts=n) for p,n in self.queries.items()])

class HybridPricing:
    def __init__(self,data,cfg,events,mode='hybrid'):
        self.native=LinePricing(cfg,events,warm_start=True);self.cfg=cfg;self.mode=mode
        self.caches={l['id']:ProfileCache(l) for l in data['lines']};self.records=[]
    def close(self):self.native.close()
    def solve(self,line,*,phase=2,human_price=0.,robot_price=0.,sigma=0.,policy=None,time_limit=None,purpose='pricing',**kwargs):
        start=time.perf_counter();cache=self.caches[line['id']];policy=policy or NumericPolicy()
        def native():
            cap=None if time_limit is None else time_limit-(time.perf_counter()-start)
            if cap is not None and cap<=.002:raise TimeoutError('RFS line pricing quota exhausted')
            col,cert=self.native.solve(line,phase=phase,human_price=human_price,robot_price=robot_price,sigma=sigma,
                                        policy=policy,time_limit=cap,purpose=purpose,**kwargs)
            cache.ingest_full(cert);return col,cert
        if phase!=2 or purpose!='pricing' or self.mode=='bound_warm':return native()
        log=dict(line=line['id'],prices=[human_price,robot_price,sigma],profile_certificate=None)
        bound,p=cache.envelope(human_price,robot_price,sigma);log['before_upper']=bound if finite(bound) else None
        def derived(reason):
            b,_=cache.envelope(human_price,robot_price,sigma);col=cache.best(human_price,robot_price,sigma)
            if col is not None:
                col=validate_column(line,col['stations'],policy=policy)
                rc=col['profit']-human_price*col['human']-robot_price*col['robot']-sigma
                if b<rc-policy.bound_consistency_tolerance:raise ValueError('RFS pricing upper below witness')
            else:rc=None
            assert finite(b)
            cert=dict(line=line['id'],phase=phase,purpose=purpose,human_price=human_price,robot_price=robot_price,sigma=sigma,
                      caps=None,column=col,reduced_cost=rc,optimal=False,status='derived_pricing_bound',
                      solver=dict(backend='rfs_envelope',best_bound=b,has_incumbent=col is not None,optimal=False,status='derived_pricing_bound'),
                      rfs_reason=reason,total_seconds=time.perf_counter()-start)
            log.update(reason=reason,after_upper=b,total_seconds=cert['total_seconds']);self.records.append(log)
            return col,cert
        if finite(bound) and bound<=policy.reduced_cost_epsilon:return derived('envelope_no_improvement')
        if self.mode in ('hybrid','hybrid_continue') and p is not None and finite(bound) and cache.queries.get(p,0)<1:
            # At most one cold profile probe per line/round; <=15% of line quota.
            cap=min(.35,.15*time_limit) if time_limit is not None else .35
            if cap>=.04:
                probe_started=time.perf_counter()
                _,q=profile_solve(line,profile=p,purpose='rfs_profile_probe',time_limit=cap,policy=policy)
                log['profile_wall_seconds']=time.perf_counter()-probe_started
                cache.ingest_profile(p,q);log['profile_certificate']=q;log['profile']=list(p)
                col=cache.best(human_price,robot_price,sigma)
                rc=None if col is None else col['profit']-human_price*col['human']-robot_price*col['robot']-sigma
                log['positive_after_probe']=rc is not None and rc>policy.reduced_cost_epsilon
                if log['positive_after_probe'] and self.mode=='hybrid':return derived('profile_positive_column')
                b,_=cache.envelope(human_price,robot_price,sigma)
                if finite(b) and b<=policy.reduced_cost_epsilon:return derived('profile_closes_pricing')
        try:col,cert=native()
        except TimeoutError:
            b,_=cache.envelope(human_price,robot_price,sigma)
            if finite(b):return derived('quota_exhausted_with_safe_bound')
            raise
        log.update(reason='whole_line_fallback',after_upper=upper(cert),total_seconds=time.perf_counter()-start)
        self.records.append(log);return col,cert
