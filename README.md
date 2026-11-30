# 精成电机研发设计评审知识图谱（V2 统一优化版）

本目录在保留原 `PBC/` 与 `PoC知识库/` 基线快照不变的前提下，针对第一阶段本体构建中发现的结构性断链、两轨割裂、变体缺失、规则硬编码与 OCR 术语污染等问题完成了系统性重构，并提供离线可用的交互式知识图谱可视化网页。

## 目录结构

| 路径 | 用途 |
| --- | --- |
| `schema/ontology_v2.schema.json` | 完全自包含的 6 层 TBox 本体与 JSON Schema 契约（不依赖缺失的外部 V0.3 目录） |
| `data/unified_kg_v2.json` | 统一合并后的完整知识图谱（263 实体、373 条带证关系边、70 条清洗术语、推理结果与审计对比） |
| `data/terms_cleaned.json` | 70 条领域术语清洗结果与 19 项 OCR 修复对照明细 |
| `data/kg_nodes.csv` · `data/kg_edges.csv` | Neo4j / 图数据库可直接导入的节点与关系表 |
| `reports/优化对比报告.md` · `reports/v2_validation_report.json` | 自动化校验与 V1 vs V2 量化对比报告 |
| `viewer/index.html` | 单文件离线交互式知识图谱可视化网页（依赖同目录 `vis-network.min.js`，双击即可打开） |
| `build_v2_kg.py` · `validate_v2.py` · `export_viewer.py` | 端到端一键构建、校验与可视化导出脚本 |

## 本地复跑

```bash
python3 build_v2_kg.py
python3 validate_v2.py
python3 export_viewer.py
```

打开 `viewer/index.html` 即可交互式浏览图谱、对比 V1 断链修复、体验一跳星形邻域聚焦与查看优化审计报告。
