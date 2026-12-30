# SciBiblio：新能源汽车供应链文献计量分析

## 1. 项目简介

本项目面向研究生的可复现 Python 课程作业，选择“科研题录或科研文本分析”方向，围绕**新能源汽车供应链**构建一条可重复运行的数据处理与分析流水线：

```text
原始题录 CSV
  -> 字段校验与日志记录
  -> DOI/标题规范化、年份过滤、去重
  -> 年度趋势、关键词频率、关键词共现
  -> CSV/JSON 汇总和论文风格图
```

研究对象是 OpenAlex 中与新能源汽车供应链相关的英文期刊文章。项目不是一个完整的学科普查，而是一个有时间范围、概念筛选和抽样规则的**可复现策展样本**。检索日期为 2026-12-23，样本覆盖 2020-2025 年，最终保留 150 条记录。

## 2. 问题与目标

新能源汽车供应链研究跨越电池材料、供应商选择、闭环回收、政府补贴、定价协调和供应链韧性等主题。由于数据库全文检索可能把仅在参考文献或背景段落中出现关键词的论文误纳入样本，本项目不直接使用宽泛的全文 `search`，而是使用 OpenAlex 概念交叉过滤，并在本地进行题名/概念二次筛选。

本项目的具体目标如下：

1. 读取一份可审计的 CSV 题录样本，并验证必要字段。
2. 对 DOI、标题、年份和引用数进行规范化与清洗。
3. 计算年度产出、关键词频次、年度词频和概念共现。
4. 生成至少一张论文风格图和可复核的汇总表。
5. 用固定随机种子、CLI、测试和日志保证结果可重跑。

## 3. 数据来源与边界

数据来自 OpenAlex API：

- 数据源：<https://api.openalex.org/works>
- 文献类型：article
- 时间范围：2020-01-01 至 2025-12-31
- 主题过滤：
  - 必需概念：`Electric vehicle` (`C2776422217`)
  - 供应链相关概念之一：`Supply chain`、`Circular economy`、`Waste management`、`Automotive industry`
- 排序与抽样：每年按 `cited_by_count` 降序获取候选池，再依据题名与 OpenAlex concepts 做本地主题筛选，最后进行年度分层抽样。
- 快照文件：[data/sample/openalex_nev_supply_chain_sample.csv](data/sample/openalex_nev_supply_chain_sample.csv)
- 查询元数据：[data/sample/openalex_query_metadata.json](data/sample/openalex_query_metadata.json)

更完整的数据字典、查询 URL、缺失值处理和限制见 [DATA.md](DATA.md)。

附件 `666.docx` 是一篇使用 CNKI/CiteSpace 的中文论文，作为领域背景和结果对照来源之一；它不是本项目的计算数据，也不能把其中的 608 条 CNKI 记录冒充成本项目的 OpenAlex 样本。两者数据库范围、检索语言和抽样方式不同，因此报告只做定性对照。

## 4. 目录结构

```text
sci-biblio/
├── README.md
├── DATA.md
├── AI_USAGE.md
├── TESTING.md
├── GIT_HISTORY.md
├── DECLARATION.md
├── LICENSE
├── pyproject.toml
├── requirements.txt
├── config.example.yaml
├── configs/
│   └── default.yaml
├── data/sample/
│   ├── openalex_nev_supply_chain_sample.csv
│   └── openalex_query_metadata.json
├── scripts/
│   ├── build_report.py
│   └── fetch_openalex_sample.py
├── src/scibiblio/
│   ├── __main__.py
│   ├── cli.py
│   ├── config.py
│   ├── io.py
│   ├── processing.py
│   ├── analysis.py
│   ├── visualization.py
│   └── pipeline.py
├── tests/
│   ├── test_processing.py
│   ├── test_analysis.py
│   ├── test_io_and_config.py
│   └── test_pipeline.py
├── results/
│   ├── figures/
│   ├── tables/
│   └── run.log
└── docs/
    ├── report.pdf
    ├── report.docx
    └── report_figures.png
```

## 5. 安装

要求 Python 3.10 及以上。建议在项目根目录创建虚拟环境：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

也可以只安装运行依赖：

```powershell
python -m pip install -r requirements.txt
```

项目不依赖 API Key，不包含本机绝对路径，也不需要数据库服务。网络仅在重新抓取 OpenAlex 样本时需要；正式分析和测试可以直接使用已提交的 CSV。

如需重新生成中文报告，可安装文档依赖后执行：

```powershell
python -m pip install -e ".[docs]"
python scripts/build_report.py
```

## 6. 运行

在项目根目录执行：

```powershell
python -m scibiblio run --config configs/default.yaml
```

如果希望显式指定路径解析基准：

```powershell
python -m scibiblio run --config configs/default.yaml --project-root .
```

运行后会覆盖并生成：

```text
results/
├── figures/
│   ├── publications_by_year.png
│   ├── top_keywords.png
│   ├── keyword_trends.png
│   └── keyword_cooccurrence_network.png
├── tables/
│   ├── cleaned_records.csv
│   ├── yearly_trends.csv
│   ├── keyword_frequency.csv
│   ├── keyword_year_counts.csv
│   ├── keyword_cooccurrence_edges.csv
│   ├── analysis_overview.csv
│   └── summary.json
└── run.log
```

