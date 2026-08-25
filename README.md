# 裁判文书实证数据分析 Skill

批量读取用户合法提供的中国裁判文书集合，先用 MarkItDown 本地转换为独立 Markdown，再按索引和切片分析，输出逐文书/案件组数据集和可离线查看的 HTML 报告。

```bash
python3 -m pip install -r requirements.txt
python3 scripts/run_pipeline.py prepare --input ./文书目录 --research-json research.json --workspace /tmp/judgment-workspace --processing-environment cloud --privacy-confirmed
python3 scripts/run_pipeline.py report --corpus-bundle /tmp/judgment-workspace/corpus-bundle.json --analysis-json analysis.json --output-dir ./结果 --cleanup
```

输出为 `<研究题目>_裁判文书实证数据.xlsx` 和 `<研究题目>_裁判文书实证分析报告.html`。HTML不依赖外部CDN。MarkItDown只是统一格式；索引优先、按切片读取才是节省Token的关键。

本Skill不抓取裁判文书数据库，不绕过访问限制，不把未提及编码为否，不自动形成因果结论。报告可能包含案件敏感信息。

## 验证

```bash
python3 -m unittest discover -s tests -v
python3 scripts/check_pipeline.py .
```

## License

MIT
