"""
EU Extractor: Parse longform answer into EpistemicUnit DAG.
Uses a dedicated LLM call (not the orchestrator).
"""

import json
import re
from openai import AsyncOpenAI
from models import EpistemicGraph, EUNode, EUEdge, Citation


_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_FIRST_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


def _robust_json_load(raw_text: str) -> dict:
    """Extract a JSON object from an LLM response that may contain
    markdown fences, preamble prose, or trailing commentary.

    Tries in order:
      1. direct json.loads
      2. content inside ```json …``` fence
      3. first balanced-looking {...} block
    """
    if not raw_text:
        raise ValueError("empty response from EU extractor")

    # Strategy 1: clean parse
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        pass

    # Strategy 2: inside a fenced block
    m = _FENCED_JSON_RE.search(raw_text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    # Strategy 3: greediest outer {...}
    m = _FIRST_OBJECT_RE.search(raw_text)
    if m:
        return json.loads(m.group(0))

    raise ValueError(
        f"no JSON object found in EU extractor response "
        f"(first 200 chars: {raw_text[:200]!r})"
    )


EU_EXTRACTION_PROMPT = """\
You are an EpistemicUnit DAG extractor. Parse the given scientific answer 
into a directed acyclic graph of epistemic units.

CRITICAL: Respond with ONLY a raw JSON object — no markdown code fences,
no explanatory prose before or after, no commentary. The first character
of your response MUST be '{' and the last character MUST be '}'.

Use this schema:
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
- Total nodes scale with answer length: ~3-5 for single-fact answers,
  ~8-15 for medium summaries, ~15-30 for deep mechanism syntheses.
  Do NOT pad short answers up to an arbitrary minimum.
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

        # NOTE: we do NOT pass `response_format={"type": "json_object"}`
        # because Bedrock-hosted Claude (and several other proxies)
        # reject that parameter. The prompt tells the model to emit raw
        # JSON, and _robust_json_load tolerates the common deviations
        # (markdown fences, stray prose).
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": EU_EXTRACTION_PROMPT},
                {"role": "user", "content": f"## Answer to Parse\n{answer}\n\n## Available Citations\n{citation_context}"},
            ],
            temperature=0.1,
            max_tokens=4000,
        )

        raw = _robust_json_load(response.choices[0].message.content or "")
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
