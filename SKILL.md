---
name: analyze-judgment-empirical-data-skill
description: Batch-analyze user-provided mainland China judgment collections from folders, ZIP archives, DOCX, PDF, TXT, Markdown, images, and scans. Convert every document locally to indexed Markdown, extract traceable document/case/request/party fields, link appeal-stage documents, apply user-confirmed thematic coding, and generate a Chinese XLSX dataset plus an offline HTML empirical-analysis report. Use for empirical legal research, judgment coding, outcome distributions, award/support-rate analysis, and court/region/year comparisons. Do not scrape judgment databases or infer missing facts.
license: MIT
metadata:
  author: liusite66-dev
  version: 1.0.0
  created: 2026-08-25
---

# /analyze-judgment-empirical-data-skill

把用户合法提供的裁判文书集合转换为可复核的实证数据集和离线分析报告。

## 安全门

云端读取前必须取得用户明确知情确认，并建议优先提交脱敏材料。不得抓取裁判文书网、绕过数据库限制或修改原文件。

## 工作流

1. 取得研究题目、研究问题和可选编码表。未提供编码表时，先生成变量定义、取值、排除规则和判断标准，取得用户确认后再批量编码。
2. 运行：

```bash
python3 scripts/run_pipeline.py prepare --input FILE_OR_DIR... \
  --research-json research.json --workspace TEMP_DIR \
  --processing-environment cloud --privacy-confirmed
```

3. 先读取 `corpus-index.json`，不得默认加载全部Markdown。按文书ID读取 `chunks/*.json`，再按需读取对应 `markdown/*.md` 片段。
4. Read `references/analysis-schema.md` for the required analysis JSON. 一份文书一行；当事人、请求事项、争议焦点和专题编码使用长表。不得把一案多请求压缩为单一胜败。
5. 建立案件组时保留每份文书，只对高置信唯一关联自动设置 `case_group_id`。低置信字段和专题编码进入待复核，默认排除主统计。
6. 生成报告：

```bash
python3 scripts/run_pipeline.py report --corpus-bundle TEMP_DIR/corpus-bundle.json \
  --analysis-json analysis.json --output-dir OUTPUT_DIR --cleanup
```

## 统计约束

- 脚本确定性计算数量、比例、中位数、分位数和交叉表。
- 文书数量与独立纠纷数量必须分别报告。
- “未提及”不得编码为“否”。低置信、OCR待复核和冲突值默认不进入主比例分母。
- 所有结论必须说明统计单位、分母、排除规则和来源定位。
- 相关性不得表述为因果关系；第一版不自动做显著性检验或预测。

## 输出

- `<研究主题>_裁判文书实证数据.xlsx`
- `<研究主题>_裁判文书实证分析报告.html`

HTML内嵌样式、脚本和数据，无外部CDN，可离线查看。报告不保存完整Markdown，只保留必要摘录和定位。交付时提醒报告可能包含案件敏感信息。

## Gotchas

- MarkItDown统一格式本身不减少Token；必须索引优先并按切片读取。
- 文件修改时间不是裁判日期；文件名不是案号证据。
- 同一纠纷多审级既算多份文书，也只算一个案件组，两种口径不能混用。
- OCR文本和案件关联候选必须保留待复核标记。