## 7. 输入、配置和输出

### 输入字段

CSV 必须包含 `id`、`doi`、`title`、`publication_year`、`authors`、`concepts`、`cited_by_count`、`source`、`type`、`openalex_url` 和 `retrieved_on`。`concepts` 使用分号分隔。

### 配置

[configs/default.yaml](configs/default.yaml) 包含：

- 输入相对路径和必要字段
- 年份范围、关键词停用词
- 关键词 Top N、共现最低阈值
- 图像 DPI 和固定随机种子
- 结果目录和日志路径

所有相对路径都以 `--project-root` 为基准解析，因此克隆到其他目录后无需修改机器相关路径。

### 可复现性

- 网络条目已有快照，重跑不需要再次访问 OpenAlex。
- `spring_layout` 使用配置中的固定 `random_seed`。
- 日志记录输入路径、清洗计数、分析参数和输出数量。
- 可用 `python -m pytest -q` 检查核心清洗和计算逻辑。

## 8. 主要结果

正式运行得到的样本为 150 条记录，清洗后仍为 150 条，无重复 DOI 或标题键。2020-2025 年样本量分别为 21、18、24、25、36、26 篇。主要概念为 `electric vehicle`（143 篇）、`supply chain`（81 篇）、`battery (electricity)`（72 篇）、`circular economy`（45 篇），说明样本同时覆盖整车供应链、动力电池、循环利用和政策/市场治理等主题。

关键词共现网络中，`electric vehicle` 与 `supply chain` 的文档共现权重为 78，`battery (electricity)` 与 `electric vehicle` 的共现权重为 70。完整数值见 [results/tables/summary.json](results/tables/summary.json) 和各 CSV 文件。

结果解释的边界：

- 这是高引用策展样本，不代表 OpenAlex 的全部文献。
- OpenAlex concepts 是数据库的主题标签，不等同于作者关键词。
- 年度曲线受抽样配额和数据库收录时滞影响，不能直接解释为整个领域真实产出。
- 引用数与发表年份高度相关，2024-2025 年的均值较低不能推断研究质量下降。
- CNKI 论文中的 608 条样本、143 个节点和 275 条连线仅作背景对照，未用于本项目计算。

## 9. 测试和质量检查

```powershell
python -m pytest -q
```

测试覆盖 DOI 规范化、标题键、年份边界、DOI/标题去重、关键词频次、共现权重、缺列异常、YAML 配置校验和汇总表生成。当前结果是 **12 passed**，详细记录见 [TESTING.md](TESTING.md)。

## 10. AI 使用

本项目明确记录的生成式 AI 工具为 **OpenAI Codex（GPT-5）**，用于需求梳理、代码骨架、接口验证、测试设计、异常排查和文档整理。真实提示词、建议采纳/拒绝理由以及检索字段修正记录在 [AI_USAGE.md](AI_USAGE.md)。AI 不能替代对数据来源、代码运行结果和学术结论的人工核验。

## 11. Git 与提交

仓库使用小步提交记录开发过程，包含功能分支和合并记录，最终版本标记为 `v1.0`。完整命令和提交图见 [GIT_HISTORY.md](GIT_HISTORY.md)。

## 12. 常见问题与已知限制

### 常见问题

- **提示 `No module named scibiblio`**：确认已激活虚拟环境，并在项目根目录执行 `python -m pip install -e ".[dev]"`；随后从项目根目录运行 CLI。
- **测试无法收集或找不到 `tests/`**：确认当前目录是包含 `pyproject.toml` 的项目根目录，再执行 `python -m pytest -q`。
- **重新运行后 `results/` 内容被覆盖**：这是预期行为。完整结果由当前配置、样例数据和代码重新生成，不依赖手工修改。
- **重新抓取 OpenAlex 出现 429 或网络错误**：正式分析和测试可直接使用提交的 CSV；需要刷新数据时，等待后重新运行抓取脚本，并核对 `openalex_query_metadata.json`。
- **中文报告生成失败或字体异常**：先执行 `python -m pip install -e ".[dev,docs]"`，再运行 `python scripts/build_report.py`。当前报告脚本使用 Windows 系统宋体/黑体；其他操作系统需先在脚本中改用本机已安装的中文字体文件。

### 已知限制

- 样本只来自 OpenAlex，不能代表整个新能源汽车供应链研究领域。
- 高引用排序更有利于发表较早的论文，年度样本量还受到分层配额影响。
- OpenAlex concepts 不等同于作者关键词，共现关系只表示标签共同出现，不证明因果关系。
- 网络抓取结果会受到数据库更新和检索日期影响；固定快照用于保证本项目结果可重复。

## 13. 许可证

代码使用 MIT License，见 [LICENSE](LICENSE)。OpenAlex 数据的再分发和使用应同时遵守其服务条款和引用要求。
