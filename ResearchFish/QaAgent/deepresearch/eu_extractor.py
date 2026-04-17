"""
EU Extractor: Parse longform answer into EpistemicUnit DAG.
Uses a dedicated LLM call (not the orchestrator).
"""

import json
from openai import AsyncOpenAI
from models import EpistemicGraph, EUNode, EUEdge, Citation


EU_EXTRACTION_PROMPT = """\
You are an EpistemicUnit DAG extractor. Parse the given scientific answer 
into a directed acyclic graph of epistemic units.

Output ONLY valid JSON with this schema:
{
  "nodes": [
    {
      "id": "n1",
      "type": "Claim|Evidence|Mechanism|Assumption|Boundary|Verdict|PremiseCheck|SubQuestion",
      "content": "concise statement of this unit (1-2 sentences)",
      "citations": ["[1]", "[3]"],
      "confidence": "high|medium|low|unstated"
    }
  ],
  "edges": [
    {
      "source": "n1",
      "target": "n2",
      "type": "supports|contradicts|derives_from|decomposes_to|answers|bounded_by|synthesizes|audits"
    }
  ]
}

RULES:
- Every Claim or Mechanism node SHOULD have at least one citation. If not, that's fine to represent (the rubric will catch it), but don't fabricate citations.
- Verdict nodes answer the root question. There should be exactly 1 Verdict.
- PremiseCheck nodes audit assumptions in the original question. Include if the answer discusses premise validity.
- SubQuestion nodes represent decomposed sub-questions.
- Use "synthesizes" edges when a node draws from ≥2 other nodes.
- Keep total nodes between 8-30 for a typical answer.
- Do NOT include meta-commentary about the extraction process.
"""


class EUExtractor:

    def __init__(self, config):
        base_url = getattr(config, "OPENAI_BASE_URL", "") or None
        self.client = AsyncOpenAI(api_key=config.OPENAI_API_KEY, base_url=base_url)
        self.model = config.EU_EXTRACTOR_MODEL

    async def parse(self, answer: str, citations: list[Citation]) -> EpistemicGraph:
        """
        用 LLM 把 longform answer 解析为 EU-DAG.

        为什么用 LLM 而不是 rule-based:
        - 科学文本中的 claim/evidence/mechanism 边界是语义的,不是句法的
        - Edge typing (supports/contradicts/derives_from) 需要理解
        - PremiseCheck 节点的检测需要推理

        建议: production 中用 ensemble (3次抽取取交集) 降低噪声.
        """

        citation_context = "\n".join(
            f"[{c.citation_token}] {c.source_title} ({c.trust_level})"
            for c in citations
        )

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": EU_EXTRACTION_PROMPT},
                {"role": "user", "content": f"## Answer to Parse\n{answer}\n\n## Available Citations\n{citation_context}"},
            ],
            temperature=0.1,
            max_tokens=4000,
            response_format={"type": "json_object"},
        )

        raw = json.loads(response.choices[0].message.content)
        return self._parse_json_to_graph(raw)

    def _parse_json_to_graph(self, raw: dict) -> EpistemicGraph:
        nodes = [
            EUNode(
                id=n["id"],
                node_type=n["type"],
                content=n["content"],
                citations=n.get("citations", []),
                confidence=n.get("confidence"),
            )
            for n in raw.get("nodes", [])
        ]
        edges = [
            EUEdge(
                source_id=e["source"],
                target_id=e["target"],
                edge_type=e["type"],
            )
            for e in raw.get("edges", [])
        ]
        return EpistemicGraph(nodes=nodes, edges=edges)
