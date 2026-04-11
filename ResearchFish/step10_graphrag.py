from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict
from neo4j import GraphDatabase


def upsert_graph_to_neo4j(uri: str, user: str, password: str, graph: Dict[str, Any]) -> None:
    """
    将 ResearchFish/paper_stru_graph.json 中的节点和关系写入 Neo4j。
    仅使用内置 Cypher，不依赖 APOC。
    """
    driver = GraphDatabase.driver(uri, auth=(user, password))

    try:
        with driver.session() as session:
            # 1) 写入节点
            session.run(
                """
                UNWIND $nodes AS node
                MERGE (n {id: node.id})
                SET n += node.properties
                // 按 node.labels 条件性地加标签
                FOREACH (_ IN CASE WHEN 'Paper'        IN node.labels THEN [1] ELSE [] END | SET n:Paper)
                FOREACH (_ IN CASE WHEN 'EpistemicUnit' IN node.labels THEN [1] ELSE [] END | SET n:EpistemicUnit)
                FOREACH (_ IN CASE WHEN 'Claim'        IN node.labels THEN [1] ELSE [] END | SET n:Claim)
                FOREACH (_ IN CASE WHEN 'Evidence'     IN node.labels THEN [1] ELSE [] END | SET n:Evidence)
                FOREACH (_ IN CASE WHEN 'Mechanism'    IN node.labels THEN [1] ELSE [] END | SET n:Mechanism)
                FOREACH (_ IN CASE WHEN 'Assumption'   IN node.labels THEN [1] ELSE [] END | SET n:Assumption)
                FOREACH (_ IN CASE WHEN 'Boundary'     IN node.labels THEN [1] ELSE [] END | SET n:Boundary)
                FOREACH (_ IN CASE WHEN 'Contrast'     IN node.labels THEN [1] ELSE [] END | SET n:Contrast)
                FOREACH (_ IN CASE WHEN 'OpenQuestion' IN node.labels THEN [1] ELSE [] END | SET n:OpenQuestion)
                FOREACH (_ IN CASE WHEN 'Concept'      IN node.labels THEN [1] ELSE [] END | SET n:Concept)
                FOREACH (_ IN CASE WHEN 'Method'       IN node.labels THEN [1] ELSE [] END | SET n:Method)
                FOREACH (_ IN CASE WHEN 'Dataset'      IN node.labels THEN [1] ELSE [] END | SET n:Dataset)
                FOREACH (_ IN CASE WHEN 'CitedPaper'   IN node.labels THEN [1] ELSE [] END | SET n:CitedPaper)
                RETURN count(n)
                """,
                nodes=graph["nodes"],
            )

            # 2) 写入关系
            session.run(
                """
                UNWIND $rels AS rel
                MATCH (s {id: rel.start})
                MATCH (e {id: rel.end})
                // 根据 rel.type 条件性地创建不同类型的关系
                FOREACH (_ IN CASE WHEN rel.type = 'HAS_CLAIM' THEN [1] ELSE [] END |
                    MERGE (s)-[r:HAS_CLAIM]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'SUPPORTED_BY' THEN [1] ELSE [] END |
                    MERGE (s)-[r:SUPPORTED_BY]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'EXPLAINED_BY' THEN [1] ELSE [] END |
                    MERGE (s)-[r:EXPLAINED_BY]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'BASED_ON' THEN [1] ELSE [] END |
                    MERGE (s)-[r:BASED_ON]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'LIMITED_BY' THEN [1] ELSE [] END |
                    MERGE (s)-[r:LIMITED_BY]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'CONTRAST_WITH' THEN [1] ELSE [] END |
                    MERGE (s)-[r:CONTRAST_WITH]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'INSPIRES_OPEN_QUESTION' THEN [1] ELSE [] END |
                    MERGE (s)-[r:INSPIRES_OPEN_QUESTION]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'MENTIONS_CONCEPT' THEN [1] ELSE [] END |
                    MERGE (s)-[r:MENTIONS_CONCEPT]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'USES_METHOD' THEN [1] ELSE [] END |
                    MERGE (s)-[r:USES_METHOD]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'USES_DATASET' THEN [1] ELSE [] END |
                    MERGE (s)-[r:USES_DATASET]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'CITES_BACKGROUND' THEN [1] ELSE [] END |
                    MERGE (s)-[r:CITES_BACKGROUND]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'CITES_SUPPORTING' THEN [1] ELSE [] END |
                    MERGE (s)-[r:CITES_SUPPORTING]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'CITES_CONTRASTING' THEN [1] ELSE [] END |
                    MERGE (s)-[r:CITES_CONTRASTING]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'CITES_METHOD' THEN [1] ELSE [] END |
                    MERGE (s)-[r:CITES_METHOD]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'CITED_CONTRASTING' THEN [1] ELSE [] END |
                    MERGE (s)-[r:CITED_CONTRASTING]->(e)
                    SET r += rel.properties
                )
                FOREACH (_ IN CASE WHEN rel.type = 'CITED_SUPPORTING' THEN [1] ELSE [] END |
                    MERGE (s)-[r:CITED_SUPPORTING]->(e)
                    SET r += rel.properties
                )
                RETURN count(*)  // 只是为了让 Cypher 成为一个合法语句
                """,
                rels=graph["relationships"],
            )
    finally:
        driver.close()


