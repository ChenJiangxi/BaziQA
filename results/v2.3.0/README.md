# BaziQA v2.3.0 模型成绩（2026-12）

GPT-6、Claude Opus 5.5、Kimi K3.1 Pro 在全部 17 届、555 道题上的评测，共 12 组输入，每组 3 轮。**结论、图表和分析见 [技术报告](technical_report.md)。**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig1_overall_dark.png">
  <img alt="各组与基线（Opus 八字厚盘）的差距及重抽样范围；几乎所有组的差距都在波动范围内" src="figures/fig1_overall_light.png">
</picture>

| 文件 | 内容 |
|---|---|
| [`technical_report.md`](technical_report.md) | 技术报告 |
| [`preds/`](preds/) | 12 组的全部答案，每组 555 题 × 3 轮，格式同 `eval/README.md` |
| [`inputs/`](inputs/) | 每个命例实际发给模型的系统提示、两轮消息和盘，以及调用方式说明 |
| [`figures/`](figures/) | 报告里的图，浅色和深色各一版 |
| [`tables.py`](tables.py) · [`analysis.py`](analysis.py) · [`figures.py`](figures.py) | 从 `data/` 和 `preds/` 重算全部表格、统计和图；`common.py` 是共用的读取代码 |

```bash
python eval/score.py results/v2.3.0/preds/gpt6_bazi_thick.jsonl --track full   # 任意一组的逐届成绩
python results/v2.3.0/tables.py
python results/v2.3.0/analysis.py
python results/v2.3.0/figures.py     # 需要 matplotlib
```
