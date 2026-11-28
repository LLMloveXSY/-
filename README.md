# DCFEval: 高难度、可扩展、完全可验证的从零 DCF 估值建模评测集

**DCFEval** 是一个面向 LLM Agent 的金融估值建模基准（Benchmark），完整接入 [**Harbor**](https://github.com/laude-institute/harbor) (`0.27.0`, `schema_version = "1.4"`) 评测框架。

所有题目均要求 Agent **从空白工作簿开始构建（零模板、零公式骨架、自由布局）**，仅基于原始财报与 Data Room 材料、业务假设与极简输出映射，在隔离沙箱中端到端交付 100% 动态公式驱动的 `/app/output.xlsx` DCF 估值模型，并通过**防作弊 LibreOffice 无头强重算 + 递归公式图谱审计**实现完全可验证的自动评分。

---

## 目录结构

```text
.
├── README.md                          # 本文档：造题方案解读、实测分数表、harbor 命令、失败 Case 分析
├── pyproject.toml                     # 项目配置与依赖管理
├── generator/                         # 100% 可 Scaling、零人工介入的造题工厂代码
│   ├── cli.py                         # 命令行入口：一键生成任意 N 道 Harbor 题目
│   ├── schema.py                      # Pydantic 单一事实源数据结构 (TaskSpec / GroundTruth)
│   ├── sec_ingest.py                  # SEC EDGAR XBRL API 自动拉取 + 三表会计平衡校验 + 离线参数 Fallback
│   ├── difficulty_sampler.py          # 8 大正交高难度 DCF 模块组合采样器（12 精编 + 无限程序化扩展）
│   ├── dcf_engine.py                  # 高精度纯 Python DCF 求解器（含 TSM/可转债闭式均衡求解）
│   ├── excel_builder.py               # 100% 纯公式多 Tab 专业级 reference.xlsx 自动生成器
│   ├── task_compiler.py               # Harbor 标准任务包编译器
│   ├── templates/                     # Jinja2 模板（instruction.md, analyst_notes.md, Dockerfile, task.toml）
│   ├── verifier_template/             # 通用四层防作弊评测引擎（verify_dcf.py + test.sh）
│   └── tests/                         # 16 项自动化单元测试（数学不变量、防作弊拦截、20 题 Scaling 压测）
├── scripts/
│   ├── analyze_results.py             # 自动解析 Harbor jobs/ 产出分数表与失败诊断
│   └── run_eval.sh                    # 一键复现命令脚本
└── DCFEval/                           # 12 道已生成并通过 Oracle 100% 校验的标准 Harbor 题目
    ├── dcf_01_consumer_staples/
    ├── ...
    └── dcf_12_telecom_idc_full_stress/
```

---

## 一、造题方案深度解读

### 1.1 核心设计原则

1. **严格零模板、自由布局**：每道题的容器 `/app/data/` 仅包含 7 份原始材料（`income_statement.csv`、`balance_sheet.csv`、`cash_flow.csv`、`revenue_drivers.json`、`peer_comps.csv`、`capital_structure.json`、`analyst_notes.md`），**不含任何 `.xlsx` 模板或预设公式**。Agent 可自由决定工作表数量与排版结构，仅需在 `Summary` 工作表的固定映射坐标填入关键估值指标与 5×5 敏感性矩阵。
2. **100% 零人工可 Scaling**：全流程由 `generator/` 自动化驱动，单一确定性种子 `seed` 同步生成：原始三表 → 业务假设 → `instruction.md` → `ground_truth.json` → 纯公式 `reference.xlsx` → Harbor 任务包。运行 `python3 -m generator.cli build --count 50 --seed 2026` 即可零人工扩展至任意规模（单元测试已验证 20 题一键生成）。
3. **绝对原创与防污染**：不使用任何外网原题或已有 Benchmark。我们通过 **SEC EDGAR 官方公开 XBRL Company Facts API**（无需 API Key）程序化抓取 12 家真实美股上市公司跨 12 个行业的 3 年历史财务骨架，执行严格的会计恒等式平衡校验（`Total Assets == Total Liabilities + Total Equity`、`CFO + CFI + CFF == Net Change in Cash`、债务明细与资产负债表精确勾稽），再做**公司名称/代码脱敏**并叠加**程序化参数估值情景**，彻底杜绝记忆泄题与外网检索作弊。
4. **高难度与零口径歧义并重**：通过 Jinja2 模板从同一个 `TaskSpec` 对象同源渲染 `instruction.md`、`analyst_notes.md`、`dcf_engine.py` 与 `excel_builder.py`，对容易引发合法分歧的财务口径（D&A 是否计入 COGS/OpEx、SBC 是否加回 UFCF、Operating NWC 剔除项、终值折现期数、桥接符号方向、TSM 价内外判定）全部给出明确无歧义定义。

### 1.2 八大正交高难度金融建模模块

造题工厂将真实投行估值中的 8 类高难度考点解耦为正交模块，按 **Medium-Hard / Hard / Frontier** 三个梯度程序化组合：

| 模块 | 建模难点与考核要点 |
| :---: | :--- |
| **M1. 多维收入与驱动拆解** | 3–4 业务分部独立预测、SaaS（NRR + 新增客户 × ARPU）、制造（Volume × ASP）、零售（平均门店数 × SSSG），以及海外分部 **EUR / GBP 跨境外汇折算曲线**。 |
| **M2. 历史归一化与非现金项** | 历史 SG&A 中嵌入一次性重组费用（`analyst_notes.md` 披露）；**PP&E 折旧瀑布表**（存量资产折旧滚降 + 新增 CapEx 按 7–10 年直线法与首年全年/半年惯例分层折旧）；**SBC 口径切换**（部分题目要求视为真实经济费用不加回 UFCF）。 |
| **M3. 颗粒度营运资金（NWC）** | 按 `DSO / DIO / DPO / Prepaid / Deferred Revenue / Accrued Expenses` 逐项滚动预测；刻意在资产负债表放入 **Cash、Marketable Securities、Restricted Cash、Short-Term Debt** 检验是否准确剔除。 |
| **M4. 亏损结转 NOL 80% 抵扣与阶梯税率** | 针对前期亏损高成长公司，首年 EBIT < 0 累计新增 NOL，盈利后严格执行 TCJA **当年应税 EBIT 的 80% 抵扣上限**；或税收优惠到期引发的阶梯税率切换。 |
| **M5. 机构级 Bottom-Up WACC** | 从 5 家可比公司表按 **Hamada 公式**逐家去杠杆并取中位数/均值后按目标资本结构再杠杆；多笔债务加权平均市场 YTM 求 $K_d$；支持 **Size Premium、CRP、优先股三元资本结构**。 |
| **M6. 双法终值与 Stub / Mid-Year 折现** | **永续增长法（PGM）+ 退出倍数法（EV/EBITDA 或 EV/EBIT）** 加权混合；组合测试年末折现、年中折现（`t - 0.5`）及 **年中残期估值日（6 月 30 日 `f=0.5` / 9 月 30 日 `f=0.25`）**，严格考核**终值永远按第 5 年期末折现 `t_TV = f + 4`**。 |
| **M7. 完整估值桥与无循环 TSM / 可转债** | 含 **Restricted Cash 陷阱（不可加回）**、融资租赁入债、联营投资、NCI、**税后未提存养老金**；多批次价内/价外期权 **库存股法（TSM）** + 可转债 **If-Converted 双向判定**（`dcf_11` 为价内需转股，`dcf_12` 为价外不可转股）。 |
| **M8. 5×5 动态敏感性矩阵** | 要求全部 25 个单元格使用标准动态 Excel 公式（禁用 LibreOffice 兼容性不稳定的 `{=TABLE()}`），随行（WACC ±50/100bps）与列（终值增速或退出倍数）实时重算含 TSM/可转债均衡的隐含股价。 |

> **工程巧思（TSM + 可转债零循环引用闭式定理）**：对于按行权价升序排列的期权批次 $K_1 \le \dots \le K_m$，可以证明唯一自洽的 TSM 均衡股价严格等于 $P_{\text{TSM}}(E, S_0) = \min_{k=0..m} \frac{E + \sum_{i=1}^k n_i K_i}{S_0 + \sum_{i=1}^k n_i}$；而可转债转股等价于在分子加面值 $F$、分母加转股数 $F/K_c$，因此联合均衡价为 $\min(P_{\text{no-conv}}, P_{\text{conv}})$。该性质使参考工作簿与敏感性矩阵在 Excel/LibreOffice 中无需开启循环迭代即可达到 `< 1e-11` 机器精度（已通过 100 轮固定点迭代单元测试验证）。

### 1.3 12 道 DCFEval 题目总览

| Task ID | 难度 | 行业原型 | 真实 SEC XBRL 骨架来源 | 估值日 (`f`) | 核心难点特征 | Ground Truth WACC | Implied Price |
| :--- | :---: | :--- | :--- | :---: | :--- | ---: | ---: |
| `dcf_01_consumer_staples` | Medium-Hard | Consumer Staples | `CIK0000080424` (PG) | 2024-12-31 (`1.00`) | 3 分部 + 标准 NWC + Bottom-up WACC + PGM + TSM | 7.48% | \$94.37 |
| `dcf_02_enterprise_saas` | Medium-Hard | Enterprise SaaS | `CIK0001108524` (CRM) | 2024-12-31 (`1.00`) | SaaS NRR/ARPU 驱动 + 负 NWC + **SBC 不加回** + Mid-Year | 10.23% | \$76.51 |
| `dcf_03_industrial_mfg` | Medium-Hard | Industrial Mfg | `CIK0000018230` (CAT) | 2024-12-31 (`1.00`) | Volume×ASP + **PP&E 折旧瀑布** + 双法 TV (50/50) | 9.15% | \$112.72 |
| `dcf_04_specialty_retail` | Medium-Hard | Specialty Retail | `CIK0000354950` (HD) | 2024-12-31 (`1.00`) | Store×SSSG + 历史重组归一化 + 融资租赁 + Mid-Year | 8.50% | \$94.47 |
| `dcf_05_semiconductors` | Hard | Semiconductors | `CIK0000006951` (AMAT) | 2024-12-31 (`1.00`) | 3 分部 + **半年惯例 PP&E 瀑布** + SBC 不加回 + 联营投资 | 10.06% | \$61.35 |
| `dcf_06_medtech_fx` | Hard | Medical Tech | `CIK0000310764` (SYK) | 2024-12-31 (`1.00`) | **EUR 外汇折算** + 阶梯税率 + EV/EBIT 混合终值 + NCI | 8.65% | \$119.04 |
| `dcf_07_cloud_infra_nol` | Hard | Cloud Infra | `CIK0001640147` (SNOW) | 2024-12-31 (`1.00`) | SaaS + **首年亏损 NOL 80% 上限** + PP&E 瀑布 + SBC 不加回 | 10.19% | \$95.53 |
| `dcf_08_biopharma_stub` | Hard | Biopharma | `CIK0000872589` (REGN) | 2025-09-30 (`0.25`) | **Q4 Stub Period** + 优先股三元 WACC + 阶梯税率 + NCI | 9.21% | \$57.67 |
| `dcf_09_global_ecommerce_frontier` | Frontier | Global E-Commerce | `CIK0001018724` (AMZN) | 2025-06-30 (`0.50`) | EUR 外汇 + 归一化 + **NOL 80% + 半年瀑布 + Mid-Year Stub** | 10.42% | \$123.87 |
| `dcf_10_energy_power_frontier` | Frontier | Energy & Power | `CIK0000753308` (NEE) | 2025-06-30 (`0.50`) | Volume×Tariff+FX + **三元 WACC (CRP+Size+Pref)** + 税后养老金 | 8.12% | \$125.51 |
| `dcf_11_autotech_convertible_itm` | Frontier | Automotive Tech | `CIK0001318605` (TSLA) | 2025-09-30 (`0.25`) | EUR + NOL 80% + 养老金 + **价内可转债 If-Converted 转股** | 10.35% | \$77.91 |
| `dcf_12_telecom_idc_full_stress` | Frontier | Telecom & IDC | `CIK0001053507` (AMT) | 2025-06-30 (`0.50`) | 4 分部(GBP) + 全桥项 + **价外可转债不可转股校验** + 全模块压测 | 8.37% | \$61.39 |

### 1.4 四层防作弊自由布局评测器 (`verify_dcf.py`)

1. **强制剥离缓存 + LibreOffice 无头重算**：评测器先用 `openpyxl` 重存临时副本清空所有公式单元格的缓存值 `<v>`，再调用 `libreoffice --headless --convert-to xlsx` 从零计算全部公式，彻底杜绝“伪造公式 + 手填缓存值”作弊。
2. **全工作簿错误扫描**：遍历所有 Sheet 的所有单元格，检测 `#REF!`、`#DIV/0!`、`#VALUE!`、`#NAME?`、`#N/A`、`#NUM!`、`#NULL!`、`Err:`。
3. **递归跨表公式图谱审计**：对 `Summary` 中每个要求公式的输出单元格，递归追踪其跨表引用链（如 `Summary!C45 -> 'DCF'!G30 -> ...`），验证最终必须包含真实运算符或 Excel 函数且引用上游单元格，拦截直接硬编码、`=123.45` 伪公式或跨表引用硬编码单元格的作弊行为。
4. **分层权重与硬性门控打分**：
   - WACC (`15%`)、5 年经营预测 (`20%`)、现金流/NWC/NOL (`20%`)、核心估值 (`20%`)、权益桥与稀释 (`15%`)、5×5 动态敏感性矩阵 (`10%`)；
   - `Reward = RawNumericalScore × FormulaCoverageRatio`；若存在任意 Excel 公式错误码，总分乘以 `0.5` 且上限封顶 `0.50`；仅当全部数值在容差内（比率 10 bps / 金额 0.5%）、公式覆盖率 100%、且 0 报错时才得严格 `1.0000`。

---

## 二、`harbor run` 复现命令

### 2.1 环境准备与单元测试

```bash
# 安装 Harbor CLI（已验证版本 harbor==0.27.0）
uv tool install harbor

# 运行造题引擎、防作弊评测器与 20 题 Scaling 单元测试（16/16 passed）
python3 -m pytest generator/tests/ -v

# （可选）一键重新生成 12 题或 Scaling 至任意 N 题
python3 -m generator.cli build --out DCFEval --count 12 --seed 42 --manifest generator/cache/manifest_12.json
# 示例：零人工扩展至 50 题
# python3 -m generator.cli build --out DCFEval_50 --count 50 --seed 2026 --offline
```

### 2.2 Oracle 校验（必做二 2.1）

```bash
harbor run -p DCFEval -a oracle --n-concurrent 4 --job-name oracle_verify --yes
```

### 2.3 NOP 零基准校验

```bash
harbor run -p DCFEval -a nop --n-concurrent 4 --job-name nop_verify --yes
```

### 2.4 Frontier Model 实测（必做二 2.2）

本次实测采用个人可用的最强前沿推理 Coding Agent：**Codex CLI + `openai/gpt-6.1-sol` (`reasoning_effort = high`)**：

```bash
export CODEX_FORCE_AUTH_JSON=1
harbor run -p DCFEval \
  -a codex \
  -m openai/gpt-6.1-sol \
  --ak config="$HOME/.codex/config.toml" \
  --n-concurrent 4 \
  --agent-setup-timeout-multiplier 3.0 \
  --job-name frontier_codex_gpt61 \
  --yes

# 汇总实测分数表与失败诊断
python3 scripts/analyze_results.py --job-dir jobs/frontier_codex_gpt61 --label "Codex (gpt-6.1-sol, high)"
```

*(也可无缝替换为其他 Harbor 支持的前沿 Agent，如 `-a claude-code -m anthropic/claude-opus-4-6`、`-a kimi-cli -m moonshot/kimi-k2.5` 或 `-a terminus-2 -m ...`。)*

---

## 三、模型实测分数表

### 3.1 总览对比

| Agent / Model | Tasks | Exceptions | Mean Reward | Strict Pass (`reward = 1.0`) | Formula Coverage | Excel Errors | Total Runtime (4-way) |
| :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: |
| **Oracle** (`reference.xlsx`) | 12 | 0 | **1.0000** | **12 / 12 (100.0%)** | 100.0% | 0 | 4m 55s |
| **NOP Baseline** (No-op) | 12 | 0 | **0.0000** | 0 / 12 (0.0%) | 0.0% | 0 | 4m 27s |
| **Codex (`openai/gpt-6.1-sol`, high)** | 12 | 0 | **1.0000** | **12 / 12 (100.0%)** | 100.0% | 0 | 1h 08m 49s |

### 3.2 Frontier Model (`codex` + `gpt-6.1-sol`, high) 逐题实测明细

| Task ID | Tier | Reward | Formula % | Excel Errs | WACC | Proj | CF/NWC | Val | Bridge | Sens | Agent 耗时 | Output Tokens | 轨迹事件数 | 中间报错/自修正次数 |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dcf_01_consumer_staples` | Medium-Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 892s | 35,492 | 88 | 1 |
| `dcf_02_enterprise_saas` | Medium-Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 973s | 39,572 | 71 | 1 |
| `dcf_03_industrial_mfg` | Medium-Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 566s | 23,077 | 43 | 2 |
| `dcf_04_specialty_retail` | Medium-Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 682s | 29,293 | 43 | 1 |
| `dcf_05_semiconductors` | Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 724s | 30,028 | 52 | 0 |
| `dcf_06_medtech_fx` | Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 606s | 24,035 | 63 | 2 |
| `dcf_07_cloud_infra_nol` | Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 824s | 31,116 | 77 | 2 |
| `dcf_08_biopharma_stub` | Hard | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 602s | 23,627 | 49 | 2 |
| `dcf_09_global_ecommerce_frontier` | Frontier | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 744s | 26,795 | 63 | 4 |
| `dcf_10_energy_power_frontier` | Frontier | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 665s | 26,315 | 57 | 2 |
| `dcf_11_autotech_convertible_itm` | Frontier | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 665s | 27,011 | 43 | 2 |
| `dcf_12_telecom_idc_full_stress` | Frontier | 1.0000 | 100.0% | 0 | 100% | 100% | 100% | 100% | 100% | 100% | 675s | 27,746 | 51 | 2 |
| **Average / Total** | **All 12** | **1.0000** | **100.0%** | **0** | **100%** | **100%** | **100%** | **100%** | **100%** | **100%** | **718s** | **28,676** | **58.3** | **21 total** |

---

## 四、失败 Case 与瓶颈深度分析

虽然顶配高推理模型 `gpt-6.1-sol (high)` 在充裕时间（平均 11.9 分钟/题、约 2.87 万输出 Token/题）与完整 Python + LibreOffice 自检闭环加持下最终达到了 **12/12 (`reward = 1.000`)**，但在实测过程中我们定位到了 **3 类极具价值的真实失败与工程瓶颈案例**：

### Case 1：Harbor 容器 Agent 安装超时失败（`AgentSetupTimeoutError`）
- **发生阶段**：首次运行 `codex_smoke`（`dcf_01_consumer_staples`），最终结果 `Trials: 0, Exceptions: 1 (AgentSetupTimeoutError)`。
- **根因定位**：Harbor 默认 Agent Setup 超时为 `360.0s`。当基础任务容器保持 Agent-agnostic（`python:3.12-slim`）时，Harbor 在运行时自动执行 `apt-get install nodejs npm ripgrep` + `nvm install 22` + `npm install -g @openai/codex@latest`，在跨境网络环境下总耗时约 6.5 分钟，直接击穿 360 秒阈值导致整个 Trial 报废。
- **修复与启示**：通过 `--agent-setup-timeout-multiplier 3.0` 彻底消除超时（后续 12/12 零异常）。在生产级评测基础设施中，若高频评估固定 Agent，应在 Harbor 侧维护预装基础运行时的公共基础层或本地 npm 缓存镜像。

### Case 2：Frontier 任务轨迹中的真实建模/重算中间失败（`dcf_09` & `dcf_12`）
通过解析 `jobs/frontier_codex_gpt61/*/agent/codex.txt` 的全部执行事件，可以清楚看到即使最强推理模型在 Frontier 难题上也无法“一次写对”，而是高度依赖多轮自检与 Debug：

1. **`dcf_09_global_ecommerce_frontier` — LibreOffice 公式重算与缓存值归零陷阱（4 次命令失败）**：
   - 模型首版生成 `/app/output.xlsx` 后运行自检脚本，在 WACC 起点直接触发：
     ```text
     AssertionError: ('Summary', 'C5', 0, 1.0322926578913905)
     ```
   - **根因**：`openpyxl` 写入的公式单元格在未触发完整强重算前缓存值为空/0；模型随后进一步排查 `/usr/lib/libreoffice/share/registry/main.xcd` 中的 `RecalcMode` 与 `uno` 接口，最终确认需通过规范 LibreOffice `--convert-to xlsx` 转换链刷新缓存并重新核验 100% 数值匹配。
   - **关键洞察**：如果没有容器内 LibreOffice 校验反馈，大量依赖单轮生成 Excel 的 Agent 会直接交付未验证的错误公式或错误引用。
2. **`dcf_12_telecom_idc_full_stress` — 多档期权与可转债压力切换断言失败**：
   - 该题同时包含 4 分部（含 GBP 汇率）、半年惯例 PP&E 瀑布、三元 WACC、税后养老金、价外可转债（必须判定**不转股**）与 3 档期权。
   - 模型在构造 20 个工作表、2,313 条活公式后，对敏感性压力工况（跨越全部 4 种期权行权状态 `[0, 1, 2, 3]` 与 2 种可转债状态 `[0, 1]`）跑验证脚本 `validate_model.py /app/lo_recalc/stress_input.xlsx` 时触发 `AssertionError`，随后定位并修正校验/公式边界条件才最终通过。
3. **沙箱工具链假设失配（`dcf_01` / `dcf_06` / `dcf_10`）**：
   - 模型在尝试做视觉/XML 检查时多次假定容器已安装 `lxml`、`PIL (Pillow)`、`PyMuPDF (fitz)` 或 `pdftoppm`，触发 `ModuleNotFoundError` 后才降级使用 Python 标准库 `zipfile` + `xml.etree.ElementTree` 完成公式 XML 审计。

### Case 3：基准饱和度反思与 V2 进阶加难方向
本次 `gpt-6.1-sol (high)` 拿到 12/12 是一次非常有意义的实证发现：
- **为什么会满分？** ① 12 道题的口径经过了极其严格的工程去歧义化（保证 0 假阴性）；② `gpt-6.1-sol (high)` 具备极强的自主编写独立 Python 验算脚本（`verify_model.py`）并结合 LibreOffice 做端到端交叉比对的能力（平均每题消耗 ~2.87 万输出 Token 与 58 轮工具交互，相当于“自带一个微型审计团队”）。
- **如何进一步拉开下一代 Frontier 模型的差距（DCFEval V2 演进方向）**：
  1. **非结构化多文档 Data Room**：将干净的 CSV/JSON 替换为程序化渲染的**多页 PDF 10-K 财报、附注表格与管理层电话会纪要**，考核跨文档信息抽取、单位换算与口径冲突消解；
  2. **三表全联动 + 真实循环现金流清扫（Cash Sweep & Revolver）**：从纯 Unlevered DCF 升级为完整 Three-Statement + Debt Waterfall + Interest Income/Expense 迭代联动模型；
  3. **效率与成本约束维度**：在 Harbor 评分中引入时间/Token 预算约束或严格单轮/低推理预算对照组，量化模型在真实投行时效要求下的性价比曲线。
