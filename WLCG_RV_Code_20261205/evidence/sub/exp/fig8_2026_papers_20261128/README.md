# 2026 年论文算法对比材料

本批比较 WLCG-RV、SOA-NR 和 dMShOA-NR。完整问题设置、适配机制与代码变更见 [PROTOCOL.md](PROTOCOL.md)。

|材料|入口|
|---|---|
|开发探索结果|[pilot/results/RESULTS_ZH.md](pilot/results/RESULTS_ZH.md)|
|独立任务种子验证结果|[validation/results/RESULTS_ZH.md](validation/results/RESULTS_ZH.md)|
|确认实验热力图|[PDF](validation/results/heatmap.pdf) · [PNG](validation/results/heatmap.png)|
|开发实验热力图|[PDF](pilot/results/heatmap.pdf)|
|确认实验逐次结果与初始种群检查|[validation/results/runs.csv](validation/results/runs.csv)|
|确认实验每实例均值、标准差、不同解数|[validation/results/by_case.csv](validation/results/by_case.csv)|
|确认实验冻结输入与执行顺序|[validation_plan.json](validation_plan.json)|
|源码提交、原文件和数值修复检查|[source_commits.json](source_commits.json) · [sources/](sources/) · [soa_numerical_check.json](soa_numerical_check.json)|
|逐解复核及论文文件哈希检查|[validation/results/audit.json](validation/results/audit.json)|

SOA 为 2026-01-30 发表的新方法，作者提供 Python notebook。dMShOA 为 2026-03-03 发表的调度论文的离散算法实现，其基础 MShOA 为 2025 年提出。两个实现直接执行作者的 Python 搜索核。本文额外添加原模型的邻域修复，后缀 NR 对应这个适配。SOA 为适应值并列添加分母为零保护，详见保留的原始代码与安全版本。[SOA 论文](https://doi.org/10.1038/s41598-026-36691-z) · [SOA 源码](https://github.com/MohammedQaraad/SOA) · [dMShOA 所属论文](https://doi.org/10.3390/biomimetics11030183) · [dMShOA 源码](https://github.com/imaberro/Surgical-Scheduling-GA-dPSO-SBOA-dMSHOA)

两个搜索算法在本批通过基因组选择可释放的任务集合，调用 CPLEX 在原始模型约束下优化。邻域外任务固定在各自运行自行求得的初解。相同释放集合复用同一次运行内的评估值，因而适应度固定。数据文件包含原始初解、种群最好利润、逐次评估、CPLEX 修复信息及最终工位分配。每个 `.zlib` 可用 Python 的 `json.loads(zlib.decompress(path.read_bytes()))` 解包。计时外的原始约束和利润复核由 `analyze.py` 完成。

开发阶段检查了原 80 任务/60 秒、原 160 任务/120 秒，以及新增 8 线/160 任务/120 秒。确认阶段预先选取前两个条件，用任务种子 2101、2203、2309 和搜索种子 17、29、43 冷启动运行。两个规模在相同任务种子下共享任务前缀，代表三个独立任务库。确认阶段全部输入均保留。WLCG-RV 的执行区组种子用于记账，其求解器种子固定为 11。相对优势按实例内均值计算，负值和平局保留。

开发阶段第一条 WLCG-RV 计时曾与接口检查重叠，后续用种子标号 97 补跑，重叠记录标记为计时不适用。确认实验按冻结计划串行执行。首次 SOA 接口检查求解完成后遇到相对路径记账错误，其原始结果留在 smoke 下；修正后的记账脚本用于正式运行。

已有环境使用 `experiments/.venv/Scripts/python.exe`、NumPy、PuLP 与本机 CPLEX 22.1.1。以下命令从项目根目录重放核验、报告和绘图。

```powershell
$python='experiments/.venv/Scripts/python.exe'
$folder='sub/exp/fig8_2026_papers_20261128'
& $python "$folder/analyze.py" validation
& $python "$folder/report.py" validation
& $python "$folder/plot.py" validation
```

初次执行用 `run.py batch --plan validation_plan.json`。已有记录会跳过，原始输出和失败日志都保留。另一个干净目录中的独立复跑可能因限时求解发生利润波动。输入、校准和参数计划应一并保留。结果图采用 Python/matplotlib 导出 PDF、SVG 和 PNG，PDF 字体与碰撞审计文件放在各结果目录。
