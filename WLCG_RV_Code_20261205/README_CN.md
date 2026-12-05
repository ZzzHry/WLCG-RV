# WLCG-RV 论文代码包

建议上传根目录下的 `WLCG_RV_Code_20261205.zip`，压缩包包含一个同名顶层目录。详细说明见英文 `README.md`。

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

十任务种子的标准差是实例间差异；求解器种子固定。TABLE III的两次原始轻微超时和十二次整组计时复核均保留。TABLE IV仍是原三个任务种子的独立60秒实验。热力图替换160任务seed2101的探索性筛选过程与原结果也保留，不将展示案例当作无筛选的随机总体。

包内不包含已删除的任务分配图、额外负载均衡后处理、RL开发实验、论文全文和软件许可证。公开复用授权没有代作者擅自指定；如需授予开源许可证，由权利人另行决定。
