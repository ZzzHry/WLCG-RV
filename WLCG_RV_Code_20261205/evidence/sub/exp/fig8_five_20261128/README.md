# 五种 2026 年论文算法对比

在既有 SOA-NR 和 dMShOA-NR 的基础上新增 EOOA-NR、ARDO-NR、ZOA-BTS-NR。所有输出位于本目录。参数和时间适配见 [PROTOCOL.md](PROTOCOL.md)。

|材料|入口|
|---|---|
|五算法结果与初始种群检查|[results/RESULTS_ZH.md](results/RESULTS_ZH.md)|
|热力图|[PDF](results/heatmap_five.pdf) · [PNG](results/heatmap_five.png)|
|全部逐次数据与原始解路径|[results/runs.csv](results/runs.csv)|
|每例均值、样本标准差、不同解数|[results/by_case.csv](results/by_case.csv)|
|WLCG-RV 新旧复跑核对|[results/reference_check.csv](results/reference_check.csv)|
|输入、顺序、参数、源码及文稿哈希|[plan.json](plan.json)|
|源码提交|[source_commits.json](source_commits.json)|
|公式与数值检查|[kernel_checks.json](kernel_checks.json)|
|原始约束核验|[results/audit.json](results/audit.json)|

EOOA 直接执行作者 Python 内核，ARDO、ZOA-BTS 从作者 MATLAB 主程序移植到 Python。三个算法的阶段进度随实际搜索时间推进。ARDO/ZOA 的检查覆盖源码公式、边界和角色更新、常值及球函数、进度接口一致性以及当前原模型可行解。作者文件原样保存在 sources。三个新增算法均为 2026 年论文提出的方法。[EOOA 论文](https://www.mdpi.com/2313-7673/11/8/545) · [ARDO 论文](https://doi.org/10.1016/j.swevo.2026.102438) · [ZOA-BTS 论文](https://doi.org/10.1016/j.rineng.2026.111596)

全部五种方法共用前批冻结的原模型邻域修复逻辑。每次算法自行冷启动生成初解，种群十个个体，修复最多 0.75 秒。源码参数、正值成本变换和边界规则见 PROTOCOL。三个新增基线各有 18 次新运行，另为每个输入补一次 WLCG-RV，共 60 次新运行。旧批 54 份记录通过其 SHA-256 清单后合并，总计 114 次。主图预先使用每例全部四次 WLCG-RV 的均值，与每个基线的三次均值比较。reference_check.csv 完整列出额外复跑造成的参考均值变化。

每行 runs.csv 的 raw_file 为相对于项目根目录的原始压缩文件位置。`.zlib` 用 `json.loads(zlib.decompress(path.read_bytes()))` 解包，包含初解、初始种群最好利润、全部 MIP 调用与访问记录、最终工位分配。前批文件均保持原目录及原始字节。

在项目根目录使用既有 Python 环境重放。

```powershell
$python='experiments/.venv/Scripts/python.exe'
$folder='sub/exp/fig8_five_20261128'
& $python "$folder/analyze.py"
& $python "$folder/report.py"
& $python "$folder/plot.py"
```

执行 `& $python "$folder/run.py" batch --plan "$folder/plan.json"` 会跳过已有且通过哈希检查的记录，继续尚未完成的运行。初次从头复跑请使用包含相同输入和依赖源码的独立项目副本，并保留本批原始记录。墙钟限时可能导致独立复跑出现数值波动。旧包路径为 `sub/exp/fig8_2026_papers_20261128`，共用修复依赖位于 `sub/exp/fig8_open_20261128/search.py`。当前模型求解依赖本机 CPLEX 22.1.1。
