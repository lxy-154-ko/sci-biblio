# 数据说明

## 1. 数据来源

项目数据来自 OpenAlex REST API 的 `works` 端点。OpenAlex 是开放学术知识图谱，返回作品题名、作者、出版年、引用数、来源和主题概念等字段。本次快照的检索日期为 2026-12-23。

## 2. 检索设计

初始尝试使用 OpenAlex 的全文相关检索，但该字段会命中参考文献或背景段落中的词，导致氢能、气候和泛能源论文进入样本。最终版本不使用全文 `search`，而使用概念 ID 交叉过滤：

| 角色 | OpenAlex concept | ID |
|---|---|---|
| 必需主题 | Electric vehicle | `C2776422217` |
| 供应链相关主题之一 | Supply chain | `C108713360` |
| 供应链相关主题之一 | Circular economy | `C2777448596` |
| 供应链相关主题之一 | Waste management | `C548081761` |
| 供应链相关主题之一 | Automotive industry | `C526921623` |

API 过滤条件为：2020-2025 年、article、上述概念交叉。

每年获取按引用数降序排列的候选池，再由抓取脚本执行本地二次筛选：

1. 题名或 concepts 中出现电动汽车/新能源汽车相关信号；
2. 题名或 concepts 中出现供应链、回收、循环经济、再利用、采购、供应商等信号；
3. 排除仅由 hydrogen、ammonia、supercapacitor、solar、wind、nuclear 等泛能源题名触发的记录。

这一步是为了把“数据库标签命中”进一步限制在供应链语境。脚本保留了每个年份的 API 匹配数、下载数、二次筛选数和请求 URL，见 [data/sample/openalex_query_metadata.json](data/sample/openalex_query_metadata.json)。

年度抽样先为每年保留 25 条高引用候选，再用全局高引用候选补齐不足年份，因此 2024 年最终为 36 条。年度数量是抽样规则的结果，不是数据库中的真实年度总产出。

## 3. 字段字典

| 字段 | 含义 | 空值规则 |
|---|---|---|
| `id` | OpenAlex work ID | 必填，清洗后保留 |
| `doi` | DOI URL 或裸 DOI | 缺失置空，用于去重 |
| `title` | 题名 | 缺失或空白记录剔除 |
| `publication_year` | 出版年 | 非数字剔除，范围外剔除 |
| `authors` | 作者显示名，至多 12 位 | 缺失置空 |
| `concepts` | OpenAlex concepts，分号分隔 | 缺失置空 |
| `cited_by_count` | 引用数 | 非数字置 0，负值截断为 0 |
| `source` | 期刊/来源名称 | 缺失置空 |
| `type` | OpenAlex 类型 | 缺失置空 |
| `openalex_url` | OpenAlex 作品 URL | 缺失置空 |
| `retrieved_on` | 快照检索日期 | 抓取时生成 |

## 4. 清洗和去除重复

处理逻辑位于 `src/scibiblio/processing.py`：

- DOI 去除 `https://doi.org/`、`http://dx.doi.org/` 和 `doi:` 前缀，统一小写。
- 无 DOI 时，使用规范化题名和年份作为回退去重键。
- 同一 DOI 或同一题名+年份的记录保留引用数最高者。
- 年份必须在配置的 `min_year` 与 `max_year` 之间。
- 关键词去除配置停用词；关键词频次按“出现过该词的文档数”计数，而不是词项出现次数。
- 停用词同时移除过宽的学科标签以及 OpenAlex 中明显词义错配的概念标签（如 `lithium (medication)`、`resource (disambiguation)`）。
- `source`、`authors`、`concepts` 等文本字段去除首尾空白。

本次运行输入 150 条，清洗后 150 条，删除重复 0 条；年份范围外 0 条。清洗计数写入 `results/tables/summary.json`。

## 5. 样本规模与限制

本次快照保存 150 条记录。2020-2025 年分别为 21、18、24、25、36、26 篇。不同年份的候选池大小、主题标注覆盖和引用积累不同，所以：

- 这是策展样本而不是完整普查；
- 概念标签不是作者关键词；
- 不能把年度样本量直接当作领域总体产出；
- 高引用排序会使早期文章更容易进入样本；
- OpenAlex 的元数据可能存在缺失、作者名截断、概念粒度不一致；
- 本项目没有使用 Web of Science、Scopus 或 CNKI 的授权数据；
- 附件中的 CNKI/CiteSpace 论文只作为背景材料，未将其 608 条记录作为本项目输入。

## 6. 重新抓取

重新抓取需要网络：

```powershell
python scripts/fetch_openalex_sample.py --per-year 200 --sample-size 150
```

脚本会对 HTTP 429、5xx 和网络错误进行有上限的退避重试。抓取完成后，正式分析仍然只需运行：

```powershell
python -m scibiblio run --config configs/default.yaml
```

## 7. 来源与使用条款

- OpenAlex: <https://openalex.org/>
- API 文档: <https://docs.openalex.org/>
- OpenAlex 的使用和数据再分发条件以官方说明为准。

项目只保存分析所需的公开元数据快照，不包含下载的全文、账号、密钥或个人数据。
