#!/usr/bin/env python3
"""
mindmap_builder.py
───────────────────
Input:  citation_graph JSON (output of citation_graph_builder_v2.py)
Output: 
  1. mindmap.json  — structured tree (machine-readable, reward计算用)
  2. mindmap.md    — markdown outline (human-readable, 快速验证用)
  3. mindmap.html  — interactive visualization (浏览器查看)

Pipeline:
  1. Load citation graph
  2. Claude: extract cognitive nodes (claim/mechanism/evidence/boundary/experiment)
     for each reference that has an abstract
  3. Build tree: anchor → [supportive/contrastive/derivative] → papers → cognitive nodes
  4. Write outputs

Usage:
  python mindmap_builder.py citation_graph.json --claude-key KEY
  python mindmap_builder.py citation_graph.json --claude-key KEY --skip-cognitive
"""

import json, re, time, argparse, sys
from pathlib import Path
from typing import Optional
import requests

CLAUDE_ENDPOINT = "http://35.220.164.252:3888/v1/messages"
CLAUDE_MODEL    = "claude-opus-4-6"

# ══════════════════════════════════════════════════════
# Claude helper
# ══════════════════════════════════════════════════════

def _claude(system, user, api_key, max_tokens=600):
    r = requests.post(
        CLAUDE_ENDPOINT,
        headers={"x-api-key": api_key,
                 "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": CLAUDE_MODEL, "max_tokens": max_tokens,
              "system": system,
              "messages": [{"role": "user", "content": user}]},
        timeout=40,
    )
    r.raise_for_status()
    return r.json()["content"][0]["text"]

def _parse_json(text):
    txt = text.strip().replace("```json","").replace("```","").strip()
    return json.loads(txt)


# ══════════════════════════════════════════════════════
# Step 2: extract cognitive nodes
# ══════════════════════════════════════════════════════

SYS_COGNITIVE = """\
You are a scientific knowledge extraction expert.
Given a paper's title, abstract, and its citation context in an anchor paper,
extract structured cognitive nodes.

Each node type captures a different epistemic role:
  claim      — the paper's core assertion or finding (1-2 sentences max)
  mechanism  — causal explanation for WHY the claim holds
  evidence   — concrete experimental results supporting the claim (numbers/data if available)
  boundary   — conditions under which the claim holds or fails (limitations/scope)
  experiment — key experimental setup or methodology used

Rules:
- Extract AT MOST 2 nodes per type
- Each node must be a single concise sentence
- If a type cannot be extracted from the available text, use empty list []
- Focus on information RELEVANT to the anchor paper's topic

Respond ONLY with JSON, no markdown:
{
  "claim":      [string],
  "mechanism":  [string],
  "evidence":   [string],
  "boundary":   [string],
  "experiment": [string]
}"""

USR_COGNITIVE = """\
Title: {title}

Abstract:
{abstract}

Citation context (how this paper is cited in the anchor):
{context}"""

def extract_cognitive_nodes(title, abstract, context, api_key):
    if not abstract:
        return {"claim":[],"mechanism":[],"evidence":[],"boundary":[],"experiment":[]}
    resp = _claude(
        SYS_COGNITIVE,
        USR_COGNITIVE.format(
            title=title,
            abstract=abstract[:1500],
            context=context or "(not available)",
        ),
        api_key, max_tokens=700,
    )
    try:
        return _parse_json(resp)
    except Exception:
        return {"claim":[],"mechanism":[],"evidence":[],"boundary":[],"experiment":[]}


# ══════════════════════════════════════════════════════
# Step 3: build mindmap tree
# ══════════════════════════════════════════════════════

CITATION_TYPES = ["derivative", "contrastive", "supportive"]

TYPE_DESCRIPTIONS = {
    "derivative":  "Theoretical foundations & method sources",
    "contrastive": "Alternative approaches & competing methods",
    "supportive":  "Supporting evidence & corroborating work",
}

