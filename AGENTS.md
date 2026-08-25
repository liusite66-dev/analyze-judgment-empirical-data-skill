# analyze-judgment-empirical-data-skill

批量将用户裁判文书转换为索引化Markdown，再生成逐文书底表、请求长表、专题编码、XLSX和离线HTML。完整流程见`SKILL.md`。

云端读取前必须确认。始终先读索引，再按需读切片。低置信、OCR和冲突编码进入待复核并排除主统计；不得将未提及编码为否，不得混用文书数与案件组数。

## Gotchas

- MarkItDown不是Token压缩器，切片读取才是。
- 一案多请求必须拆行。
- 报告包含敏感信息，应限制访问。