def load_paper_graph(json_path: str | Path) -> Dict[str, Any]:
    """
    读取 ResearchFish/paper_stru_graph.json。
    """
    p = Path(json_path)
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def demo_queries(uri: str, user: str, password: str, paper_id: str) -> None:
    """
    在 Neo4j 里用几条典型查询“展示”这篇论文的结构：
    - 核心 Claim + Evidence + Mechanism
    - 对比引用 / 背景引用
    """
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        with driver.session() as session:
            # 1) 这篇论文的所有 Claim 及其 Evidence / Mechanism
            result = session.run(
                """
                MATCH (p:Paper {paper_id: $paper_id})-[:HAS_CLAIM]->(c:Claim)
                OPTIONAL MATCH (c)-[:SUPPORTED_BY]->(ev:Evidence)
                OPTIONAL MATCH (c)-[:EXPLAINED_BY]->(m:Mechanism)
                RETURN c.local_id AS claim_id,
                       c.text     AS claim_text,
                       collect(DISTINCT ev.text) AS evidences,
                       collect(DISTINCT m.text)  AS mechanisms
                ORDER BY claim_id
                """,
                paper_id=paper_id,
            )
            print("=== Claims / Evidence / Mechanism ===")
            for record in result:
                print(f"[{record['claim_id']}] {record['claim_text']}")
                for ev in record["evidences"]:
                    if ev:
                        print(f"  - Evidence: {ev}")
                for mech in record["mechanisms"]:
                    if mech:
                        print(f"  - Mechanism: {mech}")
                print()

            # 2) 和已有工作的对比 / 背景引用
            result = session.run(
                """
                MATCH (p:Paper {paper_id: $paper_id})
                OPTIONAL MATCH (p)-[r:CITES_BACKGROUND]->(cp:Paper)
                OPTIONAL MATCH (p)-[r2:CITES_SUPPORTING|CITES_CONTRASTING|CITES_METHOD]->(cp2:Paper)
                RETURN collect(DISTINCT {
                           type: type(r),
                           cited_id: cp.paper_id,
                           title: cp.title
                       }) AS background_citations,
                       collect(DISTINCT {
                           type: type(r2),
                           cited_id: cp2.paper_id,
                           title: cp2.title
                       }) AS other_citations
                """,
                paper_id=paper_id,
            )
            rec = result.single()
            if rec:
                print("=== Background citations ===")
                for item in rec["background_citations"]:
                    if item["cited_id"]:
                        print(f"- {item['type']} -> {item['cited_id']} | {item['title']}")
                print("\n=== Other semantic citations ===")
                for item in rec["other_citations"]:
                    if item["cited_id"]:
                        print(f"- {item['type']} -> {item['cited_id']} | {item['title']}")
    finally:
        driver.close()


if __name__ == "__main__":
    """
    简单 CLI：
    1. 读取 ResearchFish/paper_stru_graph.json
    2. 导入 Neo4j
    3. 打印几条示例查询结果

    使用方式（替换成你自己的 Neo4j URI / 账号密码）：
        python graphrag.py
    或在其他脚本中：
        from graphrag import load_paper_graph, upsert_graph_to_neo4j, demo_queries
    """
    # TODO: 根据你的本地环境修改这三个参数
    NEO4J_URI = "bolt://localhost:7687"
    NEO4J_USER = "neo4j"
    NEO4J_PASSWORD = "121380yyj"

    json_file = Path(__file__).resolve().parent.parent / "paper_stru_graph.json"
    graph_data = load_paper_graph(json_file)

    upsert_graph_to_neo4j(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, graph_data)
    demo_queries(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, graph_data["paper_id"])