def build_mindmap(citation_graph, api_key, skip_cognitive=False, verbose=True):

    def log(msg):
        if verbose: print(msg, file=sys.stderr)

    anchor = citation_graph["anchor"]
    refs   = citation_graph["references"]

    # group refs by citation type
    groups = {ct: [] for ct in CITATION_TYPES}
    for r in refs:
        ct = r["paper"].get("citation_type")
        if ct in groups:
            groups[ct].append(r)

    log(f"\n[building mindmap]")
    log(f"  anchor: {anchor['title'][:70]}")
    for ct in CITATION_TYPES:
        log(f"  {ct:12s}: {len(groups[ct])} papers")

    # build tree
    tree = {
        "id":       "anchor",
        "type":     "anchor",
        "title":    anchor["title"],
        "abstract": anchor["abstract"],
        "year":     anchor["year"],
        "venue":    anchor["venue"],
        "branches": []
    }

    for ct in CITATION_TYPES:
        papers = groups[ct]
        if not papers:
            continue

        branch = {
            "id":          ct,
            "type":        "citation_type",
            "label":       ct.upper(),
            "description": TYPE_DESCRIPTIONS[ct],
            "count":       len(papers),
            "papers":      []
        }

        for idx, r in enumerate(papers):
            p = r["paper"]
            log(f"  [{ct}][{idx+1}/{len(papers)}] {p['title'][:55]}")

            # extract cognitive nodes
            if skip_cognitive or not p.get("abstract"):
                cognitive = {"claim":[],"mechanism":[],"evidence":[],"boundary":[],"experiment":[]}
                if not skip_cognitive and not p.get("abstract"):
                    log(f"    skip cognitive (no abstract)")
            else:
                log(f"    extracting cognitive nodes...")
                cognitive = extract_cognitive_nodes(
                    title    = p["title"],
                    abstract = p.get("abstract",""),
                    context  = p.get("citation_context",""),
                    api_key  = api_key,
                )
                node_counts = {k: len(v) for k, v in cognitive.items() if v}
                log(f"    → {node_counts}")
                time.sleep(0.3)

            paper_node = {
                "id":               p["paper_id"],
                "type":             "paper",
                "title":            p["title"],
                "year":             p["year"],
                "venue":            p["venue"],
                "authors":          [a["name"] for a in (p.get("authors") or [])[:3]],
                "citation_type":    ct,
                "confidence":       p.get("citation_type_confidence"),
                "reasoning":        p.get("citation_type_reasoning"),
                "citation_context": p.get("citation_context"),
                "abstract":         p.get("abstract"),
                "cognitive_nodes":  cognitive,
                "doi":              p.get("doi"),
                "url":              p.get("url"),
            }
            branch["papers"].append(paper_node)

        tree["branches"].append(branch)

    return tree


# ══════════════════════════════════════════════════════
# Output 1: mindmap.json
# ══════════════════════════════════════════════════════

def write_json(tree, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(tree, f, ensure_ascii=False, indent=2)


# ══════════════════════════════════════════════════════
# Output 2: mindmap.md  (human-readable outline)
# ══════════════════════════════════════════════════════

COGNITIVE_ICONS = {
    "claim":      "💡",
    "mechanism":  "⚙️",
    "evidence":   "📊",
    "boundary":   "⚠️",
    "experiment": "🔬",
}

def write_markdown(tree, path):
    lines = []
    lines.append(f"# {tree['title']}")
    lines.append(f"\n> {(tree.get('abstract') or '')[:300]}...\n")

    for branch in tree["branches"]:
        ct = branch["id"]
        lines.append(f"\n## {branch['label']} — {branch['description']} ({branch['count']} papers)\n")

        for p in branch["papers"]:
            year  = f"({p['year']})" if p.get("year") else ""
            venue = p.get("venue") or ""
            conf  = f"conf={p['confidence']:.2f}" if p.get("confidence") else ""
            lines.append(f"### {p['title']} {year}")
            lines.append(f"*{venue}* · {conf}")
            if p.get("citation_context"):
                lines.append(f"\n> **Context:** {p['citation_context'][:200]}")

            cog = p.get("cognitive_nodes") or {}
            has_any = any(cog.get(k) for k in COGNITIVE_ICONS)
            if has_any:
                lines.append("\n**Cognitive nodes:**")
                for node_type, icon in COGNITIVE_ICONS.items():
                    nodes = cog.get(node_type, [])
                    for n in nodes:
                        lines.append(f"- {icon} **{node_type}**: {n}")

            if p.get("reasoning"):
                lines.append(f"\n*Reasoning: {p['reasoning'][:150]}*")
            lines.append("")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# ══════════════════════════════════════════════════════
# Output 3: mindmap.html  (interactive visualization)
# ══════════════════════════════════════════════════════

def write_html(tree, path):
    # serialize tree for JS
    tree_json = json.dumps(tree, ensure_ascii=False)

    type_colors = {
        "derivative":  "#a78bfa",
        "contrastive": "#f87171",
        "supportive":  "#4ade80",
    }
    colors_json = json.dumps(type_colors)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Citation Mindmap — {tree['title'][:60]}</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #0f0f13;
        color: #e0e0f0; font-size: 14px; }}
#app {{ display: flex; height: 100vh; overflow: hidden; }}

/* sidebar */
#sidebar {{ width: 320px; min-width: 320px; background: #16161e;
           border-right: 1px solid #2a2a3a; overflow-y: auto;
           display: flex; flex-direction: column; }}
