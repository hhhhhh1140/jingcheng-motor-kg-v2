"""Build Jingcheng Motor Engineering Knowledge Graph (pure unified graph, no V1 diff artifacts)."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
SRC_ROOT = WORKSPACE / "PoC知识库"
DATA_DIR = ROOT / "data"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Self-Contained TBox (6 Semantic Layers, 37 Classes, 44 Typed Relations)
# ---------------------------------------------------------------------------
LAYERS = {
    "project": {"label_zh": "组织与项目", "color": "#2f5fa7", "order": 1},
    "standard": {"label_zh": "标准与规则", "color": "#8a5cc2", "order": 2},
    "product": {"label_zh": "产品与变体", "color": "#3a9a6b", "order": 3},
    "drawing": {"label_zh": "图纸与特征", "color": "#2f8f8a", "order": 4},
    "spec": {"label_zh": "规格与材料", "color": "#b07d1a", "order": 5},
    "quality": {"label_zh": "失效与变更", "color": "#c8553d", "order": 6},
}

CLASSES = [
    {"id": "Project", "label_zh": "项目", "layer": "project", "parent_ids": [], "color": "#2f5fa7", "description": "研发设计评审项目主体"},
    {"id": "ProductFamily", "label_zh": "产品系列", "layer": "project", "parent_ids": [], "color": "#3d74c7", "description": "摇窗电机产品平台系列（578 / V28 / V29 / V30）"},
    {"id": "CustomerRequirement", "label_zh": "客户安全需求", "layer": "project", "parent_ids": [], "color": "#5b8ad6", "description": "客户产品安全标准清单条目"},
    {"id": "Document", "label_zh": "技术文档", "layer": "standard", "parent_ids": [], "color": "#7b4fb5", "description": "标准与企业规范的抽象基类"},
    {"id": "Standard", "label_zh": "国家标准", "layer": "standard", "parent_ids": ["Document"], "color": "#7b4fb5", "description": "国家/行业标准族"},
    {"id": "StandardVersion", "label_zh": "标准版本", "layer": "standard", "parent_ids": ["Document"], "color": "#8a5cc2", "description": "带发布年号的具体标准版本"},
    {"id": "EnterpriseStandard", "label_zh": "企业设计手册", "layer": "standard", "parent_ids": ["Document"], "color": "#9b6fd3", "description": "企业内部 DRB 设计规范手册"},
    {"id": "Clause", "label_zh": "规范条款", "layer": "standard", "parent_ids": [], "color": "#a882db", "description": "标准或企业手册中的具体章节/条款"},
    {"id": "ReferenceTable", "label_zh": "规范附表", "layer": "standard", "parent_ids": [], "color": "#b798e3", "description": "标准或 DRB 中的查表/参数表"},
    {"id": "Concept", "label_zh": "领域术语", "layer": "standard", "parent_ids": [], "color": "#6d5bd0", "description": "经标准化清洗与消歧的工程与国标术语"},
    {"id": "ReviewRule", "label_zh": "评审规则", "layer": "standard", "parent_ids": [], "color": "#6b3fa0", "description": "基于本体图模式的设计评审规则"},
    {"id": "Assembly", "label_zh": "总成", "layer": "product", "parent_ids": [], "color": "#267d53", "description": "由多个零件组成的装配总成（如各系列减速箱）"},
    {"id": "Part", "label_zh": "标准零件主类", "layer": "product", "parent_ids": [], "color": "#3a9a6b", "description": "跨系列复用的逻辑零件主定义"},
    {"id": "Gear", "label_zh": "齿轮/蜗杆", "layer": "product", "parent_ids": ["Part"], "color": "#2e8b5c", "description": "蜗杆、蜗轮/斜齿轮等传动件"},
    {"id": "Housing", "label_zh": "外壳/大壳", "layer": "product", "parent_ids": ["Part"], "color": "#45a677", "description": "电机金属大壳或塑料齿轮盒等壳体零件"},
    {"id": "SealingRing", "label_zh": "密封圈", "layer": "product", "parent_ids": ["Part"], "color": "#52b384", "description": "小 O 环、中 O 环等弹性体密封件"},
    {"id": "PartOccurrence", "label_zh": "装配实例位", "layer": "product", "parent_ids": [], "color": "#6ec29a", "description": "某系列总成 BOM 中的具体零件位置实例"},
    {"id": "PartVariant", "label_zh": "料号变体", "layer": "product", "parent_ids": [], "color": "#2f9e66", "description": "一图多料号场景下的具体变体（如短款/长款、不同供应商料号）"},
    {"id": "PartRevision", "label_zh": "零件版本", "layer": "product", "parent_ids": [], "color": "#4eb381", "description": "图纸描述的特定版本零件"},
    {"id": "Drawing", "label_zh": "工程图号", "layer": "drawing", "parent_ids": [], "color": "#1e7a75", "description": "2D 工程图纸主图号"},
    {"id": "DrawingRevision", "label_zh": "图纸版本", "layer": "drawing", "parent_ids": [], "color": "#2f8f8a", "description": "具体 2D/3D 版次的受控图纸快照"},
    {"id": "Sheet", "label_zh": "图页", "layer": "drawing", "parent_ids": [], "color": "#4da6a1", "description": "工程图纸中的物理页"},
    {"id": "FeatureOccurrence", "label_zh": "几何特征面", "layer": "drawing", "parent_ids": [], "color": "#2b8696", "description": "零件上的具体圆柱面、内孔、截面、卡扣或配合面"},
    {"id": "FunctionalRole", "label_zh": "功能角色", "layer": "drawing", "parent_ids": [], "color": "#3d9bb0", "description": "几何特征承担的功能定位（如动态密封面）"},
    {"id": "Annotation", "label_zh": "图面标注", "layer": "drawing", "parent_ids": [], "color": "#64b5c4", "description": "图栏单元格、尺寸文字或技术注记原始标注"},
    {"id": "Specification", "label_zh": "工程规范基类", "layer": "spec", "parent_ids": [], "color": "#b07d1a", "description": "材料、尺寸、表面、工艺要求的抽象基类"},
    {"id": "MaterialSpecification", "label_zh": "材料规范", "layer": "spec", "parent_ids": ["Specification"], "color": "#b07d1a", "description": "对零件规定的材料要求"},
    {"id": "MaterialGrade", "label_zh": "材料牌号", "layer": "spec", "parent_ids": [], "color": "#d4941e", "description": "受控材料牌号（NBR、POM、PBT+GF30%、BDJ3+ZM 等）"},
    {"id": "DimensionSpecification", "label_zh": "尺寸规格", "layer": "spec", "parent_ids": ["Specification"], "color": "#c78e22", "description": "名义尺寸、直径、跨距、壁厚或变体表尺寸"},
    {"id": "DimensionalTolerance", "label_zh": "尺寸公差", "layer": "spec", "parent_ids": ["Specification"], "color": "#deaa47", "description": "尺寸对应的上下偏差"},
    {"id": "SurfaceSpecification", "label_zh": "表面粗糙度", "layer": "spec", "parent_ids": ["Specification"], "color": "#a87014", "description": "表面粗糙度 Ra 及涂镀层厚度规格"},
    {"id": "ProcessRequirement", "label_zh": "工艺/试验要求", "layer": "spec", "parent_ids": ["Specification"], "color": "#966310", "description": "漏气试验、盐雾试验、硬度/拉伸/永久变形等工艺试验要求"},
    {"id": "HistoricalCase", "label_zh": "历史失效案例", "layer": "quality", "parent_ids": [], "color": "#c8553d", "description": "失效分析经验库与客诉案例"},
    {"id": "FailureMode", "label_zh": "标准失效模式", "layer": "quality", "parent_ids": [], "color": "#d96b52", "description": "标准化归类后的失效模式"},
    {"id": "FailureCause", "label_zh": "失效根因", "layer": "quality", "parent_ids": [], "color": "#e3846d", "description": "导致失效的设计/材料/工艺/模具原因"},
    {"id": "Control", "label_zh": "预防/整改措施", "layer": "quality", "parent_ids": [], "color": "#b5422a", "description": "针对失效模式的工程对策与经验沉淀"},
    {"id": "ECN", "label_zh": "工程变更单", "layer": "quality", "parent_ids": [], "color": "#993420", "description": "ECN 工程变更记录实体"},
]

RELATIONS = [
    {"id": "governsFamily", "label_zh": "覆盖产品系列", "domain": ["Project"], "range": ["ProductFamily"], "category": "governance", "description": "项目覆盖的产品系列"},
    {"id": "hasRequirement", "label_zh": "包含安全需求", "domain": ["Project"], "range": ["CustomerRequirement"], "category": "governance", "description": "项目关联的客户安全需求"},
    {"id": "referencesStandard", "label_zh": "引用国家标准", "domain": ["CustomerRequirement"], "range": ["StandardVersion"], "category": "governance", "description": "客户安全需求引用的国标版本"},
    {"id": "governedByStandard", "label_zh": "受控于企业手册", "domain": ["ProductFamily"], "range": ["EnterpriseStandard"], "category": "governance", "description": "产品系列受控于企业 DRB 设计手册"},
    {"id": "hasVersion", "label_zh": "包含版本", "domain": ["Standard"], "range": ["StandardVersion"], "category": "document", "description": "标准族到具体发布版本"},
    {"id": "containsClause", "label_zh": "包含条款", "domain": ["StandardVersion", "EnterpriseStandard"], "range": ["Clause"], "category": "document", "description": "文档到条款章节"},
    {"id": "containsSubclause", "label_zh": "包含子条款", "domain": ["Clause"], "range": ["Clause"], "category": "document", "description": "条款章节层级"},
    {"id": "definesConcept", "label_zh": "定义术语", "domain": ["Clause"], "range": ["Concept"], "category": "document", "description": "条款定义的标准术语"},
    {"id": "indexesReferenceTable", "label_zh": "包含附表", "domain": ["StandardVersion", "EnterpriseStandard"], "range": ["ReferenceTable"], "category": "document", "description": "文档包含的规范附表"},
    {"id": "assemblyForFamily", "label_zh": "所属系列总成", "domain": ["Assembly"], "range": ["ProductFamily"], "category": "product", "description": "减速箱总成对应的产品系列"},
    {"id": "belongsToFamily", "label_zh": "隶属产品系列", "domain": ["Part", "PartRevision", "HistoricalCase"], "range": ["ProductFamily"], "category": "product", "description": "零件/版本/案例所属的产品系列"},
    {"id": "hasPart", "label_zh": "总成包含部件位", "domain": ["Assembly"], "range": ["PartOccurrence"], "category": "product", "description": "总成 BOM 包含的零件实例位"},
    {"id": "instanceOfPart", "label_zh": "实例化零件主类", "domain": ["PartOccurrence"], "range": ["Part"], "category": "product", "description": "装配位实例归属的标准零件主类"},
    {"id": "hasVariant", "label_zh": "包含料号变体", "domain": ["Part", "PartRevision"], "range": ["PartVariant"], "category": "product", "description": "一图多料号拆分出的具体料号变体"},
    {"id": "hasPartRevision", "label_zh": "包含零件版本", "domain": ["Part"], "range": ["PartRevision"], "category": "product", "description": "零件到特定图纸受控版本"},
    {"id": "hasDrawingRevision", "label_zh": "包含图纸版本", "domain": ["Drawing"], "range": ["DrawingRevision"], "category": "drawing", "description": "图号到具体受控版次"},
    {"id": "describes", "label_zh": "描述零件版本", "domain": ["DrawingRevision"], "range": ["PartRevision"], "category": "drawing", "description": "图纸版本描述的零件版本"},
    {"id": "hasSheet", "label_zh": "包含图页", "domain": ["DrawingRevision"], "range": ["Sheet"], "category": "drawing", "description": "图纸包含的物理图页"},
    {"id": "hasAnnotation", "label_zh": "包含图面标注", "domain": ["Sheet"], "range": ["Annotation"], "category": "drawing", "description": "图页承载的图栏/注记标注"},
    {"id": "evidencesSpec", "label_zh": "标注支撑规格", "domain": ["Annotation"], "range": ["Specification"], "category": "drawing", "description": "原始图面标注支撑的规范化工程规格"},
    {"id": "hasFeature", "label_zh": "包含几何特征", "domain": ["Part", "PartRevision"], "range": ["FeatureOccurrence"], "category": "drawing", "description": "零件/版本包含的功能几何面"},
    {"id": "playsRole", "label_zh": "承担功能角色", "domain": ["FeatureOccurrence"], "range": ["FunctionalRole"], "category": "drawing", "description": "几何特征承担的功能角色（如动态密封面）"},
    {"id": "matesWith", "label_zh": "装配配合", "domain": ["FeatureOccurrence", "Part"], "range": ["FeatureOccurrence", "Part"], "category": "drawing", "description": "零件或特征之间的装配接触/配合关系"},
    {"id": "hasMaterialSpecification", "label_zh": "适用材料规范", "domain": ["Part", "PartOccurrence", "PartRevision"], "range": ["MaterialSpecification"], "category": "spec", "description": "零件/装配位/版本绑定的材料规范"},
    {"id": "specifiesGrade", "label_zh": "规定材料牌号", "domain": ["MaterialSpecification"], "range": ["MaterialGrade"], "category": "spec", "description": "材料规范指向的受控牌号"},
    {"id": "specificationForFamily", "label_zh": "规范适用系列", "domain": ["MaterialSpecification"], "range": ["ProductFamily"], "category": "spec", "description": "企业规范规定的适用产品系列"},
    {"id": "hasDimensionSpecification", "label_zh": "包含尺寸规格", "domain": ["PartRevision", "PartVariant", "FeatureOccurrence"], "range": ["DimensionSpecification"], "category": "spec", "description": "零件/变体/特征上的尺寸规格"},
    {"id": "appliesToDimension", "label_zh": "约束尺寸公差", "domain": ["DimensionalTolerance"], "range": ["DimensionSpecification"], "category": "spec", "description": "公差作用于具体尺寸规格"},
    {"id": "hasSurfaceSpecification", "label_zh": "规定表面粗糙度", "domain": ["FeatureOccurrence", "PartRevision"], "range": ["SurfaceSpecification"], "category": "spec", "description": "特征面或零件的表面粗糙度/镀层要求"},
    {"id": "requiresProcess", "label_zh": "要求工艺/试验", "domain": ["PartRevision", "Part"], "range": ["ProcessRequirement"], "category": "spec", "description": "零件必须满足的工艺或验证试验要求"},
    {"id": "derivedFrom", "label_zh": "源自依据条款", "domain": ["ReviewRule"], "range": ["Clause", "CustomerRequirement", "HistoricalCase", "ProcessRequirement"], "category": "rule", "description": "评审规则的知识出处"},
    {"id": "appliesToFamily", "label_zh": "规则适用系列", "domain": ["ReviewRule"], "range": ["ProductFamily"], "category": "rule", "description": "规则适用的产品系列"},
    {"id": "appliesToPart", "label_zh": "规则约束零件", "domain": ["ReviewRule"], "range": ["Part", "FeatureOccurrence"], "category": "rule", "description": "规则约束的目标零件类或功能面"},
    {"id": "checksMaterialGrade", "label_zh": "规则校验牌号", "domain": ["ReviewRule"], "range": ["MaterialGrade"], "category": "rule", "description": "材料规则期望的受控材料牌号"},
    {"id": "verifiedPass", "label_zh": "推理评审通过", "domain": ["ReviewRule"], "range": ["PartRevision"], "category": "inference", "description": "本体图模式推理自动判定通过（PASS）"},
    {"id": "verifiedNotApplicable", "label_zh": "推理判定不适用", "domain": ["ReviewRule"], "range": ["PartRevision"], "category": "inference", "description": "本体类推理判定不适用"},
    {"id": "blockedMissingEvidence", "label_zh": "缺证阻断待补", "domain": ["ReviewRule"], "range": ["Part", "PartRevision", "FeatureOccurrence"], "category": "inference", "description": "缺少实图/装配/试验报告，保守阻断为 UNKNOWN"},
    {"id": "prohibitsMaterial", "label_zh": "历史失效禁用材料", "domain": ["Part"], "range": ["MaterialGrade"], "category": "inference", "description": "由历史失效案例推理出的材料禁忌警告"},
    {"id": "documents", "label_zh": "记录失效模式", "domain": ["HistoricalCase"], "range": ["FailureMode"], "category": "quality", "description": "历史案例对应的标准化失效模式"},
    {"id": "hasCause", "label_zh": "失效根因", "domain": ["FailureMode"], "range": ["FailureCause"], "category": "quality", "description": "失效模式对应的根本原因"},
    {"id": "mitigates", "label_zh": "对策缓解失效", "domain": ["Control"], "range": ["FailureMode"], "category": "quality", "description": "工程对策缓解的失效模式"},
    {"id": "affectsPart", "label_zh": "影响零件", "domain": ["HistoricalCase", "FailureCause"], "range": ["Part", "FeatureOccurrence"], "category": "quality", "description": "失效涉及的零件或功能面"},
    {"id": "relatesToMaterial", "label_zh": "涉及失效材料", "domain": ["FailureCause", "Control"], "range": ["MaterialGrade"], "category": "quality", "description": "根因或整改措施涉及的材料牌号"},
    {"id": "verifiedByECN", "label_zh": "变更单闭环", "domain": ["HistoricalCase", "Control"], "range": ["ECN"], "category": "quality", "description": "由工程变更单 ECN 固化整改"},
]

TERM_NORMALIZATIONS = {
    "JC-FULL-TERM-EMC-3-6": {"label": "输入输出特性", "aliases": ["input & output characteristics"]},
    "JC-FULL-TERM-EMC-3-9": {"label": "30 分钟持续转矩", "aliases": ["30 min continuous torque"]},
    "JC-FULL-TERM-EMC-3-10": {"label": "30 分钟持续功率", "aliases": ["30 min continuous power"]},
    "JC-FULL-TERM-IP-3-3": {"label": "防护等级", "aliases": ["degree of protection"]},
    "JC-FULL-TERM-IP-3-4": {"label": "IP 代码", "aliases": ["IP code", "外壳防护等级代码"]},
    "JC-FULL-TERM-IP-3-5": {"label": "危险部件", "aliases": ["hazardous part"]},
    "JC-FULL-TERM-IP-3-10": {"label": "外壳开口 (GB/T 4208)", "aliases": ["opening (enclosure)", "外壳开口"]},
    "JC-FULL-TERM-PINCH-3-7": {"label": "敞篷车", "aliases": ["convertible car"]},
    "JC-FULL-TERM-PINCH-3-8": {"label": "活顶汽车", "aliases": ["vehicle with opening roof"]},
    "JC-FULL-TERM-PINCH-3-9": {"label": "折叠座椅", "aliases": ["folding (tip-up) seat"]},
    "JC-FULL-TERM-PINCH-3-11": {"label": "保护系统的型式", "aliases": ["type of a protective system"]},
    "JC-FULL-TERM-PINCH-3-15": {"label": "车窗开口 (GB 11552)", "aliases": ["opening (power-operated window)", "车窗开口"]},
    "JC-FULL-TERM-PINCH-3-16": {"label": "钥匙", "aliases": ["key"]},
}

TEXT_CLEANUPS = [
    ("试具进人", "试具进入"),
    ("固体异物进人", "固体异物进入"),
    ("水进人", "水进入"),
    ("进人外壳", "进入外壳"),
    ("来椧验", "来检验"),
    ("危險部件", "危险部件"),
    ("活T页汽车", "活顶汽车"),
    ("敞蓬车", "敞篷车"),
    ("敞蓬顶盖", "敞篷顶盖"),
    ("type忒 a protective system", "type of a protective system"),
    ("MI类车辆", "M1类车辆"),
    ("CIEC 826一03一12 ]", "[IEC 826-03-12]"),
    ("CIEC 826 ． 03 ． 05」", "[IEC 826-03-05]"),
]


def clean_text(text: str) -> str:
    for old, new in TEXT_CLEANUPS:
        text = text.replace(old, new)
    return text


def build():
    src_sources = load_json(SRC_ROOT / "knowledge" / "sources.json")
    src_notes = {r["rule_id"]: r for r in load_json(SRC_ROOT / "knowledge" / "rule_notes.json")["rules"]}
    src_cases = load_json(SRC_ROOT / "knowledge" / "historical_cases.json")["cases"]
    full_ont = load_json(SRC_ROOT / "全文规则" / "本体与实例.json")

    evidence_index = {e["id"]: e for e in src_sources["evidence"]}
    source_index = {s["id"]: s for s in src_sources["sources"]}

    entities: dict[str, dict] = {}
    edges: list[dict] = []
    edge_keys: set[tuple[str, str, str]] = set()

    def add_entity(
        eid: str,
        class_id: str,
        label: str,
        *,
        origin: str = "confirmed",
        aliases: list[str] | None = None,
        attributes: dict | None = None,
        evidence_refs: list[str] | None = None,
    ):
        if eid in entities:
            cur = entities[eid]
            for a in aliases or []:
                if a not in cur["aliases"]:
                    cur["aliases"].append(a)
            for ev in evidence_refs or []:
                if ev not in cur["evidence_refs"]:
                    cur["evidence_refs"].append(ev)
            if attributes:
                cur["attributes"].update(attributes)
            return
        entities[eid] = {
            "id": eid,
            "class_id": class_id,
            "label": label,
            "aliases": list(aliases or []),
            "origin": origin,
            "attributes": dict(attributes or {}),
            "evidence_refs": list(evidence_refs or []),
        }

    def add_edge(
        subj: str,
        pred: str,
        obj: str,
        *,
        origin: str = "fact",
        validation_status: str = "CONFIRMED",
        evidence_refs: list[str] | None = None,
        rule_id: str | None = None,
        note: str = "",
    ):
        key = (subj, pred, obj)
        if key in edge_keys:
            return
        edge_keys.add(key)
        edges.append(
            {
                "id": f"E-{len(edges)+1:04d}",
                "subject_id": subj,
                "predicate_id": pred,
                "object_id": obj,
                "origin": origin,
                "validation_status": validation_status,
                "evidence_refs": list(evidence_refs or []),
                "rule_id": rule_id,
                "note": note,
            }
        )

    # --- A. Project, Families, Enterprise Standard & National Standards ---
    add_entity(
        "JC-PROJ-POC", "Project", "精成电机研发设计评审项目",
        origin="confirmed",
        attributes={"client": "宁波精成电机有限公司", "product": "汽车玻璃升降器摇窗电机"},
        evidence_refs=["JC-EV-SAFETY-VERSION"],
    )

    for fid, flabel, faliases, fevs in [
        ("JC-FAMILY-578", "578 系列", ["578", "PW578"], ["JC-EV-DRB-VERSION"]),
        ("JC-FAMILY-V28", "V28 系列", ["V28"], ["JC-EV-DRB-MATERIAL", "JC-EV-SMALL-ID"]),
        ("JC-FAMILY-V29", "V29 系列", ["V29"], ["JC-EV-HISTORY-10"]),
        ("JC-FAMILY-V30", "V30 系列", ["V30"], ["JC-EV-DRB-VERSION"]),
    ]:
        add_entity(fid, "ProductFamily", flabel, origin="confirmed", aliases=faliases, evidence_refs=fevs)
        add_edge("JC-PROJ-POC", "governsFamily", fid, origin="ontology", evidence_refs=fevs, note="项目覆盖的产品平台系列")

    add_entity(
        "JC-ESTD-DRB", "EnterpriseStandard", "摇窗电机设计手册 DRB-减速箱",
        origin="confirmed", aliases=["QMS-MI164-01", "DRB-减速箱"],
        attributes={
            "doc_code": "QMS-MI164-01",
            "version": "A2-history (封面印 A0 / 修订记录 A2 2026-09-15)",
            "paragraphs": 619,
            "embedded_images": 54,
            "toc_gaps": 26,
        },
        evidence_refs=["JC-EV-DRB-VERSION", "JC-EV-DRB-COVER"],
    )
    for fid in ("JC-FAMILY-578", "JC-FAMILY-V28", "JC-FAMILY-V30"):
        add_edge(fid, "governedByStandard", "JC-ESTD-DRB", origin="ontology", evidence_refs=["JC-EV-DRB-VERSION"], note="DRB 规范覆盖 578/V28/V30 三系列减速箱")

    stds = [
        ("EMC", "电动汽车用驱动电机系统", "GB/T 18488-2024", "电磁兼容 (EMC)", "JC-EV-EMC-SCOPE", "JC-EV-SAFETY-EMC", 47, 358, "原生文字 PDF；摇窗电机适用性待确认"),
        ("TOX", "汽车禁用物质要求", "GB/T 30512-2014", "汽车禁用物质", "JC-EV-TOX-SCOPE", "JC-EV-SAFETY-TOX", 7, 34, "原生文字 PDF；6类物质限值 Pb/Hg/CrVI/PBB/PBDE≤0.1%, Cd≤0.01%"),
        ("IP", "外壳防护等级 (IP 代码)", "GB/T 4208-2017", "外壳防护等级", "JC-EV-IP-SCOPE", "JC-EV-SAFETY-IP", 36, 99, "扫描件 PDF (IEC 60529:2013 IDT)"),
        ("PINCH", "乘用车内部凸出物", "GB 11552-2009", "电动车窗防夹", "JC-EV-PINCH-SCOPE", "JC-EV-SAFETY-PINCH", 30, 156, "扫描件 PDF；4~200mm 夹紧力≤100N，自动回缩"),
    ]
    for code, title, ver, req_label, ev_std, ev_req, pages, clause_cnt, desc in stds:
        add_entity(f"JC-STD-{code}", "Standard", title, origin="confirmed", attributes={"standard_code": ver.split("-")[0]}, evidence_refs=[ev_std])
        add_entity(
            f"JC-SRC-{code}", "StandardVersion", ver,
            origin="confirmed", attributes={"title": title, "pdf_pages": pages, "clauses_indexed": clause_cnt, "summary": desc},
            evidence_refs=[ev_std],
        )
        add_edge(f"JC-STD-{code}", "hasVersion", f"JC-SRC-{code}", origin="fact", evidence_refs=[ev_std])
        add_entity(
            f"JC-REQ-{code}", "CustomerRequirement", f"客户安全项：{req_label}",
            origin="confirmed", attributes={"checklist_source": "02-产品安全标准规则要求清单.xlsx (A0)", "topic": req_label},
            evidence_refs=[ev_req],
        )
        add_edge("JC-PROJ-POC", "hasRequirement", f"JC-REQ-{code}", origin="ontology", evidence_refs=[ev_req])
        add_edge(f"JC-REQ-{code}", "referencesStandard", f"JC-SRC-{code}", origin="ontology", evidence_refs=[ev_req, ev_std])

    key_clauses = [
        ("JC-CLAUSE-DRB-5.1.3.1", "JC-ESTD-DRB", "DRB §5.1.3.1 齿轮盒材料", "578/V28/V30 齿轮盒材料：PBT+GF30%", ["JC-EV-DRB-GEARBOX"]),
        ("JC-CLAUSE-DRB-5.1.5.3", "JC-ESTD-DRB", "DRB §5.1.5.3 轴间中心距", "▲轴间尺寸 33.6±0.05 mm（特殊特性）", ["JC-EV-DRB-CENTER"]),
        ("JC-CLAUSE-DRB-5.2.12", "JC-ESTD-DRB", "DRB §5.2.12 斜齿轮/蜗杆材料", "578 斜齿轮 PA66+GF15%，V28/V30 斜齿轮 POM；三系列蜗杆 S20C", ["JC-EV-DRB-GEAR-FIT"]),
        ("JC-CLAUSE-DRB-5.2.14.2", "JC-ESTD-DRB", "DRB §5.2.14.2 斜齿轮与小O环配合", "定义斜齿轮内孔与小O防水圈压缩量公差及同轴度", ["JC-EV-DRB-GEAR-FIT"]),
        ("JC-CLAUSE-DRB-5.7.2.2", "JC-ESTD-DRB", "DRB §5.7.2.2 密封圈材料", "578、V28 密封圈材料：NBR（丁腈橡胶）", ["JC-EV-DRB-MATERIAL", "JC-EV-DRB-NBR"]),
        ("JC-CLAUSE-DRB-5.7.4", "JC-ESTD-DRB", "DRB §5.7.4 O形圈预拉伸与压缩率", "预拉伸率 y% min=0%，内径4.87~13.2mm max=8%，14~38.7mm max=6%", ["JC-EV-DRB-STRETCH", "JC-EV-DRB-COMPRESSION"]),
        ("JC-CLAUSE-EMC-5.5", "JC-SRC-EMC", "GB/T 18488 §5.5 电磁兼容", "5.5.1 辐射发射、5.5.2 辐射抗扰度、5.5.3 电源线瞬态传导抗扰度", ["JC-EV-EMC-TX", "JC-EV-EMC-RX", "JC-EV-EMC-TRANSIENT"]),
        ("JC-CLAUSE-TOX-4.2", "JC-SRC-TOX", "GB/T 30512 §4.2 禁用物质限量", "均质材料中 Pb/Hg/Cr(VI)/PBB/PBDE ≤0.1%，Cd ≤0.01%", ["JC-EV-TOX-LIMIT"]),
        ("JC-CLAUSE-TOX-ANNEXA", "JC-SRC-TOX", "GB/T 30512 附录A 豁免表", "表 A.1 豁免项（含 15.电机碳刷）及在生产车顺延2年注记", ["JC-EV-TOX-ANNEX", "JC-EV-TOX-ANNEX-NOTE"]),
        ("JC-CLAUSE-IP-4-6-14", "JC-SRC-IP", "GB/T 4208 §4/5/6/14 IP防护试验", "IP 代码定义、防尘防异物与防水型式试验及接受条件", ["JC-EV-IP-CODE", "JC-EV-IP-WATER", "JC-EV-IP-ACCEPT"]),
        ("JC-CLAUSE-PINCH-4.8.3", "JC-SRC-PINCH", "GB 11552 §4.8.3 电动车窗防夹", "开口 4~200mm 夹紧力 ≤100N 前自动回缩，刚度 10±0.5 N/mm", ["JC-EV-PINCH-FORCE", "JC-EV-PINCH-RETURN", "JC-EV-PINCH-METHOD"]),
    ]
    for cid, parent_doc, clabel, ctext, cevs in key_clauses:
        add_entity(cid, "Clause", clabel, origin="confirmed", attributes={"summary": ctext}, evidence_refs=cevs)
        add_edge(parent_doc, "containsClause", cid, origin="fact", evidence_refs=cevs)

    # --- B. Material Grades ---
    materials = [
        ("JC-MAT-NBR", "NBR (丁腈橡胶)", ["NBR", "丁腈橡胶", "丁晴橡胶"], {"family": "弹性体橡胶", "note": "耐油性、耐老化与气密性优良，V28/578 密封圈与改版缓冲件指定材料"}, ["JC-EV-DRB-NBR", "JC-EV-SMALL-MAT", "JC-EV-MID-MAT"]),
        ("JC-MAT-BDJ3-ZM", "BDJ3+ZM (镀锌铝镁钢板)", ["BDJ3+ZM"], {"family": "金属板材", "thickness": "t=1.8±0.13 mm", "coating": "镀层 ≥7μm，盐雾 216h 无红锈"}, ["JC-EV-HOUSING-MAT", "JC-EV-HOUSING-COAT"]),
        ("JC-MAT-PBT-GF30", "PBT+GF30% (玻纤增强PBT)", ["PBT+GF30%"], {"family": "工程塑料", "usage": "578 / V28 / V30 塑料齿轮盒指定材料"}, ["JC-EV-DRB-GEARBOX"]),
        ("JC-MAT-POM", "POM (聚甲醛)", ["POM"], {"family": "工程塑料", "usage": "V28 / V30 斜齿轮指定材料"}, ["JC-EV-DRB-GEAR-FIT"]),
        ("JC-MAT-PA66-GF15", "PA66+GF15% (玻纤尼龙)", ["PA66+GF15%", "PA66"], {"family": "工程塑料", "usage": "578 斜齿轮指定材料（具有吸水性，需控齿厚）"}, ["JC-EV-DRB-VERSION"]),
        ("JC-MAT-S20C", "S20C (碳素结构钢)", ["S20C"], {"family": "碳钢", "usage": "578 / V28 / V30 蜗杆指定材料"}, ["JC-EV-DRB-VERSION"]),
        ("JC-MAT-EPDM", "EPDM (三元乙丙橡胶)", ["EPDM"], {"family": "弹性体橡胶", "risk": "与油脂不兼容导致遇油膨胀、电机轴向阻力大无法起动"}, ["JC-EV-HISTORY-11"]),
    ]
    for mid, mlabel, mali, mattr, mevs in materials:
        add_entity(mid, "MaterialGrade", mlabel, origin="confirmed", aliases=mali, attributes=mattr, evidence_refs=mevs)

    # --- C. Master Parts ---
    master_parts = [
        ("JC-PART-GEARBOX-HOUSING", "Housing", "齿轮盒 (塑料壳体)", ["齿轮盒"], {"role": "容纳蜗轮蜗杆与轴承，保证 33.6±0.05 轴间中心距"}),
        ("JC-PART-WORM", "Gear", "蜗杆", ["蜗杆"], {"role": "主动传动件，与蜗轮啮合实现减速与反向自锁"}),
        ("JC-PART-HELICAL-GEAR", "Gear", "斜齿轮 / 蜗轮", ["斜齿轮", "蜗轮"], {"role": "从动啮合件，与小O环/中O环配合密封"}),
        ("JC-PART-SEALING-RING", "SealingRing", "O形密封圈 (主类)", ["密封圈", "防水圈", "O形密封圈"], {"role": "装于上盖、斜齿轮与齿轮盒间实现防水气密"}),
        ("JC-PART-SMALL", "SealingRing", "V28 小 O 环", ["V28-小O环", "小O防水圈"], {"part_codes": ["206105AA", "206105BA"], "drawing_no": "DW206105"}),
        ("JC-PART-MID", "SealingRing", "中 O 环", ["中O环", "206126A"], {"part_codes": ["206126A"], "drawing_no": "DW206126"}),
        ("JC-PART-HOUSING", "Housing", "V28 金属大壳", ["V28大壳", "电机大壳"], {"part_codes": ["303101A", "303102A"], "drawing_no": "DW303101", "note": "金属冲压电机壳，不同于塑料齿轮盒"}),
        ("JC-PART-BEARING-HOLDER", "Part", "轴承固定座", ["轴承固定座"], {}),
        ("JC-PART-BUFFER", "Part", "橡胶缓冲件 (缓冲柱/缓冲块)", ["缓冲柱", "缓冲块"], {"note": "578 用缓冲块，V28/V30 用缓冲柱"}),
        ("JC-PART-BRAKE", "Part", "刹车片", ["刹车片"], {}),
        ("JC-PART-COVER", "Part", "减速箱上盖", ["上盖"], {}),
        ("JC-PART-MEMBRANE", "Part", "半透膜", ["半透膜"], {}),
        ("JC-PART-OUTPUT-PLATE", "Part", "出力板", ["出力板"], {}),
        ("JC-PART-OUTPUT-SHAFT", "Part", "出力轴", ["出力轴"], {}),
        ("JC-PART-BEARING", "Part", "轴承 / 含油轴承", ["轴承", "含油轴承"], {}),
        ("JC-PART-SMALL-HOUSING", "Housing", "K模小壳 (连接器壳)", ["K模小壳", "小壳"], {}),
    ]
    for pid, pcls, plabel, pali, pattr in master_parts:
        add_entity(pid, pcls, plabel, origin="confirmed", aliases=pali, attributes=pattr, evidence_refs=["JC-EV-DRB-RING-FUNCTION"])

    add_edge("JC-PART-SMALL", "belongsToFamily", "JC-FAMILY-V28", origin="ontology", evidence_refs=["JC-EV-SMALL-ID"])
    add_edge("JC-PART-MID", "belongsToFamily", "JC-FAMILY-V28", origin="ontology", validation_status="CANDIDATE", evidence_refs=["JC-EV-HISTORY-7", "JC-EV-MID-ID"], note="据失效库 JC-CASE-07 及装配需求关联 V28 系列（以 BOM 终审为准）")
    add_edge("JC-PART-HOUSING", "belongsToFamily", "JC-FAMILY-V28", origin="ontology", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-PART-SMALL-HOUSING", "belongsToFamily", "JC-FAMILY-V28", origin="extracted", evidence_refs=["JC-EV-HISTORY-6"])

    # --- D. Assemblies & PartOccurrences ---
    part_label_to_master = {
        "齿轮盒": "JC-PART-GEARBOX-HOUSING",
        "蜗杆": "JC-PART-WORM",
        "蜗轮": "JC-PART-HELICAL-GEAR",
        "出力板": "JC-PART-OUTPUT-PLATE",
        "缓冲块": "JC-PART-BUFFER",
        "缓冲柱": "JC-PART-BUFFER",
        "上盖": "JC-PART-COVER",
        "密封圈": "JC-PART-SEALING-RING",
        "轴承固定座": "JC-PART-BEARING-HOLDER",
        "半透膜": "JC-PART-MEMBRANE",
        "刹车片": "JC-PART-BRAKE",
        "含油轴承": "JC-PART-BEARING",
        "轴承": "JC-PART-BEARING",
        "出力轴": "JC-PART-OUTPUT-SHAFT",
    }
    asm_map = [
        ("JC-ASM-GEARBOX-578", "578 系列减速箱总成", "JC-FAMILY-578", "JC-FULL-DRB-ASSEMBLY-578"),
        ("JC-ASM-GEARBOX-V28", "V28 系列减速箱总成", "JC-FAMILY-V28", "JC-FULL-DRB-ASSEMBLY-V28"),
        ("JC-ASM-GEARBOX-V30", "V30 系列减速箱总成", "JC-FAMILY-V30", "JC-FULL-DRB-ASSEMBLY-V30"),
    ]
    full_entities_by_id = {e["id"]: e for e in full_ont["entities"]}

    for asm_id, asm_label, fam_id, src_asm_id in asm_map:
        add_entity(asm_id, "Assembly", asm_label, origin="confirmed", evidence_refs=["JC-EV-DRB-VERSION"])
        add_edge(asm_id, "assemblyForFamily", fam_id, origin="fact", evidence_refs=["JC-EV-DRB-VERSION"])
        for rel in full_ont["relationships"]:
            if rel["subject_id"] == src_asm_id and rel["predicate_id"] == "hasPart":
                src_occ = full_entities_by_id[rel["object_id"]]
                lbl = src_occ["label"]
                master_id = part_label_to_master.get(lbl)
                if not master_id:
                    master_id = f"JC-PART-STD-{lbl}"
                    add_entity(master_id, "Part", lbl, origin="structured", evidence_refs=["JC-EV-DRB-VERSION"])
                occ_id = src_occ["id"].replace("JC-FULL-DRB-ASSEMBLY-", "JC-OCC-")
                add_entity(
                    occ_id, "PartOccurrence", f"{fam_id.replace('JC-FAMILY-','')}·{lbl}",
                    origin="structured", attributes={"bom_role": lbl, "series": fam_id.replace("JC-FAMILY-", "")},
                    evidence_refs=["JC-EV-DRB-VERSION"],
                )
                add_edge(asm_id, "hasPart", occ_id, origin="fact", evidence_refs=["JC-EV-DRB-VERSION"])
                add_edge(occ_id, "instanceOfPart", master_id, origin="ontology", evidence_refs=["JC-EV-DRB-VERSION"])

    add_edge("JC-OCC-V28-P09", "instanceOfPart", "JC-PART-SMALL", origin="ontology", evidence_refs=["JC-EV-SMALL-ID", "JC-EV-DRB-RING-TYPE"], note="V28 减速箱密封圈位实例化小 O 环")
    add_edge("JC-OCC-V28-P09", "instanceOfPart", "JC-PART-MID", origin="ontology", validation_status="CANDIDATE", evidence_refs=["JC-EV-MID-ID", "JC-EV-HISTORY-7"], note="V28 减速箱密封圈位包含斜齿轮处中 O 环")

    # --- E. DRB Material Specifications ---
    drb_matspecs = [
        ("JC-SPEC-DRB-578-GEARBOX", "DRB 578齿轮盒材料规范", "JC-MAT-PBT-GF30", ["JC-FAMILY-578"], "JC-PART-GEARBOX-HOUSING", ["JC-OCC-578-P01"], ["JC-EV-DRB-GEARBOX"]),
        ("JC-SPEC-DRB-V28-GEARBOX", "DRB V28齿轮盒材料规范", "JC-MAT-PBT-GF30", ["JC-FAMILY-V28"], "JC-PART-GEARBOX-HOUSING", ["JC-OCC-V28-P01"], ["JC-EV-DRB-GEARBOX"]),
        ("JC-SPEC-DRB-V30-GEARBOX", "DRB V30齿轮盒材料规范", "JC-MAT-PBT-GF30", ["JC-FAMILY-V30"], "JC-PART-GEARBOX-HOUSING", ["JC-OCC-V30-P01"], ["JC-EV-DRB-GEARBOX"]),
        ("JC-SPEC-DRB-578-GEAR", "DRB 578斜齿轮材料规范", "JC-MAT-PA66-GF15", ["JC-FAMILY-578"], "JC-PART-HELICAL-GEAR", ["JC-OCC-578-P03"], ["JC-EV-DRB-VERSION"]),
        ("JC-SPEC-DRB-V28-GEAR", "DRB V28斜齿轮材料规范", "JC-MAT-POM", ["JC-FAMILY-V28"], "JC-PART-HELICAL-GEAR", ["JC-OCC-V28-P03"], ["JC-EV-DRB-VERSION"]),
        ("JC-SPEC-DRB-V30-GEAR", "DRB V30斜齿轮材料规范", "JC-MAT-POM", ["JC-FAMILY-V30"], "JC-PART-HELICAL-GEAR", ["JC-OCC-V30-P03"], ["JC-EV-DRB-VERSION"]),
        ("JC-SPEC-DRB-ALL-WORM", "DRB 578/V28/V30蜗杆材料规范", "JC-MAT-S20C", ["JC-FAMILY-578", "JC-FAMILY-V28", "JC-FAMILY-V30"], "JC-PART-WORM", ["JC-OCC-578-P02", "JC-OCC-V28-P02", "JC-OCC-V30-P02"], ["JC-EV-DRB-VERSION"]),
        ("JC-SPEC-DRB-578-SEAL", "DRB 578密封圈材料规范", "JC-MAT-NBR", ["JC-FAMILY-578"], "JC-PART-SEALING-RING", ["JC-OCC-578-P07"], ["JC-EV-DRB-MATERIAL"]),
        ("JC-SPEC-DRB-V28-SEAL", "DRB V28密封圈材料规范", "JC-MAT-NBR", ["JC-FAMILY-V28"], "JC-PART-SEALING-RING", ["JC-OCC-V28-P09"], ["JC-EV-DRB-MATERIAL"]),
    ]
    for sid, slabel, mat_id, fams, master_part, occs, sevs in drb_matspecs:
        add_entity(sid, "MaterialSpecification", slabel, origin="confirmed", evidence_refs=sevs)
        add_edge(sid, "specifiesGrade", mat_id, origin="fact", evidence_refs=sevs)
        for fam in fams:
            add_edge(sid, "specificationForFamily", fam, origin="fact", evidence_refs=sevs)
        add_edge(master_part, "hasMaterialSpecification", sid, origin="ontology", evidence_refs=sevs)
        for occ in occs:
            add_edge(occ, "hasMaterialSpecification", sid, origin="ontology", evidence_refs=sevs)

    # --- F. Three Customer Drawings, Variants, Sheets, Annotations, Features, Dimensions & Process Specs ---
    # 1) Small O-ring DW206105 2D 1.5
    add_entity("JC-DRAW-SMALL", "Drawing", "图纸 DW206105", attributes={"drawing_no": "DW206105"}, evidence_refs=["JC-EV-SMALL-ID"])
    add_entity("JC-DWREV-SMALL", "DrawingRevision", "DW206105 (2D 1.5)", attributes={"rev_2d": "1.5", "rev_3d": "1.3", "date": "2024.09.20", "projection": "第3角法 AS 1100"}, evidence_refs=["JC-EV-SMALL-ID", "JC-EV-SMALL-REV"])
    add_entity("JC-SHEET-SMALL", "Sheet", "DW206105 第1页", attributes={"size": "A2", "scale": "8:1"}, evidence_refs=["JC-EV-SMALL-ID"])
    add_entity("JC-PARTREV-SMALL", "PartRevision", "V28 小 O 环 · Rev 1.5", attributes={"general_tol": "±0.1 mm"}, evidence_refs=["JC-EV-SMALL-ID"])
    add_entity("JC-VAR-206105AA", "PartVariant", "料号 206105AA (供方 L043)", origin="extracted", attributes={"code": "206105AA", "supplier_code": "L043", "legacy_code": "206105B"}, evidence_refs=["JC-EV-SMALL-CODES"])
    add_entity("JC-VAR-206105BA", "PartVariant", "料号 206105BA (供方 L088)", origin="extracted", attributes={"code": "206105BA", "supplier_code": "L088", "legacy_code": "206105A"}, evidence_refs=["JC-EV-SMALL-CODES"])
    add_entity("JC-SPEC-SMALL", "MaterialSpecification", "DW206105 图栏材料规范", evidence_refs=["JC-EV-SMALL-MAT"])
    add_entity("JC-ANN-SMALL", "Annotation", "图栏 MATERIAL: NBR", attributes={"raw_text": "NBR", "bbox": [692, 485, 818, 511]}, evidence_refs=["JC-EV-SMALL-MAT"])
    add_entity("JC-FEAT-SMALL-SECTION", "FeatureOccurrence", "小O环圆截面 (A-A)", origin="extracted", attributes={"view": "A-A 8:1"}, evidence_refs=["JC-EV-SMALL-DIM"])
    add_entity("JC-FEAT-SMALL-INNER", "FeatureOccurrence", "小O环内径配合面", origin="extracted", attributes={"view": "A-A 8:1", "note": "原图7.40±0.15未印Ø，待确认装配自由内径口径"}, evidence_refs=["JC-EV-SMALL-DIM"])
    add_entity("JC-DIM-SMALL-SECTION", "DimensionSpecification", "小O环线径 Ø2.00 mm", attributes={"nominal": 2.00, "unit": "mm", "type": "diameter"}, evidence_refs=["JC-EV-SMALL-DIM"])
    add_entity("JC-TOL-SMALL-SECTION", "DimensionalTolerance", "公差 ±0.05 mm", attributes={"upper": "+0.05", "lower": "-0.05", "unit": "mm"}, evidence_refs=["JC-EV-SMALL-DIM"])
    add_entity("JC-DIM-SMALL-SPAN", "DimensionSpecification", "小O环内侧跨距 7.40 mm", attributes={"nominal": 7.40, "unit": "mm", "type": "nominal_span"}, evidence_refs=["JC-EV-SMALL-DIM"])
    add_entity("JC-TOL-SMALL-SPAN", "DimensionalTolerance", "公差 ±0.15 mm", attributes={"upper": "+0.15", "lower": "-0.15", "unit": "mm"}, evidence_refs=["JC-EV-SMALL-DIM"])
    add_entity("JC-PROC-SMALL-MECH", "ProcessRequirement", "小O环硬度/拉伸性能要求", origin="extracted", attributes={"hardness": "IRHD M法 58.5~68.3 (目标 64.0)", "tensile_100pct": "7.4N min", "tear_force": "36.3N min"}, evidence_refs=["JC-EV-SMALL-ID"])

    add_edge("JC-DRAW-SMALL", "hasDrawingRevision", "JC-DWREV-SMALL", origin="fact", evidence_refs=["JC-EV-SMALL-ID"])
    add_edge("JC-DWREV-SMALL", "describes", "JC-PARTREV-SMALL", origin="fact", evidence_refs=["JC-EV-SMALL-ID"])
    add_edge("JC-DWREV-SMALL", "hasSheet", "JC-SHEET-SMALL", origin="fact", evidence_refs=["JC-EV-SMALL-ID"])
    add_edge("JC-PART-SMALL", "hasPartRevision", "JC-PARTREV-SMALL", origin="fact", evidence_refs=["JC-EV-SMALL-ID"])
    add_edge("JC-PARTREV-SMALL", "belongsToFamily", "JC-FAMILY-V28", origin="ontology", evidence_refs=["JC-EV-SMALL-ID"])
    add_edge("JC-PARTREV-SMALL", "hasVariant", "JC-VAR-206105AA", origin="extracted", evidence_refs=["JC-EV-SMALL-CODES"])
    add_edge("JC-PARTREV-SMALL", "hasVariant", "JC-VAR-206105BA", origin="extracted", evidence_refs=["JC-EV-SMALL-CODES"])
    add_edge("JC-PARTREV-SMALL", "hasMaterialSpecification", "JC-SPEC-SMALL", origin="fact", evidence_refs=["JC-EV-SMALL-MAT"])
    add_edge("JC-SPEC-SMALL", "specifiesGrade", "JC-MAT-NBR", origin="fact", validation_status="DERIVED", evidence_refs=["JC-EV-SMALL-MAT"])
    add_edge("JC-SHEET-SMALL", "hasAnnotation", "JC-ANN-SMALL", origin="ontology", evidence_refs=["JC-EV-SMALL-MAT"])
    add_edge("JC-ANN-SMALL", "evidencesSpec", "JC-SPEC-SMALL", origin="ontology", evidence_refs=["JC-EV-SMALL-MAT"])
    add_edge("JC-PARTREV-SMALL", "hasFeature", "JC-FEAT-SMALL-SECTION", origin="ontology", evidence_refs=["JC-EV-SMALL-DIM"])
    add_edge("JC-PARTREV-SMALL", "hasFeature", "JC-FEAT-SMALL-INNER", origin="ontology", evidence_refs=["JC-EV-SMALL-DIM"])
    add_edge("JC-FEAT-SMALL-SECTION", "hasDimensionSpecification", "JC-DIM-SMALL-SECTION", origin="ontology", evidence_refs=["JC-EV-SMALL-DIM"])
    add_edge("JC-TOL-SMALL-SECTION", "appliesToDimension", "JC-DIM-SMALL-SECTION", origin="fact", evidence_refs=["JC-EV-SMALL-DIM"])
    add_edge("JC-FEAT-SMALL-INNER", "hasDimensionSpecification", "JC-DIM-SMALL-SPAN", origin="ontology", evidence_refs=["JC-EV-SMALL-DIM"])
    add_edge("JC-TOL-SMALL-SPAN", "appliesToDimension", "JC-DIM-SMALL-SPAN", origin="fact", evidence_refs=["JC-EV-SMALL-DIM"])
    add_edge("JC-PARTREV-SMALL", "requiresProcess", "JC-PROC-SMALL-MECH", origin="extracted", evidence_refs=["JC-EV-SMALL-ID"])

    # 2) Mid O-ring DW206126 2D 1.0
    add_entity("JC-DRAW-MID", "Drawing", "图纸 DW206126", attributes={"drawing_no": "DW206126"}, evidence_refs=["JC-EV-MID-ID"])
    add_entity("JC-DWREV-MID", "DrawingRevision", "DW206126 (2D 1.0)", attributes={"rev_2d": "1.0", "rev_3d": "1.0", "date": "2023.09.12"}, evidence_refs=["JC-EV-MID-ID"])
    add_entity("JC-SHEET-MID", "Sheet", "DW206126 第1页", attributes={"size": "A2", "scale": "3:1"}, evidence_refs=["JC-EV-MID-ID"])
    add_entity("JC-PARTREV-MID", "PartRevision", "中 O 环 · Rev 1.0 (206126A)", attributes={"code": "206126A", "general_tol": "±0.1 mm"}, evidence_refs=["JC-EV-MID-ID"])
    add_entity("JC-SPEC-MID", "MaterialSpecification", "DW206126 图栏材料规范", evidence_refs=["JC-EV-MID-MAT"])
    add_entity("JC-ANN-MID", "Annotation", "图栏 MATERIAL: NBR", attributes={"raw_text": "NBR", "bbox": [690, 485, 818, 511]}, evidence_refs=["JC-EV-MID-MAT"])
    add_entity("JC-FEAT-MID-SECTION", "FeatureOccurrence", "中O环圆截面 (A-A)", origin="extracted", attributes={"view": "A-A 3:1"}, evidence_refs=["JC-EV-MID-DIM"])
    add_entity("JC-FEAT-MID-INNER", "FeatureOccurrence", "中O环内径密封面 (Ø26.40)", origin="extracted", attributes={"view": "A-A 3:1"}, evidence_refs=["JC-EV-MID-DIM"])
    add_entity("JC-DIM-MID-SECTION", "DimensionSpecification", "中O环线径 Ø2.00 mm", attributes={"nominal": 2.00, "unit": "mm"}, evidence_refs=["JC-EV-MID-DIM"])
    add_entity("JC-TOL-MID-SECTION", "DimensionalTolerance", "公差 ±0.05 mm", attributes={"upper": "+0.05", "lower": "-0.05", "unit": "mm"}, evidence_refs=["JC-EV-MID-DIM"])
    add_entity("JC-DIM-MID-INNER", "DimensionSpecification", "中O环内径 Ø26.40 mm", attributes={"nominal": 26.40, "unit": "mm"}, evidence_refs=["JC-EV-MID-DIM"])
    add_entity("JC-TOL-MID-INNER", "DimensionalTolerance", "公差 ±0.15 mm", attributes={"upper": "+0.15", "lower": "-0.15", "unit": "mm"}, evidence_refs=["JC-EV-MID-DIM"])
    add_entity("JC-PROC-MID-COMPSET", "ProcessRequirement", "中O环压缩永久变形与硬度要求", origin="extracted", attributes={"hardness": "IRHD M法 47.3~60.7 (目标 50.0)", "compression_set": "40%压缩 100℃×24h 永久变形≤20%，线径1.9~2.05mm"}, evidence_refs=["JC-EV-MID-ID"])

    add_edge("JC-DRAW-MID", "hasDrawingRevision", "JC-DWREV-MID", origin="fact", evidence_refs=["JC-EV-MID-ID"])
    add_edge("JC-DWREV-MID", "describes", "JC-PARTREV-MID", origin="fact", evidence_refs=["JC-EV-MID-ID"])
    add_edge("JC-DWREV-MID", "hasSheet", "JC-SHEET-MID", origin="fact", evidence_refs=["JC-EV-MID-ID"])
    add_edge("JC-PART-MID", "hasPartRevision", "JC-PARTREV-MID", origin="fact", evidence_refs=["JC-EV-MID-ID"])
    add_edge("JC-PARTREV-MID", "belongsToFamily", "JC-FAMILY-V28", origin="ontology", validation_status="CANDIDATE", evidence_refs=["JC-EV-HISTORY-7", "JC-EV-MID-ID"])
    add_edge("JC-PARTREV-MID", "hasMaterialSpecification", "JC-SPEC-MID", origin="fact", evidence_refs=["JC-EV-MID-MAT"])
    add_edge("JC-SPEC-MID", "specifiesGrade", "JC-MAT-NBR", origin="fact", validation_status="DERIVED", evidence_refs=["JC-EV-MID-MAT"])
    add_edge("JC-SHEET-MID", "hasAnnotation", "JC-ANN-MID", origin="ontology", evidence_refs=["JC-EV-MID-MAT"])
    add_edge("JC-ANN-MID", "evidencesSpec", "JC-SPEC-MID", origin="ontology", evidence_refs=["JC-EV-MID-MAT"])
    add_edge("JC-PARTREV-MID", "hasFeature", "JC-FEAT-MID-SECTION", origin="ontology", evidence_refs=["JC-EV-MID-DIM"])
    add_edge("JC-PARTREV-MID", "hasFeature", "JC-FEAT-MID-INNER", origin="ontology", evidence_refs=["JC-EV-MID-DIM"])
    add_edge("JC-FEAT-MID-SECTION", "hasDimensionSpecification", "JC-DIM-MID-SECTION", origin="ontology", evidence_refs=["JC-EV-MID-DIM"])
    add_edge("JC-TOL-MID-SECTION", "appliesToDimension", "JC-DIM-MID-SECTION", origin="fact", evidence_refs=["JC-EV-MID-DIM"])
    add_edge("JC-FEAT-MID-INNER", "hasDimensionSpecification", "JC-DIM-MID-INNER", origin="ontology", evidence_refs=["JC-EV-MID-DIM"])
    add_edge("JC-TOL-MID-INNER", "appliesToDimension", "JC-DIM-MID-INNER", origin="fact", evidence_refs=["JC-EV-MID-DIM"])
    add_edge("JC-PARTREV-MID", "requiresProcess", "JC-PROC-MID-COMPSET", origin="extracted", evidence_refs=["JC-EV-MID-ID"])

    # 3) V28 Housing DW303101 2D 1.7
    add_entity("JC-DRAW-HOUSING", "Drawing", "图纸 DW303101", attributes={"drawing_no": "DW303101"}, evidence_refs=["JC-EV-HOUSING-ID"])
    add_entity("JC-DWREV-HOUSING", "DrawingRevision", "DW303101 (2D 1.7)", attributes={"rev_2d": "1.7", "rev_3d": "1.4", "date": "2023.05.11"}, evidence_refs=["JC-EV-HOUSING-ID"])
    add_entity("JC-SHEET-HOUSING", "Sheet", "DW303101 第1页", attributes={"size": "A1", "scale": "2:1 (5:1)"}, evidence_refs=["JC-EV-HOUSING-ID"])
    add_entity("JC-PARTREV-HOUSING", "PartRevision", "V28 金属大壳 · Rev 1.7", attributes={"general_tol": "±0.2 mm", "key_dims": "▲ 关键尺寸控制"}, evidence_refs=["JC-EV-HOUSING-ID"])
    add_entity("JC-VAR-303101A", "PartVariant", "303101A 短款 (30叠厚)", origin="extracted",
               attributes={"code": "303101A", "style": "短款(30叠厚)", "F": "61.0±0.08", "G": "54.5±0.2", "H": "50.5±0.15", "J_ref": 56.0, "K_ref": 62.5, "M": 49.0, "P": 33.0},
               evidence_refs=["JC-EV-HOUSING-ID"])
    add_entity("JC-VAR-303102A", "PartVariant", "303102A 长款 (38叠厚)", origin="extracted",
               attributes={"code": "303102A", "style": "长款(38叠厚)", "F": "69.0±0.08", "G": "62.5±0.2", "H": "58.5±0.15", "J_ref": 64.0, "K_ref": 70.5, "M": 57.0, "P": 37.0},
               evidence_refs=["JC-EV-HOUSING-ID"])
    add_entity("JC-SPEC-HOUSING", "MaterialSpecification", "DW303101 图栏材料规范", evidence_refs=["JC-EV-HOUSING-MAT"])
    add_entity("JC-ANN-HOUSING", "Annotation", "图栏 MATERIAL: BDJ3+ZM", attributes={"raw_text": "BDJ3+ZM t=1.8±0.13", "bbox": [84, 752, 113, 817]}, evidence_refs=["JC-EV-HOUSING-MAT"])
    add_entity("JC-PROC-HOUSING-LEAK", "ProcessRequirement", "大壳注记5 零件漏气试验", attributes={"method": "专用治具固定后浸水不能冒泡", "level": "零件级（不能替代整机 IP 型式试验）"}, evidence_refs=["JC-EV-HOUSING-LEAK"])
    add_entity("JC-SURF-HOUSING-COAT", "SurfaceSpecification", "大壳镀层 ≥7μm & 盐雾 216h", origin="extracted", attributes={"coating_thickness": "7μm min", "salt_spray": "GB/T 10125 216h 无红锈（切口除外）"}, evidence_refs=["JC-EV-HOUSING-COAT"])
    add_entity("JC-DIM-HOUSING-WALL", "DimensionSpecification", "大壳壁厚最小要求 (1.45/1.35 min)", origin="extracted", attributes={"cylinder_wall_min": "1.45 mm", "flat_wall_min": "1.35 mm", "bore_dia": "Ø30.80 +0.08/-0.00"}, evidence_refs=["JC-EV-HOUSING-ID"])

    add_edge("JC-DRAW-HOUSING", "hasDrawingRevision", "JC-DWREV-HOUSING", origin="fact", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-DWREV-HOUSING", "describes", "JC-PARTREV-HOUSING", origin="fact", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-DWREV-HOUSING", "hasSheet", "JC-SHEET-HOUSING", origin="fact", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-PART-HOUSING", "hasPartRevision", "JC-PARTREV-HOUSING", origin="fact", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-PARTREV-HOUSING", "belongsToFamily", "JC-FAMILY-V28", origin="ontology", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-PARTREV-HOUSING", "hasVariant", "JC-VAR-303101A", origin="extracted", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-PARTREV-HOUSING", "hasVariant", "JC-VAR-303102A", origin="extracted", evidence_refs=["JC-EV-HOUSING-ID"])
    add_edge("JC-PARTREV-HOUSING", "hasMaterialSpecification", "JC-SPEC-HOUSING", origin="fact", evidence_refs=["JC-EV-HOUSING-MAT"])
    add_edge("JC-SPEC-HOUSING", "specifiesGrade", "JC-MAT-BDJ3-ZM", origin="fact", validation_status="DERIVED", evidence_refs=["JC-EV-HOUSING-MAT"])
    add_edge("JC-SHEET-HOUSING", "hasAnnotation", "JC-ANN-HOUSING", origin="ontology", evidence_refs=["JC-EV-HOUSING-MAT"])
    add_edge("JC-ANN-HOUSING", "evidencesSpec", "JC-SPEC-HOUSING", origin="ontology", evidence_refs=["JC-EV-HOUSING-MAT"])
    add_edge("JC-PARTREV-HOUSING", "requiresProcess", "JC-PROC-HOUSING-LEAK", origin="fact", evidence_refs=["JC-EV-HOUSING-LEAK"])
    add_edge("JC-PARTREV-HOUSING", "hasSurfaceSpecification", "JC-SURF-HOUSING-COAT", origin="extracted", evidence_refs=["JC-EV-HOUSING-COAT"])
    add_edge("JC-PARTREV-HOUSING", "hasDimensionSpecification", "JC-DIM-HOUSING-WALL", origin="extracted", evidence_refs=["JC-EV-HOUSING-ID"])

    # --- G. Functional Roles & Cross-Drawing Mating Interfaces ---
    add_entity("JC-ROLE-SEALING", "FunctionalRole", "动态密封面 (SealingSurface)", attributes={"note": "需图纸定位、装配接触面及运动状态证明"}, evidence_refs=["JC-EV-HISTORY-7"])
    add_entity("JC-FEAT-GEAR-PHI27", "FeatureOccurrence", "V28斜齿轮 Ø27 密封配合面 [缺图占位]", origin="extracted",
               attributes={"nominal_dia": "Ø27 mm", "gap_status": "缺少斜齿轮现行版图纸与装配剖面图"}, evidence_refs=["JC-EV-HISTORY-7"])
    add_entity("JC-FEAT-GEAR-BORE", "FeatureOccurrence", "V28斜齿轮内孔 (小O环配合位) [缺图占位]", origin="extracted",
               attributes={"gap_status": "缺少斜齿轮图纸与沟槽公差链"}, evidence_refs=["JC-EV-DRB-GEAR-FIT"])
    add_entity("JC-SURF-GEAR-RA", "SurfaceSpecification", "动态密封面 Ra 0.3~2.5 μm (待核单位)", origin="extracted",
               attributes={"ra_min": 0.3, "ra_max": 2.5, "unit": "μm (原表省略待核)"}, evidence_refs=["JC-EV-HISTORY-7"])

    add_edge("JC-PART-HELICAL-GEAR", "hasFeature", "JC-FEAT-GEAR-PHI27", origin="extracted", validation_status="UNVERIFIED_GAP", evidence_refs=["JC-EV-HISTORY-7"])
    add_edge("JC-PART-HELICAL-GEAR", "hasFeature", "JC-FEAT-GEAR-BORE", origin="extracted", validation_status="UNVERIFIED_GAP", evidence_refs=["JC-EV-DRB-GEAR-FIT"])
    add_edge("JC-FEAT-GEAR-PHI27", "playsRole", "JC-ROLE-SEALING", origin="extracted", validation_status="UNVERIFIED_GAP", evidence_refs=["JC-EV-HISTORY-7"])
    add_edge("JC-FEAT-MID-INNER", "playsRole", "JC-ROLE-SEALING", origin="extracted", validation_status="CANDIDATE", evidence_refs=["JC-EV-HISTORY-7", "JC-EV-MID-DIM"])
    add_edge("JC-FEAT-MID-INNER", "matesWith", "JC-FEAT-GEAR-PHI27", origin="extracted", validation_status="UNVERIFIED_GAP", evidence_refs=["JC-EV-HISTORY-7", "JC-EV-MID-DIM"],
             note="中O环 Ø26.40±0.15 与斜齿轮 Ø27 动态密封面配合（需补交斜齿轮图与装配剖面确认）")
    add_edge("JC-FEAT-SMALL-INNER", "matesWith", "JC-FEAT-GEAR-BORE", origin="extracted", validation_status="UNVERIFIED_GAP", evidence_refs=["JC-EV-DRB-GEAR-FIT", "JC-EV-SMALL-DIM"],
             note="小O环与斜齿轮内孔配合压缩率与预拉伸界面（需补交斜齿轮图）")
    add_edge("JC-FEAT-GEAR-PHI27", "hasSurfaceSpecification", "JC-SURF-GEAR-RA", origin="extracted", validation_status="UNVERIFIED_GAP", evidence_refs=["JC-EV-HISTORY-7"])

    # --- H. Historical Cases -> Standardized Failure Modes -> Causes -> Controls -> ECN ---
    std_case_enrichment = {
        "JC-CASE-06": ("连接器插入力过大 / 卡扣毛刺", "JC-FAMILY-V28", ["JC-PART-SMALL-HOUSING"], None, "ECN230725002"),
        "JC-CASE-07": ("中O环动态密封处运转异音", "JC-FAMILY-V28", ["JC-PART-HELICAL-GEAR", "JC-PART-MID", "JC-FEAT-GEAR-PHI27"], None, "ECN231030004"),
        "JC-CASE-08": ("齿轮盒垂直度不良率高", "JC-FAMILY-V28", ["JC-PART-GEARBOX-HOUSING"], None, "ECN240402001"),
        "JC-CASE-09": ("电机轴卡滞", "JC-FAMILY-V28", ["JC-PART-OUTPUT-SHAFT"], None, "ECN240624003"),
        "JC-CASE-10": ("分体式电机堵转电流波动", "JC-FAMILY-V29", ["JC-PART-OUTPUT-PLATE", "JC-PART-BUFFER", "JC-PART-HELICAL-GEAR"], None, "ECN2250208001"),
        "JC-CASE-11": ("橡胶件遇油膨胀致反向起动异常", "JC-FAMILY-V28", ["JC-PART-BUFFER"], ("JC-MAT-EPDM", "JC-MAT-NBR"), "ECN-260702002"),
    }
    for c in src_cases:
        cid = c["id"]
        num = cid.split("-")[-1].lstrip("0")
        mode_std, fam_id, affected, mat_pair, ecn_code = std_case_enrichment[cid]
        ev = [c["source_evidence_ref"]]
        add_entity(cid, "HistoricalCase", f"案例#{c['case_number']} {mode_std}",
                   attributes={"occurred_on": c["occurred_on"], "reported_via": c["reported_via"], "symptom": c["symptom"], "lesson": c["lesson"]}, evidence_refs=ev)
        add_entity(f"JC-MODE-{num}", "FailureMode", mode_std, evidence_refs=ev)
        add_entity(f"JC-CAUSE-{num}", "FailureCause", c["cause"].replace("\n", "；"), evidence_refs=ev)
        add_entity(f"JC-CONTROL-{num}", "Control", c["action"].replace("\n", "；"), attributes={"lesson": c["lesson"]}, evidence_refs=ev)
        ecn_id = f"JC-ECN-{ecn_code.replace('-', '')}"
        add_entity(ecn_id, "ECN", ecn_code, origin="extracted", attributes={"state": "referenced_only (待补原件)"}, evidence_refs=ev)

        add_edge(cid, "documents", f"JC-MODE-{num}", origin="fact", evidence_refs=ev)
        add_edge(f"JC-MODE-{num}", "hasCause", f"JC-CAUSE-{num}", origin="fact", evidence_refs=ev)
        add_edge(f"JC-CONTROL-{num}", "mitigates", f"JC-MODE-{num}", origin="fact", evidence_refs=ev)
        add_edge(cid, "belongsToFamily", fam_id, origin="ontology", evidence_refs=ev)
        add_edge(cid, "verifiedByECN", ecn_id, origin="extracted", evidence_refs=ev)
        add_edge(f"JC-CONTROL-{num}", "verifiedByECN", ecn_id, origin="extracted", evidence_refs=ev)
        for target_part in affected:
            add_edge(cid, "affectsPart", target_part, origin="ontology", evidence_refs=ev)
        if mat_pair:
            bad_mat, good_mat = mat_pair
            add_edge(f"JC-CAUSE-{num}", "relatesToMaterial", bad_mat, origin="ontology", evidence_refs=ev, note="EPDM 与油脂不兼容")
            add_edge(f"JC-CONTROL-{num}", "relatesToMaterial", good_mat, origin="ontology", evidence_refs=ev, note="材料由 EPDM 改为 NBR")

    add_entity("JC-CASE-578-PA66", "HistoricalCase", "578高频客诉：PA66斜齿轮吸水异音", origin="extracted",
               attributes={"sheet": "578抱怨明细", "sample_ids": "CL-130624 / CL-131017 / CL-131119 等多批"}, evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_entity("JC-MODE-PA66", "FailureMode", "斜齿轮啮合异音", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_entity("JC-CAUSE-PA66", "FailureCause", "PA66尼龙吸水性致齿厚膨胀及节圆同心度超差", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_entity("JC-CONTROL-PA66", "Control", "修改斜齿轮齿套模具并实施齿厚 Xbar-R 过程管控", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_edge("JC-CASE-578-PA66", "documents", "JC-MODE-PA66", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_edge("JC-MODE-PA66", "hasCause", "JC-CAUSE-PA66", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_edge("JC-CONTROL-PA66", "mitigates", "JC-MODE-PA66", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_edge("JC-CASE-578-PA66", "belongsToFamily", "JC-FAMILY-578", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_edge("JC-CASE-578-PA66", "affectsPart", "JC-PART-HELICAL-GEAR", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])
    add_edge("JC-CAUSE-PA66", "relatesToMaterial", "JC-MAT-PA66-GF15", origin="extracted", evidence_refs=["JC-EV-HISTORY-HEADER"])

    # --- I. Graph-Pattern Review Rules ---
    rules = [
        {"rule_id": "JC-R-SEAL-NBR", "label": "规则：V28 密封圈材料应为 NBR", "source_node": "JC-CLAUSE-DRB-5.7.2.2", "family_id": "JC-FAMILY-V28", "target_class": "SealingRing", "target_part": "JC-PART-SEALING-RING", "expected_grade": "JC-MAT-NBR", "mode": "graph_pattern_executable", "scope_desc": "本体图模式：(belongsToFamily=V28 ∧ isA=SealingRing) → specifiesGrade=JC-MAT-NBR"},
        {"rule_id": "JC-R-GEARBOX-MATERIAL", "label": "规则：V28 塑料齿轮盒材料应为 PBT+GF30%", "source_node": "JC-CLAUSE-DRB-5.1.3.1", "family_id": "JC-FAMILY-V28", "target_class": "Housing", "target_part": "JC-PART-GEARBOX-HOUSING", "expected_grade": "JC-MAT-PBT-GF30", "mode": "graph_pattern_executable", "scope_desc": "按零件本体身份仅约束塑料齿轮盒，自动与金属大壳消歧"},
        {"rule_id": "JC-R-GEARBOX-CENTER", "label": "规则：V28 齿轮盒轴间中心距 33.6±0.05", "source_node": "JC-CLAUSE-DRB-5.1.5.3", "family_id": "JC-FAMILY-V28", "target_class": "Housing", "target_part": "JC-PART-GEARBOX-HOUSING", "expected_grade": None, "mode": "missing_drawing_gap", "scope_desc": "缺塑料齿轮盒图纸，保守输出 UNKNOWN"},
        {"rule_id": "JC-R-SEAL-FIT", "label": "规则：V28 小O环预拉伸与压缩率核对", "source_node": "JC-CLAUSE-DRB-5.7.4", "family_id": "JC-FAMILY-V28", "target_class": "FeatureOccurrence", "target_part": "JC-FEAT-SMALL-INNER", "expected_grade": None, "mode": "missing_drawing_gap", "scope_desc": "小O环 Ø2.00±0.05 与 7.40±0.15 已入图，缺斜齿轮内孔图"},
        {"rule_id": "JC-R-DYNAMIC-SEAL-RA", "label": "规则：V28 斜齿轮 Ø27 动态密封面 Ra 0.3~2.5", "source_node": "JC-CASE-07", "family_id": "JC-FAMILY-V28", "target_class": "FeatureOccurrence", "target_part": "JC-FEAT-GEAR-PHI27", "expected_grade": None, "mode": "missing_drawing_gap", "scope_desc": "缺斜齿轮现行版图纸及 ECN231030004 原件，保守输出 UNKNOWN"},
        {"rule_id": "JC-R-HOUSING-LEAK", "label": "规则：V28 大壳注记5 浸水无冒泡试验", "source_node": "JC-PROC-HOUSING-LEAK", "family_id": "JC-FAMILY-V28", "target_class": "Housing", "target_part": "JC-PART-HOUSING", "expected_grade": None, "mode": "missing_test_gap", "scope_desc": "图纸要求已绑定双变体 303101A/303102A，缺实物试验记录"},
        {"rule_id": "JC-R-SUBSTANCES", "label": "规则：均质材料六类禁用物质限量", "source_node": "JC-CLAUSE-TOX-4.2", "family_id": "JC-FAMILY-V28", "target_class": "Part", "target_part": "JC-PART-HOUSING", "expected_grade": None, "mode": "missing_test_gap", "scope_desc": "已关联三张实图主材与大壳镀层线索，缺均质材料分解与 RoHS 检测报告"},
        {"rule_id": "JC-R-IP", "label": "规则：目标 IP 代码与外壳型式验证", "source_node": "JC-CLAUSE-IP-4-6-14", "family_id": "JC-FAMILY-V28", "target_class": "Housing", "target_part": "JC-PART-HOUSING", "expected_grade": None, "mode": "missing_test_gap", "scope_desc": "区分零件级漏气试验与 GB/T 4208 整机 IP 型式试验"},
        {"rule_id": "JC-R-PINCH-FORCE", "label": "规则：电动车窗防夹力 ≤100N 与回缩", "source_node": "JC-CLAUSE-PINCH-4.8.3", "family_id": "JC-FAMILY-V28", "target_class": "Assembly", "target_part": None, "expected_grade": None, "mode": "missing_test_gap", "scope_desc": "需 M1 车型系统级力-位移及回缩试验证据"},
        {"rule_id": "JC-R-EMC-RADIATED", "label": "规则：EMC 辐射发射与抗扰度核定", "source_node": "JC-CLAUSE-EMC-5.5", "family_id": "JC-FAMILY-V28", "target_class": "Assembly", "target_part": None, "expected_grade": None, "mode": "scope_confirmation_pending", "scope_desc": "GB/T 18488 面向驱动电机，摇窗电机项目适用性及引用标准待确认"},
        {"rule_id": "JC-R-GREASE-RUBBER", "label": "规则：橡胶件与油脂兼容性 (禁用 EPDM)", "source_node": "JC-CASE-11", "family_id": "JC-FAMILY-V28", "target_class": "Part", "target_part": "JC-PART-BUFFER", "expected_grade": "JC-MAT-NBR", "mode": "failure_prevention_inferred", "scope_desc": "源自 JC-CASE-11：缓冲件由 EPDM 改为 NBR（硬度 80±4）"},
    ]

    for r in rules:
        rid = r["rule_id"]
        note = src_notes.get(rid, {})
        add_entity(
            rid, "ReviewRule", r["label"],
            origin="confirmed",
            attributes={"execution_mode": r["mode"], "condition": note.get("condition", r["scope_desc"]), "scope": r["scope_desc"]},
            evidence_refs=note.get("evidence_refs", ["JC-EV-DRB-MATERIAL"]),
        )
        add_edge(rid, "derivedFrom", r["source_node"], origin="ontology", evidence_refs=note.get("evidence_refs", []))
        add_edge(rid, "appliesToFamily", r["family_id"], origin="ontology", evidence_refs=note.get("evidence_refs", []))
        if r["target_part"]:
            add_edge(rid, "appliesToPart", r["target_part"], origin="ontology", evidence_refs=note.get("evidence_refs", []))
        if r["expected_grade"]:
            add_edge(rid, "checksMaterialGrade", r["expected_grade"], origin="ontology", evidence_refs=note.get("evidence_refs", []))

    # --- J. Ontology Graph-Pattern Inference Engine ---
    parent_map = {c["id"]: c["parent_ids"] for c in CLASSES}

    def is_subclass(cls_id: str, target_cls: str) -> bool:
        return cls_id == target_cls or any(is_subclass(p, target_cls) for p in parent_map.get(cls_id, []))

    out_edges = defaultdict(list)
    for e in edges:
        out_edges[(e["subject_id"], e["predicate_id"])].append(e["object_id"])

    inference_results = []
    for part_id, ent in list(entities.items()):
        if not is_subclass(ent["class_id"], "SealingRing"):
            continue
        for rev_id in out_edges.get((part_id, "hasPartRevision"), []):
            if "JC-FAMILY-V28" not in out_edges.get((rev_id, "belongsToFamily"), []):
                continue
            specs = out_edges.get((rev_id, "hasMaterialSpecification"), [])
            grades = [g for s in specs for g in out_edges.get((s, "specifiesGrade"), [])]
            if grades == ["JC-MAT-NBR"]:
                status_note = "完全确认" if part_id == "JC-PART-SMALL" else "图栏材质一致（系列归属按历史案例候选关联，待BOM终审）"
                add_edge(
                    "JC-R-SEAL-NBR", "verifiedPass", rev_id,
                    origin="inferred", validation_status="DERIVED",
                    rule_id="JC-R-SEAL-NBR",
                    evidence_refs=["JC-EV-DRB-MATERIAL", "JC-EV-SMALL-MAT" if part_id == "JC-PART-SMALL" else "JC-EV-MID-MAT"],
                    note=f"本体图模式推理 PASS：{ent['label']} 材料 {grades[0]} == DRB 要求 JC-MAT-NBR（{status_note}）",
                )
                inference_results.append({
                    "rule_id": "JC-R-SEAL-NBR",
                    "target_id": rev_id,
                    "target_label": entities[rev_id]["label"],
                    "outcome": "PASS",
                    "reasoning_path": f"{part_id}(SealingRing) -> hasPartRevision -> {rev_id} -> hasMaterialSpecification -> {specs[0]} -> specifiesGrade -> JC-MAT-NBR",
                    "note": status_note,
                })

    add_edge(
        "JC-R-GEARBOX-MATERIAL", "verifiedNotApplicable", "JC-PARTREV-HOUSING",
        origin="inferred", validation_status="DERIVED",
        rule_id="JC-R-GEARBOX-MATERIAL", evidence_refs=["JC-EV-DRB-GEARBOX", "JC-EV-HOUSING-MAT"],
        note="本体身份消歧：DW303101 为金属大壳 (BDJ3+ZM)，非塑料齿轮盒 (PBT+GF30%)，判定 NOT_APPLICABLE",
    )
    inference_results.append({
        "rule_id": "JC-R-GEARBOX-MATERIAL",
        "target_id": "JC-PARTREV-HOUSING",
        "target_label": entities["JC-PARTREV-HOUSING"]["label"],
        "outcome": "NOT_APPLICABLE",
        "reasoning_path": "JC-PART-HOUSING(V28金属大壳) ≠ JC-PART-GEARBOX-HOUSING(塑料齿轮盒)",
        "note": "本体实体身份自动消歧，金属大壳不适用塑料齿轮盒材料规则",
    })

    for rid, tgt, reason in [
        ("JC-R-DYNAMIC-SEAL-RA", "JC-FEAT-GEAR-PHI27", "缺 V28 斜齿轮现行版图纸、装配剖面及 ECN231030004 原件"),
        ("JC-R-SEAL-FIT", "JC-FEAT-GEAR-BORE", "缺斜齿轮内孔图纸与沟槽尺寸链，无法计算压缩率上下界"),
        ("JC-R-HOUSING-LEAK", "JC-PARTREV-HOUSING", "图注5浸水要求已绑定双变体，缺实物漏气试验记录"),
        ("JC-R-IP", "JC-PARTREV-HOUSING", "大壳无冒泡属零件试验，缺整机目标 IP 代码与 GB/T 4208 型式试验报告"),
        ("JC-R-SUBSTANCES", "JC-PARTREV-HOUSING", "已提取主材 BDJ3+ZM 及 ≥7μm 镀层线索，缺均质材料分解与 RoHS 检测报告"),
    ]:
        add_edge(rid, "blockedMissingEvidence", tgt, origin="inferred", validation_status="UNVERIFIED_GAP", rule_id=rid, note=reason)
        inference_results.append({
            "rule_id": rid,
            "target_id": tgt,
            "target_label": entities[tgt]["label"],
            "outcome": "UNKNOWN (缺证阻断)",
            "reasoning_path": f"{rid} --blockedMissingEvidence--> {tgt}",
            "note": reason,
        })

    add_edge(
        "JC-PART-BUFFER", "prohibitsMaterial", "JC-MAT-EPDM",
        origin="inferred", validation_status="DERIVED",
        rule_id="JC-R-GREASE-RUBBER", evidence_refs=["JC-EV-HISTORY-11"],
        note="由历史失效 JC-CASE-11 推理：橡胶缓冲件禁用与油脂不兼容的 EPDM 材料",
    )
    add_edge(
        "JC-PART-SEALING-RING", "prohibitsMaterial", "JC-MAT-EPDM",
        origin="inferred", validation_status="CANDIDATE",
        rule_id="JC-R-GREASE-RUBBER", evidence_refs=["JC-EV-HISTORY-11", "JC-EV-DRB-RING-FUNCTION"],
        note="由失效经验推理预警：减速箱含油脂环境密封圈慎用 EPDM",
    )

    # --- K. Standardized Domain Terms (70 Cleaned Terms) ---
    term_clause_nodes = {
        "EMC": ("JC-CLAUSE-EMC-3", "JC-SRC-EMC", "GB/T 18488 第3章 术语和定义"),
        "TOX": ("JC-CLAUSE-TOX-3", "JC-SRC-TOX", "GB/T 30512 第3章 术语和定义"),
        "IP": ("JC-CLAUSE-IP-3", "JC-SRC-IP", "GB/T 4208 第3章 术语和定义"),
        "PINCH": ("JC-CLAUSE-PINCH-3", "JC-SRC-PINCH", "GB 11552 第3章 术语和定义"),
        "DRB": ("JC-CLAUSE-DRB-TERMS", "JC-ESTD-DRB", "DRB 减速箱核心工程术语"),
    }
    for cid, doc_id, clbl in term_clause_nodes.values():
        add_entity(cid, "Clause", clbl, origin="confirmed", evidence_refs=["JC-EV-DRB-VERSION"])
        add_edge(doc_id, "containsClause", cid, origin="fact", evidence_refs=["JC-EV-DRB-VERSION"])

    cleaned_terms = []
    for t in full_ont["terms"]:
        tid = t["id"]
        norm = TERM_NORMALIZATIONS.get(tid)
        label = norm["label"] if norm else t["label"]
        aliases = norm["aliases"] if norm else list(t["aliases"])
        definition = clean_text(t["definition"])
        domain_key = "DRB" if "DRB" in tid else tid.split("-")[3]
        clause_id = term_clause_nodes[domain_key][0]

        cleaned_terms.append({
            "id": tid,
            "label": label,
            "aliases": aliases,
            "mapped_class_id": t["mapped_class_id"],
            "domain": domain_key,
            "definition": definition,
            "source_record_id": t["source_record_id"],
        })
        add_entity(
            tid, "Concept", label,
            origin="confirmed", aliases=aliases,
            attributes={"mapped_class_id": t["mapped_class_id"], "domain": domain_key, "definition": definition},
            evidence_refs=[t["source_record_id"]],
        )
        add_edge(clause_id, "definesConcept", tid, origin="fact", evidence_refs=[t["source_record_id"]])

    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    unified_kg = {
        "meta": {
            "version": "2.0.0",
            "title": "精成电机研发设计评审知识图谱",
            "generated_at": now,
            "sources": [
                "PBC/图纸/*.pdf (3张客户实图)",
                "PBC/01-摇窗电机失效分析经验库.xlsx",
                "PBC/02-产品安全标准规则要求清单.xlsx",
                "PBC/03-摇窗电机设计手册DRB-减速箱.docx",
                "PBC/产品安全标准规则原文/*.pdf (4份国标)",
            ],
        },
        "tbox": {
            "layers": LAYERS,
            "classes": CLASSES,
            "relations": RELATIONS,
        },
        "entities": list(entities.values()),
        "terms": cleaned_terms,
        "edges": edges,
        "rules": rules,
        "inference_results": inference_results,
        "evidence_snippets": {
            ev_id: {
                "source_title": source_index[ev["source_id"]]["title"],
                "source_version": ev["source_version"],
                "locator": ev["locator"],
                "excerpts": ev["excerpts"][:4],
            }
            for ev_id, ev in evidence_index.items()
        },
    }

    save_json(DATA_DIR / "unified_kg_v2.json", unified_kg)
    save_json(DATA_DIR / "terms_cleaned.json", {"count": len(cleaned_terms), "terms": cleaned_terms})
    save_json(DATA_DIR / "inference_results_v2.json", {"results": inference_results})

    cls_zh = {c["id"]: c["label_zh"] for c in CLASSES}
    rel_zh = {r["id"]: r["label_zh"] for r in RELATIONS}
    with open(DATA_DIR / "kg_nodes.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "label", "class_id", "class_zh", "origin", "aliases"])
        for e in entities.values():
            w.writerow([e["id"], e["label"], e["class_id"], cls_zh[e["class_id"]], e["origin"], "|".join(e["aliases"])])
    with open(DATA_DIR / "kg_edges.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "subject_id", "predicate_id", "predicate_zh", "object_id", "origin", "validation_status", "rule_id", "note"])
        for ed in edges:
            w.writerow([ed["id"], ed["subject_id"], ed["predicate_id"], rel_zh[ed["predicate_id"]], ed["object_id"], ed["origin"], ed["validation_status"], ed["rule_id"] or "", ed["note"]])

    print(f"BUILT KG | entities={len(entities)} | edges={len(edges)} | terms={len(cleaned_terms)} | rules={len(rules)}")


if __name__ == "__main__":
    build()
