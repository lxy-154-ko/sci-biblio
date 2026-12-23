# Git 版本演进说明

## 1. 版本策略

项目采用 `main` 与 `feature/analysis-report` 两个本地分支：

- `main` 保存可交付主线，依次形成工程脚手架、配置、数据、核心模块、测试和文档；
- `feature/analysis-report` 在主线上继续实现流水线编排、结果生成和课程报告；
- 功能完成后使用 `git merge --no-ff` 合并，保留功能分支和合并节点，避免把完整开发过程压缩成单次提交；
- 最终提交使用带注释标签 `v1.0` 标记，归档文件由该标签生成。

截至功能分支合并，仓库共有 18 个提交，包括 14 个主线模块提交、3 个功能分支提交和 1 个合并提交。下方提交图由实际 Git 历史生成（`GIT_HISTORY.md` 所在说明提交随后单独加入）。

## 2. 提交图

```text
*   ab07ffb (HEAD -> main) merge: integrate analysis and report feature
|\
| * 31c8810 (feature/analysis-report) docs: generate two-page course report with figures
| * 781034c data: publish reproducible tables figures and run log
| * be0ce02 feat: orchestrate analysis and add pipeline tests
|/
* 160e5b2 docs: explain usage data boundaries and AI provenance
* 89fcbcf feat: document and automate OpenAlex sample retrieval
* fe20f5a test: cover IO contracts and configuration failures
* 2e31901 test: cover trend and frequency calculations
* f569bad test: cover cleaning deduplication and co-occurrence
* e165e33 feat: expose analysis workflow through the CLI
* cfefc36 feat: render publication trend and network figures
* 01c993a feat: compute trends keywords and co-occurrence metrics
* b7ab59e feat: clean records and deduplicate bibliographic data
* 1d0b74a feat: load bibliographic CSV and write analysis artifacts
* 35d406f feat: validate configuration with domain errors
* f52b7ad data: add OpenAlex NEV supply-chain snapshot
* 79d605d feat: define reproducible YAML analysis settings
* 1d2643a chore: scaffold installable Python project
```

## 3. 提交含义

| 提交 | 内容与目的 |
|---|---|
| `1d2643a` | 建立可安装包、依赖和忽略规则，保证后续模块有统一工程边界。 |
| `79d605d` | 加入示例配置与默认配置，固定年份、检索概念、停用词、路径和随机种子。 |
| `f52b7ad` | 固化 150 条 OpenAlex 题录快照及查询元数据，保证离线复现。 |
| `35d406f` | 实现 YAML 校验和领域异常，阻止非法年份、阈值及随机种子。 |
| `1d0b74a` | 实现 CSV 读取、缺列检查、目录创建和结构化结果写入。 |
| `b7ab59e` | 实现 DOI/标题规范化、年份过滤、去重及清洗审计统计。 |
| `01c993a` | 计算年度趋势、引用统计、概念频次、年度词频和共现边。 |
| `cfefc36` | 生成年度趋势、高频概念、概念趋势和共现网络四张图。 |
| `e165e33` | 提供 `python -m scibiblio` 和控制台命令入口，接入日志与异常提示。 |
| `f569bad` | 测试清洗、去重、关键词文档频次和共现阈值。 |
| `2e31901` | 测试年度补零、引用聚合和已知词频结果。 |
| `fe20f5a` | 测试 CSV 缺列、配置范围和相对路径解析等失败路径。 |
| `89fcbcf` | 保存并说明 OpenAlex 查询脚本，使样本刷新过程可审计。 |
| `160e5b2` | 完成运行说明、数据边界、测试记录、诚信声明和 AI 使用记录。 |
| `be0ce02` | 在功能分支串联完整分析流程，并测试一维总览表及异常结构。 |
| `781034c` | 提交由程序生成的 7 个表格/JSON、4 张图和运行日志，便于直接核验。 |
| `31c8810` | 加入 DOCX/PDF 报告生成器及两页课程报告成品。 |
| `ab07ffb` | 以非快进合并保留 `feature/analysis-report` 分支及其修改脉络。 |

## 4. 分支、合并与标签

功能分支从 `160e5b2` 创建，完成流水线、结果和报告后合并回 `main`。以下命令可重建同类工作流：

```powershell
git switch -c feature/analysis-report
git add src/scibiblio/pipeline.py tests/test_pipeline.py
git commit -m "feat: orchestrate analysis and add pipeline tests"
git switch main
git merge --no-ff feature/analysis-report -m "merge: integrate analysis and report feature"
```

最终说明提交完成后创建注释标签：

```powershell
git tag -a v1.0 -m "SciBiblio course project v1.0"
git show v1.0
git tag -n
```

## 5. 复现与核验

在项目根目录执行：

```powershell
python -m pip install -e ".[dev,docs]"
python -m pytest -q
python -m scibiblio run --config configs/default.yaml
python scripts/build_report.py
```

预期结果为 12 项测试通过，`results/` 下重新生成 7 个表格/JSON 和 4 张图，`docs/` 下重新生成 DOCX、PDF 及拼图。报告生成后应检查 PDF 为 2 页且中文、图表正常显示。

常用审计命令：

```powershell
git log --oneline --graph --decorate --all
git show --stat --oneline HEAD
git status --short
git tag -n
```

用于分发时，应始终从标签生成不包含 `.git` 的源码包：

```powershell
git archive --format=zip --prefix=sci-biblio/ -o sci-biblio_v1.0.zip v1.0
```

本仓库初始为本地 Git 仓库。若课程要求提交代码平台 URL，需由作者创建 GitHub 或 Gitee 远程仓库后再推送；项目本身不虚构远程地址。