#sidebar-header {{ padding: 16px; border-bottom: 1px solid #2a2a3a; }}
#sidebar-header h2 {{ font-size: 13px; font-weight: 600;
                      color: #a0a0c0; text-transform: uppercase;
                      letter-spacing: 1px; margin-bottom: 8px; }}
#anchor-title {{ font-size: 14px; font-weight: 500; line-height: 1.4; }}

/* branch sections */
.branch-section {{ border-bottom: 1px solid #2a2a3a; }}
.branch-header {{ padding: 10px 16px; cursor: pointer; display: flex;
                  align-items: center; gap: 8px; user-select: none;
                  transition: background 0.15s; }}
.branch-header:hover {{ background: #1e1e2e; }}
.branch-dot {{ width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }}
.branch-label {{ font-size: 12px; font-weight: 600; }}
.branch-count {{ font-size: 11px; color: #606080; margin-left: auto; }}
.branch-papers {{ display: none; }}
.branch-papers.open {{ display: block; }}

/* paper items */
.paper-item {{ padding: 8px 16px 8px 32px; cursor: pointer;
               border-bottom: 1px solid #1a1a26;
               transition: background 0.1s; }}
.paper-item:hover {{ background: #1e1e2e; }}
.paper-item.active {{ background: #22223a; border-left: 2px solid #60a5fa; }}
.paper-title {{ font-size: 12px; line-height: 1.4; margin-bottom: 3px; }}
.paper-meta {{ font-size: 11px; color: #606080; }}
.conf-badge {{ display: inline-block; font-size: 10px; padding: 1px 5px;
               border-radius: 3px; margin-left: 4px; font-family: monospace; }}

/* detail panel */
#detail {{ flex: 1; overflow-y: auto; padding: 24px; }}
#detail-empty {{ display: flex; align-items: center; justify-content: center;
                 height: 100%; color: #404060; font-size: 13px; }}
#detail-content {{ display: none; max-width: 720px; }}
#detail-content.show {{ display: block; }}
.detail-type-badge {{ display: inline-block; font-size: 11px; font-weight: 700;
                      padding: 3px 10px; border-radius: 20px; margin-bottom: 12px;
                      font-family: monospace; text-transform: uppercase; }}
.detail-title {{ font-size: 18px; font-weight: 600; line-height: 1.4;
                 margin-bottom: 6px; }}
.detail-meta {{ font-size: 12px; color: #7070a0; margin-bottom: 16px; }}
.section {{ margin-bottom: 20px; }}
.section-label {{ font-size: 11px; font-weight: 700; text-transform: uppercase;
                  letter-spacing: 1px; color: #7070a0; margin-bottom: 8px; }}
.context-box {{ background: #1a1a2e; border-left: 3px solid #378add;
                padding: 10px 14px; border-radius: 4px; font-size: 13px;
                line-height: 1.6; color: #c0c0e0; font-style: italic; }}
.reasoning-box {{ background: #1a1a26; padding: 10px 14px; border-radius: 4px;
                  font-size: 12px; line-height: 1.6; color: #9090b0; }}

/* cognitive nodes */
.cog-grid {{ display: flex; flex-direction: column; gap: 8px; }}
.cog-card {{ background: #1a1a26; border: 1px solid #2a2a3a;
             border-radius: 7px; padding: 10px 12px; }}
.cog-card-header {{ display: flex; align-items: center; gap: 6px;
                    margin-bottom: 4px; }}
.cog-icon {{ font-size: 14px; }}
.cog-type {{ font-size: 11px; font-weight: 700; text-transform: uppercase;
             letter-spacing: 0.5px; }}
.cog-text {{ font-size: 12px; line-height: 1.5; color: #b0b0d0; }}

/* abstract */
.abstract-box {{ font-size: 12px; line-height: 1.7; color: #9090b0;
                 max-height: 120px; overflow: hidden; position: relative;
                 cursor: pointer; }}
.abstract-box.expanded {{ max-height: none; }}
.abstract-box::after {{ content: ''; position: absolute; bottom: 0; left: 0;
                         right: 0; height: 30px;
                         background: linear-gradient(transparent, #0f0f13); }}
.abstract-box.expanded::after {{ display: none; }}

/* stats bar */
#stats-bar {{ padding: 10px 16px; background: #12121a;
              border-top: 1px solid #2a2a3a; margin-top: auto; }}
.stats-row {{ display: flex; gap: 12px; }}
.stat-item {{ font-size: 11px; color: #606080; }}
.stat-item span {{ color: #a0a0c0; font-weight: 600; }}
</style>
</head>
<body>
<div id="app">
  <div id="sidebar">
    <div id="sidebar-header">
      <h2>Citation Mindmap</h2>
      <div id="anchor-title"></div>
    </div>
    <div id="branches"></div>
    <div id="stats-bar">
      <div class="stats-row" id="stats-row"></div>
    </div>
  </div>
  <div id="detail">
    <div id="detail-empty">← Select a paper to view details</div>
    <div id="detail-content"></div>
  </div>
</div>

<script>
const TREE   = {tree_json};
const COLORS = {colors_json};
const ICONS  = {{
  claim: "💡", mechanism: "⚙️", evidence: "📊",
  boundary: "⚠️", experiment: "🔬"
}};
const COG_COLORS = {{
  claim: "#60a5fa", mechanism: "#a78bfa", evidence: "#4ade80",
  boundary: "#fbbf24", experiment: "#f87171"
}};

let selectedId = null;

function init() {{
  document.getElementById("anchor-title").textContent = TREE.title;

  const branchDiv = document.getElementById("branches");
  TREE.branches.forEach(branch => {{
    const color = COLORS[branch.id] || "#888";
    const sec = document.createElement("div");
    sec.className = "branch-section";

    const hdr = document.createElement("div");
    hdr.className = "branch-header";
    hdr.innerHTML = `
      <div class="branch-dot" style="background:${{color}}"></div>
      <div class="branch-label" style="color:${{color}}">${{branch.label}}</div>
      <div style="font-size:11px;color:#505070;flex:1">${{branch.description}}</div>
      <div class="branch-count">${{branch.count}}</div>
    `;
    const papersDiv = document.createElement("div");
    papersDiv.className = "branch-papers open";
    hdr.onclick = () => papersDiv.classList.toggle("open");

    branch.papers.forEach(p => {{
      const conf = p.confidence ? (p.confidence*100).toFixed(0)+"%" : "";
      const item = document.createElement("div");
      item.className = "paper-item";
      item.dataset.id = p.id;
      item.innerHTML = `
        <div class="paper-title">${{p.title}}</div>
        <div class="paper-meta">
          ${{p.year || ""}} ${{p.venue ? "· "+p.venue : ""}}
          ${{conf ? `<span class="conf-badge" style="background:${{color}}22;color:${{color}}">${{conf}}</span>` : ""}}
        </div>
      `;
      item.onclick = () => showDetail(p, branch.id, color);
      papersDiv.appendChild(item);
    }});

    sec.appendChild(hdr);
    sec.appendChild(papersDiv);
    branchDiv.appendChild(sec);
  }});

  // stats bar
  const statsRow = document.getElementById("stats-row");
  TREE.branches.forEach(b => {{
    const color = COLORS[b.id] || "#888";
    statsRow.innerHTML += `<div class="stat-item">
      <span style="color:${{color}}">${{b.label}}</span> ${{b.count}}
    </div>`;
  }});
  const total = TREE.branches.reduce((s,b)=>s+b.count,0);
  statsRow.innerHTML += `<div class="stat-item">Total <span>${{total}}</span></div>`;
}}

function showDetail(p, ctType, color) {{
  // highlight sidebar
  document.querySelectorAll(".paper-item").forEach(el => el.classList.remove("active"));
  document.querySelector(`[data-id="${{p.id}}"]`)?.classList.add("active");

  const empty   = document.getElementById("detail-empty");
  const content = document.getElementById("detail-content");
  empty.style.display = "none";
  content.className = "show";

  const cog = p.cognitive_nodes || {{}};
  const cogHtml = Object.entries(ICONS).map(([type, icon]) => {{
    const nodes = cog[type] || [];
    if (!nodes.length) return "";
    return nodes.map(n => `
      <div class="cog-card">
        <div class="cog-card-header">
          <span class="cog-icon">${{icon}}</span>
          <span class="cog-type" style="color:${{COG_COLORS[type]}}">${{type}}</span>
        </div>
        <div class="cog-text">${{n}}</div>
      </div>
    `).join("");
  }}).join("");

  const authorsStr = (p.authors||[]).join(", ") + (p.authors?.length > 3 ? " et al." : "");

  content.innerHTML = `
    <div class="detail-type-badge" style="background:${{color}}22;color:${{color}};border:1px solid ${{color}}44">
      ${{ctType}}
    </div>
    <div class="detail-title">${{p.title}}</div>
    <div class="detail-meta">
      ${{authorsStr ? authorsStr+" · " : ""}}
      ${{p.year||""}} ${{p.venue ? "· "+p.venue : ""}}
      ${{p.doi ? `· <a href="https://doi.org/${{p.doi}}" target="_blank" style="color:#60a5fa">DOI</a>` : ""}}
    </div>

    ${{p.citation_context ? `
    <div class="section">
      <div class="section-label">Citation context</div>
      <div class="context-box">"${{p.citation_context}}"</div>
    </div>` : ""}}

    ${{cogHtml ? `
    <div class="section">
      <div class="section-label">Cognitive nodes</div>
      <div class="cog-grid">${{cogHtml}}</div>
    </div>` : ""}}

    ${{p.abstract ? `
    <div class="section">
      <div class="section-label">Abstract</div>
      <div class="abstract-box" onclick="this.classList.toggle('expanded')">${{p.abstract}}</div>
    </div>` : ""}}

    ${{p.reasoning ? `
    <div class="section">
      <div class="section-label">Classification reasoning</div>
      <div class="reasoning-box">${{p.reasoning}}</div>
    </div>` : ""}}
  `;
}}

init();
</script>
</body>
</html>"""

    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


# ══════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════

def main():
    ap = argparse.ArgumentParser(
        description="Build citation mindmap from citation_graph JSON"
    )
    ap.add_argument("input",          help="citation_graph JSON from citation_graph_builder_v2.py")
    ap.add_argument("--out-prefix",   default=None,
                    help="Output prefix (default: input stem)")
    ap.add_argument("--claude-key",   required=True)
    ap.add_argument("--skip-cognitive", action="store_true",
                    help="Skip cognitive node extraction (faster, structure only)")
    ap.add_argument("--quiet",        action="store_true")
    args = ap.parse_args()

    with open(args.input, encoding="utf-8") as f:
        cg = json.load(f)

    prefix = args.out_prefix or str(Path(args.input).stem) + "_mindmap"

    tree = build_mindmap(
        citation_graph = cg,
        api_key        = args.claude_key,
        skip_cognitive = args.skip_cognitive,
        verbose        = not args.quiet,
    )

    json_path = prefix + ".json"
    md_path   = prefix + ".md"
    html_path = prefix + ".html"

    write_json(tree, json_path)
    write_markdown(tree, md_path)
    write_html(tree, html_path)

    total = sum(b["count"] for b in tree["branches"])
    print(f"\n✓  JSON : {json_path}")
    print(f"   MD   : {md_path}")
    print(f"   HTML : {html_path}")
    print(f"\n   Papers: {total}")
    for b in tree["branches"]:
        print(f"   {b['label']:12s}: {b['count']}")

if __name__ == "__main__":
    main()
