# WLCG-RV

Research code and reproducibility materials accompanying the WLCG-RV manuscript.

- [Download the complete code package](WLCG_RV_Code_20261205.zip)
- [Browse the unpacked code and evidence](WLCG_RV_Code_20261205/)
- [English setup and reproduction instructions](WLCG_RV_Code_20261205/README.md)
- [中文使用说明](WLCG_RV_Code_20261205/README_CN.md)
- [Validation results](WLCG_RV_Code_20261205/VALIDATION.json)
- [SHA256 checksum](WLCG_RV_Code_20261205.zip.sha256)

The deposit includes the compact MILP, whole-line certification configuration,
WLCG/WLCG-DP/WLCG-RV, five adapted2026 search methods, frozen inputs, original
records, protocols and plotting scripts. Ten method entry points were checked
from an independent directory. All TableIII summary rows and all nine Fig.6
endpoints were independently recomputed.

Python3.10 and separately licensed IBM CPLEX22.1.1 are required. Three upstream
Python search kernels are fetched at pinned commits by the included script.
Third-party attribution and distribution terms are recorded in the package.
Historical timing follow-ups and exploratory case screening are preserved.

```sh
cd WLCG_RV_Code_20261205
python -m pip install -r requirements.txt
python run.py doctor
python run.py verify
python audit_results.py
```

The repository was initially created private for author review.
