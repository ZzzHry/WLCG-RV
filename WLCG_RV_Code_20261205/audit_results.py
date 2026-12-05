"""Independently recompute the published TableIII and Fig.6 endpoints."""
import csv
from pathlib import Path
from statistics import mean,stdev

ROOT=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def main():
    rows=read(ROOT/'evidence/sub/exp/table3_seed_extension_20261128/results/budget_verified_per_seed.csv')
    expected={(80,0):[587.74,590.69,592.13,.69],(120,0):[793.36,848.07,887.97,12.21],
              (160,0):[1029.68,1110.53,1221.94,18.89],(120,-2):[643.29,698.84,793.61,26.12],
              (120,2):[908.13,917.74,932.55,2.68]}
    for key,values in expected.items():
        group=[r for r in rows if (int(r['tasks']),int(r['delta']))==key]
        assert len(group)==10 and len({r['task_seed'] for r in group})==10
        result=[mean(float(r[m]) for r in group) for m in ['cg','dp','joint']]
        result.append(mean(100*(float(r['joint'])-float(r['cg']))/abs(float(r['cg'])) for r in group))
        assert all(round(a,2)==b for a,b in zip(result,values)),(key,result)
        tex=(ROOT/'paper_reference/tables/joint.tex').read_text(encoding='utf-8')
        for m in ['cg','dp','joint']:
            vals=[float(r[m]) for r in group]
            assert f'{mean(vals):.2f}\\pm{stdev(vals):.2f}' in tex
        print(key,'mean / SD / paired gain PASS')
    curves=read(ROOT/'plot_data/profit_anytime.csv')
    for n in [80,120,160]:
        group=[r for r in rows if int(r['tasks'])==n and int(r['delta'])==0]
        for m in ['cg','dp','joint']:
            points=[r for r in curves if int(r['tasks'])==n and r['method']==m]
            endpoint=max(points,key=lambda r:float(r['controller_seconds']))
            assert all(int(r['n_task_seeds'])==10 for r in points)
            assert abs(float(endpoint['mean_profit'])-mean(float(r[m]) for r in group))<1e-8
    print('PASS all9 Fig.6 endpoints / fixed denominator10')

if __name__=='__main__':main()
