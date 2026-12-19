# WLCG-RV

Research code and reproducibility materials accompanying the WLCG-RV manuscript.

## 2026-12-13 code package

- [Download the complete code package](WLCG_RV_Code_20261213.zip)
- [Browse the unpacked code and evidence](WLCG_RV_Code_20261213/)
- [English setup and reproduction instructions](WLCG_RV_Code_20261213/README.md)
- [中文使用说明](WLCG_RV_Code_20261213/README_CN.md)
- [Validation results](WLCG_RV_Code_20261213/VALIDATION.json)
- [SHA-256 checksum](WLCG_RV_Code_20261213.zip.sha256)

This release includes the matched-seed Fig. 7, with task seeds 2203, 2309, and
2411 at both task scales. The package includes the inputs and all 114 saved
witnesses used for the figure.
[Figure 7 data](WLCG_RV_Code_20261213/plot_data/comparison_heatmap.csv)

The package contains the compact MILP, whole-line certification, WLCG,
WLCG-DP, WLCG-RV, five adapted search methods, frozen inputs, run records,
and plotting scripts. Set up Python 3.10 and a separately licensed IBM
CPLEX 22.1.1 installation before running fresh experiments. The included
`fetch_baselines.py` script retrieves three upstream search kernels at pinned
commits.

```sh
cd WLCG_RV_Code_20261213
python -m pip install -r requirements.txt
python run.py doctor
python run.py verify
python audit_results.py
```
