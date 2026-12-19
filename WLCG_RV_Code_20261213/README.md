# WLCG-RV manuscript code and reproducibility package

The 2026-12-13 release contains the compact MILP, whole-line column generation, certification configuration, DP recovery, resource-value-guided single-line reoptimization, and adaptations of five public-code search methods reported in 2026. It includes the matched-seed Fig. 7 and the underlying 80-task seed-2411 experiment.

[Release validation](VALIDATION.json)

## Setup

Use Python3.10 (paper:3.10.11), IBM ILOG CPLEX22.1.1 with a license adequate for these models, and the Python dependencies below. CPLEX and its license are **not** distributed. Install the matching vendor Python API so that `import cplex` succeeds. Alternatively set `CPLEX_ROOT` to your CPLEX installation directory; the fallback discovery supports the vendor Windows `python/3.10/x64_win64` layout. Other platforms should install the API directly.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py doctor
python run.py verify
```

Do not substitute a different solver when claiming reproduction of the recorded CPLEX results. Timing-dependent runs vary with hardware, OS and solver versions. Time limits are soft wall-clock limits, and actual outer elapsed time is recorded independently.

## Quick start

From this directory, choose an input listed in `suites/ablation.json`:

```sh
python run.py solve --input instances/ablation/n20_s1103_d+0.json --method wlcg-rv --seconds 30 --out outputs/example_rv
python run.py suite --suite ablation --out outputs/new_ablation
python run.py suite --suite certification --out outputs/new_certification
python run.py suite --suite robustness --out outputs/new_robustness
python run.py suite --suite capacity --out outputs/new_capacity
```

Each output directory must be new. New solves never overwrite deposited results. Full suites can take hours. `solve` supports `compact`, `certification`, `wlcg`, `wlcg-dp`, `wlcg-rv`, `soa`, `dmshoa`, `eooa`, `ardo`, `zoa`.

Before running the2026 baselines:

```sh
python fetch_baselines.py
python run.py suite --suite comparison --out outputs/new_comparison
```

The download script retrieves three upstream Python kernels at pinned commits, verifies their SHA256 hashes, and applies the recorded integration changes. It requires network access. Their original licenses/terms continue to apply. ARDO and ZOA-BTS translations are in `src/sub/exp/fig8_five_20261128/kernels.py`. Source repositories, commits and DOIs are listed in `third_party/` and `THIRD_PARTY.md`.

## Manuscript-to-code mapping

| Manuscript component | Code / deposited data |
|---|---|
| Compact MILP and original feasibility verification | `src/sub/compact_solver.py`, `src/code/milp/`, `src/sub/validate.py` |
| Whole-line pricing, RMP and integer recovery | `src/sub/line_cg.py`, `src/sub/stage9/cg_balanced.py`, supporting modules in `src/code/dwcg/` |
| Certification, TablesI–II and robustness table | `src/sub/stage9/balanced_bound.py`, `demand_balanced.py`, `src/sub/stage6/profile_pp.py`; suites `certification`, `robustness` |
| WLCG / WLCG-DP / WLCG-RV, TableIII | `src/RFS/integer_guided.py`, `anchor_repair_v4.py`, `rfs_pricing.py`, `diagnose_structure_pool_20261118.py`; suite `ablation` |
| Explicit shared capacities, TableIV | same three-method engine (WLCG and WLCG-RV arms), suite `capacity`; deposited54-run data under `evidence/RFS/resource_counts_20261119/` |
| SOA / dMShOA / EOOA / ARDO / ZOA-BTS | `src/sub/exp/fig8_2026_papers_20261128/adapter.py`, `fig8_five_20261128/adapter.py`, `kernels.py`, `fig8_open_20261128/search.py`; suite `comparison` |
| Frozen synthetic input generation | `src/experiments/generate_instances.py`, `src/RFS/structure_study_20261118.py`; exact calibrated inputs in `instances/` |
| Figures5–8 numerical plots | `plot_results.py`, `plot_data/`; published PDFs in `paper_reference/figures/` |

`src/` retains the module layout required by dynamic source loading. `PROVENANCE.json` maps source and data files to their original relative locations and hashes. Use `run.py` as the portable entry point. The comparison suite applies the original search deadline of three seconds before the outer time allowance, measured from subprocess launch. Each fresh run records its end-to-end elapsed time in `accounting.json`.

## Results and interpretation

```sh
python audit_results.py
python plot_results.py --out outputs/recreated_plots
```

The audit recomputes Table III, checks all nine Fig. 6 terminal means, and replays the saved witnesses for the six displayed Fig. 7 cases against their frozen inputs. It also recomputes all comparison means and relative gains. `plot_results.py` uses the deposited plot data and exports PDF, PNG, and SVG. The manuscript's figure PDFs and LaTeX table snapshots are in `paper_reference/`.

TableIII uses ten **task-generation seeds**, with CPLEX seed11 fixed. Standard deviations measure variation across task instances. It retains150 initial runs, two small overruns (30.084s/30.106s), and twelve complete three-method timing follow-up runs. The published timing-follow-up view uses the first fully feasible and timely block for the two affected inputs, selected by feasibility/timing, not profit. Full initial and follow-up records are retained. `run.py suite` performs a fresh initial batch; it does not automatically replace slow runs or claim reproduction of their historical timing.

TableIV uses the original three task seeds and a60s allowance, separately from TableIII. Deployment columns are means; individual deployments are integers.

Figure 7 displays seeds 2203, 2309, and 2411 at both scales, with 60 seconds for 80 tasks and 120 seconds for 160 tasks. Each baseline uses search seeds 17, 29, and 43. WLCG-RV uses four cold starts with CPLEX seed 11 fixed. The displayed comparison uses 114 timely, verified runs and a color range of −4% to +4%. [Displayed data](plot_data/comparison_heatmap.csv) · [Fresh-run inputs and settings](suites/comparison.json)

The [Fig. 7 run table](plot_data/comparison_runs.csv) records the 114 runs used for the figure. Raw paths in the table are relative to the package’s `evidence/` directory.

## Deposit contents and exclusions

Included: source, exact frozen inputs, compressed verified solutions/certificates, summaries, protocols, follow-up records, plot data, table/figure reference snapshots, provenance and SHA256 manifest. Excluded: virtual environments, CPLEX binaries/licenses, editor history, unrelated RL/ALNS/EA experiments, task-assignment illustrations and rejected balancing postprocessing. Some internal dependency modules contain old development utilities; they are not used by the declared suites.

No new open-source license is imposed on the authors' code by this packaging operation; see `TERMS.md`. This deposit is not an anonymized double-blind submission package. Preserve third-party attribution when redistributing.
