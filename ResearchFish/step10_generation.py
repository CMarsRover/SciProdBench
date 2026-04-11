#!/usr/bin/env python3
"""
generation.py
─────────────
Agentic research report generation using GPT-5 / Gemini-3 / Claude.

Uses the two-phase protocol defined in prompts/system.yaml:
  Phase 1 — Plan a structured roadmap from the citation knowledge graph
  Phase 2 — Generate a coherent research report following the roadmap

The agent can call two tools during generation:
  • local_paper_search  – query the pre-loaded citation graph / mindmap
  • web_search          – query the web for supplementary information

Provider configs are read from config/*.yaml:
  provider:     openai | google | anthropic
  model_name:   gpt-5-2025-08-07 | gemini-3-flash-preview-thinking | ...
  api_base_url: http://proxy:3888/v1
  api_key:      sk-...

Usage:
  python generation.py "How do HDACis impair innate immune signaling?" \
      --config config/gpt.yaml \
      --knowledge citation_relation/pilot_mindmap.json

  python generation.py "..." \
      --config config/gemini.yaml \
      --knowledge pilot_mindmap.json -o report.md -v
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Optional

import requests
import yaml

log = logging.getLogger("generation")


# ══════════════════════════════════════════════════════════
# Config & Prompt loading
# ══════════════════════════════════════════════════════════

def load_model_config(config_path: str | Path) -> dict[str, Any]:
    """Load a provider config YAML (config/gpt.yaml, config/gemini.yaml, …).

    Expected keys: provider, model_name, api_base_url, api_key.
    """
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    for key in ("provider", "model_name", "api_key"):
        if key not in cfg:
            raise ValueError(f"Missing required key '{key}' in {config_path}")
    return cfg


def load_prompts(prompts_dir: str | Path) -> dict[str, str]:
    """Load all *.yaml prompt files from a directory."""
    d = Path(prompts_dir)
    prompts: dict[str, str] = {}
    for f in sorted(d.glob("*.yaml")):
        with open(f, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        prompts[f.stem] = data.get("content", "")
    return prompts


# ══════════════════════════════════════════════════════════
# Paper Index — local paper search
# ══════════════════════════════════════════════════════════

class PaperIndex:
    """Keyword-ranked search over citation-graph & mindmap JSON data."""

    def __init__(self) -> None:
        self.papers: list[dict[str, Any]] = []
        self.anchor: Optional[dict[str, Any]] = None

    # ── loaders ────────────────────────────────────────

    def load_citation_graph(self, path: str | Path) -> None:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.anchor = self.anchor or data.get("anchor")
        for ref in data.get("references", []):
            p = dict(ref.get("paper", {}))
            p["_ref_num"] = ref.get("ref_num")
            p["_source"] = str(path)
            self.papers.append(p)

    def load_mindmap(self, path: str | Path) -> None:
        with open(path, encoding="utf-8") as f:
            tree = json.load(f)
        if not self.anchor and tree.get("type") == "anchor":
            self.anchor = {
                "title": tree.get("title"),
                "abstract": tree.get("abstract"),
                "year": tree.get("year"),
                "venue": tree.get("venue"),
            }
        for branch in tree.get("branches", []):
            ct = branch.get("id")
            for p in branch.get("papers", []):
                paper = {
                    "paper_id": p.get("id"),
                    "title": p.get("title"),
                    "year": p.get("year"),
                    "venue": p.get("venue"),
                    "authors": [{"name": a} for a in (p.get("authors") or [])],
                    "abstract": p.get("abstract"),
                    "doi": p.get("doi"),
                    "citation_type": p.get("citation_type") or ct,
                    "citation_type_confidence": p.get("confidence"),
                    "citation_type_reasoning": p.get("reasoning"),
                    "citation_context": p.get("citation_context"),
                    "cognitive_nodes": p.get("cognitive_nodes", {}),
                    "_source": str(path),
                }
                if not any(
                    ep.get("paper_id") == paper["paper_id"] for ep in self.papers
                ):
                    self.papers.append(paper)

    def load_auto(self, path: str | Path) -> None:
        """Auto-detect JSON format and load accordingly."""
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if "references" in data and "anchor" in data:
            self.load_citation_graph(path)
        elif "branches" in data:
            self.load_mindmap(path)
        else:
            log.warning("Unknown JSON schema in %s — skipped", path)

    # ── extraction ─────────────────────────────────────

    def extract_branches_summary(self) -> str:
        """
        Produce a rich, structured text summary of all papers organised
        by citation_type branch.  This is intended to fill the
        {informations} placeholder in the assistant prompt so the agent
        has full context before it starts planning.
        """
        if not self.papers:
            return "(no papers loaded)"

        groups: dict[str, list[dict[str, Any]]] = {}
        for p in self.papers:
            ct = p.get("citation_type") or "unknown"
            groups.setdefault(ct, []).append(p)

        branch_order = ["derivative", "supportive", "contrastive"]
        ordered_keys = [k for k in branch_order if k in groups]
        ordered_keys += [k for k in groups if k not in ordered_keys]

        TYPE_ROLES = {
            "derivative":  "Foundational work the anchor directly builds upon or extends.",
            "supportive":  "Supporting evidence and corroborating work.",
            "contrastive": "Alternative approaches, competing methods, or conflicting results.",
        }

        lines: list[str] = []
        for ct in ordered_keys:
            papers = groups[ct]
            role = TYPE_ROLES.get(ct, "")
            lines.append(f"=== {ct.upper()} ({len(papers)} papers) ===")
            if role:
                lines.append(role)
            lines.append("")

            for p in papers:
                pid = p.get("paper_id") or p.get("_ref_num") or "?"
                title = p.get("title") or "untitled"
                year = p.get("year") or "?"
                venue = p.get("venue") or ""
                doi = p.get("doi") or ""
                conf = p.get("citation_type_confidence")

                lines.append(f"[{pid}] {title} ({year}{', ' + venue if venue else ''})")
                if doi:
                    lines.append(f"  DOI: {doi}")
                if conf is not None:
                    lines.append(f"  Confidence: {conf:.2f}")

                abstract = (p.get("abstract") or "")[:400]
                if abstract:
                    lines.append(f"  Abstract: {abstract}{'...' if len(p.get('abstract',''))>400 else ''}")

                ctx = p.get("citation_context")
                if ctx:
                    lines.append(f"  Citation context: {ctx[:300]}{'...' if len(ctx)>300 else ''}")

                reasoning = p.get("citation_type_reasoning")
                if reasoning:
                    lines.append(f"  Reasoning: {reasoning[:250]}{'...' if len(reasoning)>250 else ''}")

                cog = p.get("cognitive_nodes") or {}
                cog_parts: list[str] = []
                for node_type in ("claim", "mechanism", "evidence", "boundary", "experiment"):
                    vals = cog.get(node_type) or []
                    if vals:
                        for v in vals:
                            cog_parts.append(f"    - {node_type}: {v}")
                if cog_parts:
                    lines.append("  Cognitive nodes:")
                    lines.extend(cog_parts)

                lines.append("")

        return "\n".join(lines)

    # ── search ─────────────────────────────────────────

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return re.findall(r"\w{2,}", (text or "").lower())

    @staticmethod
    def _paper_text(p: dict[str, Any]) -> str:
        parts = [
            p.get("title", ""),
            p.get("abstract", ""),
            p.get("citation_type_reasoning", ""),
            p.get("citation_context", ""),
        ]
        cog = p.get("cognitive_nodes") or {}
        for vals in cog.values():
            if isinstance(vals, list):
                parts.extend(str(v) for v in vals)
        return " ".join(filter(None, parts))

    def search(self, query: str, top_k: int = 8) -> list[dict[str, Any]]:
        q_tokens = set(self._tokenize(query))
        if not q_tokens:
            return []

        scored: list[tuple[float, dict]] = []
        for p in self.papers:
            p_tokens = Counter(self._tokenize(self._paper_text(p)))
            overlap = sum(p_tokens[t] for t in q_tokens if t in p_tokens)
            if overlap > 0:
                doc_len = sum(p_tokens.values()) or 1
                score = overlap / math.sqrt(doc_len)
                scored.append((score, p))

        scored.sort(key=lambda x: -x[0])
        results = []
        for score, p in scored[:top_k]:
            results.append(
                {
                    "paper_id": p.get("paper_id"),
                    "ref_num": p.get("_ref_num"),
                    "title": p.get("title"),
                    "year": p.get("year"),
                    "venue": p.get("venue"),
                    "doi": p.get("doi"),
                    "abstract": (p.get("abstract") or "")[:600] or None,
                    "citation_type": p.get("citation_type"),
                    "citation_type_confidence": p.get("citation_type_confidence"),
                    "citation_type_reasoning": p.get("citation_type_reasoning"),
                    "citation_context": p.get("citation_context"),
                    "cognitive_nodes": p.get("cognitive_nodes", {}),
                    "relevance_score": round(score, 4),
                }
            )
        return results


# ══════════════════════════════════════════════════════════
# Web search helpers
# ══════════════════════════════════════════════════════════

def _web_search_google(
    query: str, api_key: str, cse_id: str, num: int = 5
) -> list[dict]:
    try:
        r = requests.get(
            "https://www.googleapis.com/customsearch/v1",
            params={"key": api_key, "cx": cse_id, "q": query, "num": num},
            timeout=15,
        )
        r.raise_for_status()
        items = r.json().get("items", [])
        return [
            {
                "title": it.get("title"),
                "snippet": it.get("snippet"),
                "link": it.get("link"),
            }
            for it in items
        ]
    except Exception as e:
        log.warning("Google search failed: %s", e)
        return [{"error": str(e)}]


def _web_search_serper(query: str, api_key: str, num: int = 5) -> list[dict]:
    try:
        r = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": query, "num": num},
            timeout=15,
        )
        r.raise_for_status()
        items = r.json().get("organic", [])
        return [
            {
                "title": it.get("title"),
                "snippet": it.get("snippet"),
                "link": it.get("link"),
            }
            for it in items[:num]
        ]
    except Exception as e:
        log.warning("Serper search failed: %s", e)
        return [{"error": str(e)}]


# ══════════════════════════════════════════════════════════
# Tool specification (provider-agnostic)
# ══════════════════════════════════════════════════════════

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "web_search",
        "description": (
            "Search the web for academic papers, research concepts, or any "
            "supplementary information not available in the local knowledge graph."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query",
                }
            },
            "required": ["query"],
        },
    },
    {
        "name": "local_paper_search",
        "description": (
            "Search the local citation knowledge graph. Returns papers with "
            "title, doi, abstract, citation type "
            "(supportive / contrastive / derivative), and cognitive nodes "
            "(claim, mechanism, evidence, boundary, experiment)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query",
                }
            },
            "required": ["query"],
        },
    },
]


# ══════════════════════════════════════════════════════════
# Agent: OpenAI (GPT-5 and compatible endpoints)
# ══════════════════════════════════════════════════════════

class OpenAIAgent:
    """Agentic loop over OpenAI chat completions with native tool calling."""

    def __init__(
        self, model: str, api_key: str, base_url: str | None = None
    ) -> None:
        from openai import OpenAI

        kw: dict[str, Any] = {"api_key": api_key}
        if base_url:
            kw["base_url"] = base_url
        self.client = OpenAI(**kw)
        self.model = model
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": spec["name"],
                    "description": spec["description"],
                    "parameters": spec["parameters"],
                },
            }
            for spec in TOOL_SPECS
        ]

    def run(
        self,
        messages: list[dict[str, Any]],
        execute_tool: Any,
        *,
        max_turns: int = 30,
        max_tokens: int = 16384,
    ) -> str:
        for turn in range(max_turns):
            log.info("[OpenAI] turn %d/%d  msgs=%d", turn + 1, max_turns, len(messages))
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                max_tokens=max_tokens,
            )
            choice = resp.choices[0]
            msg = choice.message
            messages.append(msg.model_dump())

            if not msg.tool_calls:
                log.info("[OpenAI] generation complete (finish_reason=%s)", choice.finish_reason)
                return msg.content or ""

            for tc in msg.tool_calls:
                fn_name = tc.function.name
                fn_args = json.loads(tc.function.arguments)
                log.info("[OpenAI] → %s(%s)", fn_name, json.dumps(fn_args, ensure_ascii=False)[:120])

                result = execute_tool(fn_name, fn_args)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        log.warning("[OpenAI] max turns (%d) reached — returning last content", max_turns)
        for m in reversed(messages):
            if isinstance(m, dict) and m.get("role") == "assistant" and m.get("content"):
                return m["content"]
        return ""


# ══════════════════════════════════════════════════════════
# Agent: Google Gemini (Gemini-3)
# ══════════════════════════════════════════════════════════

class GeminiAgent:
    """Agentic loop over Google Gemini with native function calling."""

    def __init__(self, model: str, api_key: str) -> None:
        from google import genai
        from google.genai import types

        self.genai = genai
        self.types = types
        self.client = genai.Client(api_key=api_key)
        self.model = model

        self.tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=spec["name"],
                        description=spec["description"],
                        parameters=types.Schema(
                            type="OBJECT",
                            properties={
                                k: types.Schema(
                                    type="STRING",
                                    description=v.get("description", ""),
                                )
                                for k, v in spec["parameters"]["properties"].items()
                            },
                            required=spec["parameters"].get("required", []),
                        ),
                    )
                    for spec in TOOL_SPECS
                ]
            )
        ]

    def run(
        self,
        system_prompt: str,
        user_message: str,
        execute_tool: Any,
        *,
        max_turns: int = 30,
        max_tokens: int = 16384,
    ) -> str:
        types = self.types
        contents = [
            types.Content(role="user", parts=[types.Part(text=user_message)])
        ]
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=self.tools,
            max_output_tokens=max_tokens,
        )

        for turn in range(max_turns):
            log.info("[Gemini] turn %d/%d", turn + 1, max_turns)
            resp = self.client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )
            candidate = resp.candidates[0]
            contents.append(candidate.content)

            fn_calls = [
                part.function_call
                for part in candidate.content.parts
                if part.function_call
            ]
            if not fn_calls:
                text_parts = [p.text for p in candidate.content.parts if p.text]
                log.info("[Gemini] generation complete")
                return "\n".join(text_parts)

            fn_response_parts = []
            for fc in fn_calls:
                fn_name = fc.name
                fn_args = dict(fc.args) if fc.args else {}
                log.info("[Gemini] → %s(%s)", fn_name, json.dumps(fn_args, ensure_ascii=False)[:120])

                result = execute_tool(fn_name, fn_args)
                fn_response_parts.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=fn_name,
                            response={"result": result},
                        )
                    )
                )
            contents.append(types.Content(role="user", parts=fn_response_parts))

        log.warning("[Gemini] max turns (%d) reached", max_turns)
        return ""


# ══════════════════════════════════════════════════════════
# Research Generator (orchestrator)
# ══════════════════════════════════════════════════════════

class ResearchGenerator:
    """
    Orchestrates the full research-report pipeline:
      1. Load prompts + knowledge base
      2. Build initial messages
      3. Run agent loop (tool calls ↔ execution)
      4. Return final report text
    """

    def __init__(
        self,
        *,
        config: dict[str, Any],
        prompts_dir: str | Path,
        knowledge_paths: list[str | Path] | None = None,
        search_provider: str = "serper",
        search_api_key: str = "",
        search_cse_id: str = "",
        max_turns: int = 30,
        max_tokens: int = 16384,
    ) -> None:
        self.provider: str = config["provider"]
        self.model: str = config["model_name"]
        self.api_key: str = config["api_key"]
        self.base_url: str | None = config.get("api_base_url")
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self.search_provider = search_provider
        self.search_api_key = search_api_key or config.get("serper_api_key", "")
        self.search_cse_id = search_cse_id

        # prompts
        self.prompts = load_prompts(prompts_dir)
        self.system_prompt: str = self.prompts.get("system", "")
        self.assistant_template: str = self.prompts.get("assistent", "")

        # knowledge base
        self.index = PaperIndex()
        for p in knowledge_paths or []:
            pp = Path(p)
            if not pp.exists():
                log.warning("Knowledge file not found: %s", pp)
                continue
            try:
                self.index.load_auto(pp)
            except Exception as e:
                log.warning("Failed to load %s: %s", pp, e)
        log.info(
            "Knowledge base: %d papers, anchor=%s",
            len(self.index.papers),
            bool(self.index.anchor),
        )

        # agent — when api_base_url is set the proxy speaks OpenAI format
        # regardless of the underlying provider, so always use OpenAIAgent.
        # Fall back to native SDKs only when talking directly to the provider.
        if self.base_url:
            log.info(
                "Using OpenAI-compatible proxy: %s  (provider=%s, model=%s)",
                self.base_url, self.provider, self.model,
            )
            self.agent: OpenAIAgent | GeminiAgent = OpenAIAgent(
                self.model, self.api_key, self.base_url
            )
        elif self.provider in ("openai", "anthropic"):
            self.agent = OpenAIAgent(self.model, self.api_key)
        elif self.provider == "google":
            self.agent = GeminiAgent(self.model, self.api_key)
        else:
            raise ValueError(f"Unknown provider: {self.provider!r}")

    # ── tool execution ────────────────────────────────

    def _execute_tool(self, name: str, args: dict[str, Any]) -> Any:
        if name == "local_paper_search":
            query = args.get("query", "")
            results = self.index.search(query)
            payload: dict[str, Any] = {"results": results, "total_in_index": len(self.index.papers)}
            if self.index.anchor:
                payload["anchor_title"] = self.index.anchor.get("title")
            return payload

        if name == "web_search":
            query = args.get("query", "")
            if self.search_provider == "google" and self.search_api_key:
                return _web_search_google(query, self.search_api_key, self.search_cse_id)
            if self.search_provider == "serper" and self.search_api_key:
                return _web_search_serper(query, self.search_api_key)
            return {"warning": "No web search API configured — set --search-api-key"}

        return {"error": f"Unknown tool: {name}"}

    # ── message construction ──────────────────────────

    def _build_user_message(self, question: str) -> str:
        """Build the first user message with the research question and
        pre-extracted citation-branch context."""
        # Anchor summary
        anchor_block = ""
        if self.index.anchor:
            anchor_summary = {
                k: v
                for k, v in self.index.anchor.items()
                if k in ("title", "abstract", "year", "venue", "paper_id")
                and v is not None
            }
            anchor_block = (
                "## Anchor Paper\n"
                + json.dumps(anchor_summary, ensure_ascii=False, indent=2)
            )

        # Full extraction from branches (the core context)
        branches_block = self.index.extract_branches_summary()

        informations = "\n\n".join(filter(None, [anchor_block, branches_block]))

        if self.assistant_template:
            msg = self.assistant_template
            msg = msg.replace("{question}", question)
            msg = msg.replace("{informations}", informations)
            return msg

        return (
            f"Research question:\n{question}\n\n"
            f"{informations}\n\n"
            "Use `local_paper_search` to retrieve more details on specific papers. "
            "Use `web_search` for supplementary information. "
            "Follow the roadmap protocol in the system instructions."
        )

    # ── run ────────────────────────────────────────────

    def run(self, question: str) -> str:
        user_msg = self._build_user_message(question)

        if isinstance(self.agent, OpenAIAgent):
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_msg},
            ]
            return self.agent.run(
                messages,
                self._execute_tool,
                max_turns=self.max_turns,
                max_tokens=self.max_tokens,
            )

        if isinstance(self.agent, GeminiAgent):
            return self.agent.run(
                system_prompt=self.system_prompt,
                user_message=user_msg,
                execute_tool=self._execute_tool,
                max_turns=self.max_turns,
                max_tokens=self.max_tokens,
            )

        raise TypeError(f"Unknown agent type: {type(self.agent)}")


# ══════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════

def main() -> None:
    ap = argparse.ArgumentParser(
        description="Agentic research report generation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            '  python generation.py "research question" --config config/gpt.yaml \\\n'
            "      --knowledge citation_relation/pilot_mindmap.json\n"
            "\n"
            '  python generation.py "..." --config config/gemini.yaml \\\n'
            "      --knowledge pilot_mindmap.json -o report.md -v\n"
        ),
    )
    ap.add_argument("question", help="Research question to investigate")
    ap.add_argument(
        "--config", "-c",
        required=True,
        help="Path to provider config YAML (e.g. config/gpt.yaml)",
    )

    grp_know = ap.add_argument_group("Knowledge")
    grp_know.add_argument(
        "--knowledge", "-k",
        nargs="+",
        default=[],
        help="Paths to citation_graph / mindmap JSON files",
    )
    grp_know.add_argument(
        "--prompts-dir",
        default=str(Path(__file__).resolve().parent.parent / "prompts"),
        help="Directory containing system.yaml and assistent.yaml",
    )

    grp_search = ap.add_argument_group("Web search")
    grp_search.add_argument("--search-provider", choices=["google", "serper"], default="serper")
    grp_search.add_argument("--search-api-key", default=os.environ.get("SEARCH_API_KEY", ""))
    grp_search.add_argument("--search-cse-id", default=os.environ.get("SEARCH_CSE_ID", ""))

    grp_gen = ap.add_argument_group("Generation")
    grp_gen.add_argument("--max-turns", type=int, default=30, help="Max agent turns")
    grp_gen.add_argument("--max-tokens", type=int, default=16384, help="Max output tokens per turn")
    grp_gen.add_argument("--output", "-o", default=None, help="Write report to file")
    grp_gen.add_argument("--verbose", "-v", action="store_true")

    args = ap.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s  %(message)s",
        stream=sys.stderr,
    )

    config = load_model_config(args.config)
    log.info(
        "Config: provider=%s  model=%s  base_url=%s",
        config["provider"], config["model_name"], config.get("api_base_url", "(default)"),
    )

    gen = ResearchGenerator(
        config=config,
        prompts_dir=args.prompts_dir,
        knowledge_paths=args.knowledge,
        search_provider=args.search_provider,
        search_api_key=args.search_api_key,
        search_cse_id=args.search_cse_id,
        max_turns=args.max_turns,
        max_tokens=args.max_tokens,
    )

    log.info("Question: %s", args.question[:120])

    t0 = time.time()
    report = gen.run(args.question)
    elapsed = time.time() - t0

    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"\n✓ Report written to {args.output}  ({elapsed:.1f}s)", file=sys.stderr)
    else:
        print(report)
        print(f"\n--- generated in {elapsed:.1f}s ---", file=sys.stderr)


if __name__ == "__main__":
    main()
