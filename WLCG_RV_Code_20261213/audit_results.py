"""Recompute Table III and Figs. 6–7 from the deposited run records."""
from collections import defaultdict
import csv
import hashlib
import json
from math import isclose
from pathlib import Path
from statistics import mean,stdev
import sys
import zlib

ROOT=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def audit_comparison():
    sys.path.insert(0, str(ROOT/'src/sub'))
    from validate import check_witness

    baselines = ['soa', 'dmshoa', 'eooa', 'ardo', 'zoa']
    expected_seeds = {method: {17, 29, 43} for method in baselines}
    expected_seeds['rv'] = {17, 29, 43, 71}
    expected_cases = [f'n{tasks}_s{seed}' for tasks in (20, 40) for seed in (2203, 2309, 2411)]
    evidence = ROOT/'evidence'
    runs = defaultdict(list)
    for row in read(ROOT/'plot_data/comparison_runs.csv'):
        runs[row['case']].append(row)

    displayed = read(ROOT/'plot_data/comparison_heatmap.csv')
    suite = json.loads((ROOT/'suites/comparison.json').read_bytes())
    suite_inputs = {case['case']: case for case in suite}
    assert [row['case'] for row in displayed] == [row['case'] for row in suite] == expected_cases
    assert set(runs) == set(expected_cases)

    for row in displayed:
        case = row['case']
        records = runs[case]
        input_path = f'instances/comparison/{case}.json'
        input_bytes = (ROOT/input_path).read_bytes()
        input_hash = hashlib.sha256(input_bytes).hexdigest()
        data = json.loads(input_bytes)
        if case in suite_inputs:
            config = suite_inputs[case]
            assert (config['input'], config['sha256'], config['seconds']) == (input_path, input_hash, int(row['budget'])), case
            assert config['methods'] == baselines + ['wlcg-rv'], case
        assert int(row['tasks']) == sum(len(line['tasks']) for line in data['lines']), case
        assert row['task_seed'] == case.split('_s')[1], case
        assert len(records) == sum(map(len, expected_seeds.values())), case
        profits = defaultdict(dict)
        for run in records:
            method, seed = run['method'], int(run['seed'])
            assert seed in expected_seeds[method] and seed not in profits[method], (case, method, seed)
            assert run['status'] == 'valid' and run['timely'] == 'True' and run['exit_code'] == '0', run
            assert (run['tasks'], run['task_seed'], run['budget']) == (row['tasks'], row['task_seed'], row['budget']), run
            assert 0 <= float(run['outer_elapsed']) <= float(run['budget']), run
            raw = (evidence/run['raw_file']).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == run['raw_sha256'], run['raw_file']
            result = json.loads(zlib.decompress(raw))
            assert result['input_sha256'] == input_hash, run['raw_file']
            profit = float(run['final'])
            check_witness(data, result['witness'], profit)
            profits[method][seed] = profit

        assert {method: set(values) for method, values in profits.items()} == expected_seeds, case
        averages = {method: mean(values.values()) for method, values in profits.items()}
        for method, average in averages.items():
            assert isclose(average, float(row[method]), rel_tol=0, abs_tol=1e-8), (case, method)
        for method in baselines:
            gain = 100 * (averages['rv'] - averages[method]) / abs(averages[method])
            assert isclose(gain, float(row[f'{method}_relative']), rel_tol=0, abs_tol=1e-8), (case, method)

    displayed_count = sum(len(runs[row['case']]) for row in displayed)
    assert displayed_count == 114
    print(f'PASS Fig. 7: {displayed_count} displayed witnesses; all means and gains reproduced')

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
    audit_comparison()

if __name__=='__main__':main()
