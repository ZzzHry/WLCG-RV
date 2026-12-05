# 160 任务替代实例的探索性搜索

本目录记录在观察原 2101 结果后，依照“WLCG-RV 平均利润超过至少三个对照”的条件选择替代实例。依用户要求，候选图已移除底部的探索性选择和重复次数说明；这些信息仍完整保留在结果报告及搜索协议中。原图、原始 2101 和所有实际测试的新实例均保留，论文没有修改。

- [运行前固定的顺序、输入与源码哈希](plan.json)
- [搜索协议与停止条件](PROTOCOL.md)
- [选择结果](selection.json)
- [所有实际测试候选](attempts.json)
- [中文结果报告](results/RESULTS_ZH.md)
- [替换后的候选图 PDF](results/candidate_heatmap.pdf) · [PNG](results/candidate_heatmap.png)
- [保留全部原实例与已测候选的图 PDF](results/all_heatmap.pdf) · [PNG](results/all_heatmap.png)
- [新增逐次结果与原始方案路径](results/new_runs.csv)
- [新增均值、样本标准差、初值改善与不同方案数](results/new_by_case.csv)
- [原始约束、时限和文件完整性核验](results/audit.json)

在项目根目录使用既有环境运行：

```powershell
$python='experiments/.venv/Scripts/python.exe'
$folder='sub/exp/fig8_seed_search_20261128'
& $python "$folder/search_candidates.py"
& $python "$folder/collect.py"
& $python "$folder/plot.py"
```

搜索程序会核对已保存记录的哈希并跳过已有运行，按照固定候选顺序返回第一个满足阈值的完整实例。不要删除原始运行文件来进行挑选性复跑。独立重复研究应在新目录或独立项目副本中进行并保留本批原始数据。五种对照仍采用现有 NR 适配；原算法实现及其 MATLAB 移植核验边界见前批协议。当前搜索使用 120 秒、基线三个搜索种子、WLCG-RV 四次固定求解器种子的限时重复，属于描述性探索结果。
