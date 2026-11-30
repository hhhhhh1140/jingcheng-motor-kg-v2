# 精成电机研发设计评审知识图谱

面向汽车玻璃升降器摇窗电机研发设计评审的统一工程知识图谱，覆盖 6 大语义本体层（组织与项目、标准与规则、产品与变体、图纸与特征、规格与材料、失效与变更），包含 263 个实体、373 条带证据关系三元组与 70 个标准化领域术语，并提供离线可用的交互式 HTML 可视化网页。

## 目录结构

| 路径 | 用途 |
| --- | --- |
| `schema/ontology_v2.schema.json` | 完全自包含的 6 层 TBox 本体与 JSON Schema 契约 |
| `data/unified_kg_v2.json` | 完整统一知识图谱（263 实体、373 条带证关系边、70 条标准术语与推理结果） |
| `data/terms_cleaned.json` | 70 条标准化领域术语表 |
| `data/kg_nodes.csv` · `data/kg_edges.csv` | Neo4j / 图数据库可直接导入的节点与关系表 |
| `reports/校验报告.md` · `reports/v2_validation_report.json` | 自动化 Schema、类型一致性与全连通性校验报告 |
| `viewer/index.html` | 单文件离线交互式知识图谱可视化网页（依赖同目录 `vis-network.min.js`，双击即可打开） |
| `build_v2_kg.py` · `validate_v2.py` · `export_viewer.py` | 一键构建、校验与可视化导出脚本 |

## 本地复跑

```bash
python3 build_v2_kg.py
python3 validate_v2.py
python3 export_viewer.py
```

直接打开 `viewer/index.html` 即可交互式浏览完整知识图谱、按语义层/来源筛选、进行业务场景聚焦与一跳星形邻域查看。
