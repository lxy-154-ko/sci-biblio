# 测试记录

## 1. 环境

- Python: 3.13.17
- pytest: 9.2.0
- pandas、matplotlib、networkx、PyYAML 已安装
- 运行目录：项目根目录

## 2. 自动测试命令

```powershell
python -m pytest -q
```

## 3. 结果

```text
............                                                             [100%]
12 passed in 2.05s
```

## 4. 覆盖内容

| 测试 | 验证内容 |
|---|---|
| `test_normalize_doi_removes_prefix_and_case` | DOI URL/前缀清理、大小写和缺失值 |
| `test_normalize_title_is_punctuation_insensitive` | 标题标点规范化 |
| `test_clean_filters_years_and_deduplicates_known_records` | 年份、空题名、非法年份、DOI 去重和标题回退去重 |
| `test_clean_rejects_inverted_year_range` | 年份起止边界异常 |
| `test_keyword_frequency_uses_document_presence` | 已知关键词的文档频次 |
| `test_cooccurrence_has_known_weights_and_threshold` | 已知共现权重和最低阈值 |
| `test_yearly_trends_include_zero_year_intervals` | 缺失年份补零和引用数汇总 |
| `test_load_records_reports_missing_columns` | CSV 缺列异常 |
| `test_config_rejects_inverted_year_range` | 非法 YAML 年份配置 |
| `test_config_accepts_seed_boundary_and_resolves_paths` | 随机种子边界与相对路径解析 |
| `test_build_overview_table_flattens_summary` | 将嵌套 JSON 统计转换为可复核的一维汇总表 |
| `test_build_overview_table_rejects_invalid_summary_shape` | 汇总统计结构损坏时的异常处理 |

## 5. 端到端验证

```powershell
python -m scibiblio run --config configs/default.yaml
```

验证结果：

- 输入记录数：150
- 清洗后记录数：150
- 重复删除数：0
- 年份范围外记录数：0
- 表格/JSON：7 个
- 图：4 个
- 日志：`results/run.log`

## 6. 未覆盖与残余风险

- 没有把网络抓取作为 pytest 的必测项，避免外部 API 波动使测试不稳定；网络刷新由独立脚本执行。
- 没有对 PDF 排版做自动视觉回归测试，报告页数和版式通过人工打开 PDF 检查。
- 关键词/概念筛选是规则化的，不能保证每一条数据库标签都符合作者的语义判断。
