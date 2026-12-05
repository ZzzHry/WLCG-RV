# TABLE III：新增七个任务种子的结果包

保留原三种子，固定补跑七个新种子，全部五种规模/容量条件及三种方法均完成，不按是否出现差异筛选。算法执行使用原实验封存源码，预算保持 30 秒。论文目录不修改。

已完成：105 次新增主运行、原 45 次记录复验，以及 12 次独立计时复核。原先重复的两行均已出现真实差异，并且这两行的全部主运行都及时、可行：80 任务参考容量为 WLCG 587.74 ± 64.18、DP 590.69 ± 67.18；120 任务紧资源为 WLCG 643.29 ± 140.39、DP 698.84 ± 142.68。逐输入 DP 胜/平/负分别为 4/6/0、5/5/0。相同的逐例终值仍保留。

- [固定实验协议](PROTOCOL.md)
- [运行前冻结的输入、顺序与源码哈希](plan.json)
- [结果报告](results/RESULTS_ZH.md)
- [合并十种子表](results/table3_all.csv)
- [原三种子表](results/table3_old.csv) · [新七种子表](results/table3_new.csv)
- [逐任务种子的配对利润与共同目标时间](results/per_seed.csv)
- [150 次逐次结果及原始记录路径](results/all_runs.csv)
- [可供后续评阅的 LaTeX 表片段](results/table3_preview.tex)
- [配对增益形式的备选表](results/table3_paired_preview.tex)
- [原始约束、列池、来源与论文未修改核验](results/AUDIT.json)
- [独立重算与最终完整性检查](results/FINAL_VERIFICATION.json) · [结果包哈希清单](SHA256.json)

初批严格按 30 秒判定。第 41 次运行出现 30.084 秒的轻微超时，因此另行固定整组计时复核方案：[补充计划](SUPPLEMENTAL_PLAN.json)。对所有受影响的新输入，每种方法固定补跑两个完整区组，两组都保留。首个完整、可行且三种方法均未超时的区组可进入独立的预算复核视图；不按利润选区组，也不覆盖初批表格。见 [计时复核报告](results/SUPPLEMENTAL_RESULTS_ZH.md)、[独立预算复核表](results/table3_budget_verified.csv)、[全部补充运行](results/supplemental_runs.csv)。

初批实际有两次超时，分别为 30.084 秒、30.106 秒，均为 WLCG-RV，出现在 120 任务参考/宽松容量条件。原 150 条主记录中 148 条及时，2 条超时保留；12 条补充记录均及时。两个输入的首个完整补充区组都满足时限。独立预算复核表保留全部十个任务种子，来源在 budget_verified_per_seed.csv，不能用其声称首批全部及时。

结果中的 ± 是任务实例间的样本标准差。原三种子来自旧批次，新七种子来自本批，batch 字段及分批汇总保留这一区别。同一输入的三种方法串行轮换执行。所有日志、可行性预检及校准证书均保留。

从项目根目录运行，已有且通过哈希检查的运行会跳过；不要重复执行 prepare.py 来覆盖已冻结输入：

```powershell
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$python='experiments/.venv/Scripts/python.exe'
$folder='sub/exp/table3_seed_extension_20261128'
& $python "$folder/run.py"
& $python "$folder/run_supplement.py"
& $python "$folder/analyze.py"
& $python "$folder/analyze_supplement.py"
& $python "$folder/final_verify.py"
```

原始 `.zlib` 记录用 `json.loads(zlib.decompress(path.read_bytes()))` 读取。离线列池最优值不回填原始在线结果。时间诊断使用求解控制器内部实际事件时刻，完整外层预算以 accounting.json 的 e2e_seconds 为准。

准备期两次接口失败发生在对比求解前，记录在 attempts；未修改封存算法。第一次完成的校准及相应输入按原字节复用，其余准备工作随后完成。若发现相同最终利润，它们仍留在结果中，需结合逐例配对差与恢复时间解释。
