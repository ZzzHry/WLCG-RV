# WLCG-RV 论文代码包

2026-12-13 版代码包为 `WLCG_RV_Code_20261213.zip`，解压后得到同名目录。详细使用说明见 [英文 README](README.md)。

内容包括：原始紧凑MILP、整线列生成与认证、DP整数恢复、WLCG-RV资源价值引导重优化、五个2026年算法的适配接口、冻结实例、实验协议、原始压缩结果、论文表图数据与绘图脚本。

## 安装和检查

需要Python3.10、CPLEX22.1.1及适用许可证。CPLEX和虚拟环境没有打包。先安装CPLEX的Python API，再执行：

```sh
python -m pip install -r requirements.txt
python run.py doctor
python run.py verify
python audit_results.py
```

若CPLEX API未加入Python环境，Windows下可通过环境变量 `CPLEX_ROOT` 指定CPLEX安装目录；详见英文说明。代码不再使用作者电脑的固定安装路径。

## 运行示例

```sh
python run.py solve --input instances/ablation/n20_s1103_d+0.json --method wlcg-rv --seconds 30 --out outputs/example
python run.py suite --suite ablation --out outputs/new_ablation
python fetch_baselines.py
python run.py suite --suite comparison --out outputs/new_comparison
python plot_results.py --out outputs/plots
```

输出目录必须是新目录，避免覆盖原始结果。另有 `certification`、`robustness`、`capacity` 三套批量实验。完整实验耗时较长，短预算试跑仅用于确认代码能运行，不作为论文结果。

`fetch_baselines.py`按固定提交和SHA256下载SOA、dMShOA、EOOA原作者内核并应用已记录的接口改动，需要网络；ARDO和ZOA-BTS的Python移植代码已包含。第三方来源和条款见 `THIRD_PARTY.md`、`TERMS.md`。

表 III 的标准差反映十个任务种子之间的实例差异。两次原始轻微超时和十二次整组计时复核均可追溯。表 IV 是使用三个任务种子的独立 60 秒实验。

图 7 的 80 和 160 任务组均按 `2203、2309、2411` 排列，预算分别为 60 和 120 秒，色条范围为 −4% 至 +4%。图中包含 114 次通过可行性与计时检查的运行。运行表中的原始结果路径以包内 `evidence/` 为根目录。`audit_results.py` 可重放这些解并复算平均利润和相对增益。[图 7 数据](plot_data/comparison_heatmap.csv) · [逐次运行记录](plot_data/comparison_runs.csv)

包内不包含已删除的任务分配图、额外负载均衡后处理、RL开发实验、论文全文和软件许可证。公开复用授权没有代作者擅自指定；如需授予开源许可证，由权利人另行决定。
