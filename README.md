# SciProdBench

[English](README.md) | [简体中文](README.zh-CN.md)

**Evaluating and Improving Scientific Research by AI Agents**

[Benchmark](#sciprodbench-benchmark) · [EulerFlow](#eulerflow) · [Results](#results) · [Quick Start](#quick-start) · [Dataset](benchmarks/sciprodbench/original/README.md)

## Overview

AI agents can retrieve literature, design experiments, and write research reports. Whether their conclusions are supported by evidence synthesis and correct computation remains difficult to assess.

**SciProdBench** contains **184 research tasks** across Biology, Chemistry, Computer Science, and Physics, covering problem formulation, literature research, experiment design, analysis, and reporting. Report rubrics assess evidence synthesis and scientific reasoning, while hidden executable tests verify computational artifacts. Tasks and scoring criteria are derived from the same scientific evidence subgraph.

The paper makes three contributions:

- **SciProdBench:** report rubrics and executable tests separately assess evidence synthesis and computational correctness on the same tasks that require computation.
- **Joint task–verifier construction:** tasks and traceable verifiers are derived from shared scientific evidence graphs and refined through auditing, independent solver attempts, and expert review.
- **EulerFlow:** a research harness that delegates work by deliverable and checks artifacts and execution records before accepting findings, improving mean RR and RRE performance on two backbone models.

![SciProdBench overview](benchmarks/sciprodbench/assets/overview.png)

## SciProdBench Benchmark

### Task Overview

The benchmark contains **153 RR tasks** and **31 RRE tasks**, spanning **23 subdomains**.

| Mode | Task requirements | Evaluation targets |
|---|---|---|
| Retrieval and Reasoning (RR) | Retrieve evidence, synthesize findings, and produce a research report | Scientific reasoning and evidence support in the report |
| Retrieval, Reasoning, and Execution (RRE) | In addition to RR, perform scientific computation, submit code and verifiable artifacts, and incorporate the results into the report | The report and the correctness of computational artifacts |

Tasks in the paper use the Harbor format, with containerized environments, working directories, and hidden verifiers.

### Scientific Evidence Graphs

The source corpus contains **868 papers**, including 139 with associated code repositories, along with 1,048 data artifacts. The pipeline extracts experiments, evidence, claims, mechanisms, assumptions, boundaries, formulations, contrasts with prior work, and open questions. These are organized into scientific evidence graphs with source attribution and enriched through retrieval.

Node attributes in each evidence subgraph are divided into exposed and withheld views. For example, experiment setups and input data are exposed to the agent, while reference outcomes are withheld for verifier construction.

[Graph Construction and Question Generation](ResearchFish/README.md) · [Rubric Generation](researchrubrics_harness/README.md)

### Dataset Composition

| Discipline | Tasks |
|---|---:|
| Biology | 45 |
| Chemistry | 45 |
| Computer Science | 50 |
| Physics | 44 |
| **Total** | **184** |

Each subdomain contains 3–15 tasks. The 31 RRE tasks cover 11 subdomains whose source papers provide runnable code and reference results for checking computational outputs.

## EulerFlow

**EulerFlow** is the multi-agent research harness introduced in the paper.

- **Architecture:** a Coordinator delegates evidence retrieval and synthesis to Research Agents and sandboxed computation to Coding Agents. Workers of the same type can run concurrently, return structured reports, and save artifacts to a shared filesystem.
- **Shared plan:** the plan records task scopes, expected artifacts, statuses, and delivery notes. Workers report progress; the Coordinator decides whether to accept their submissions.
- **Review and revision:** the Coordinator opens submitted files and checks reported values and conclusions against saved results and execution logs. Submissions with missing evidence or inconsistent results are returned for revision.

## Results

The paper evaluates nine models under a shared base harness and compares Claude Code, Codex, and EulerFlow. Claude Code uses Claude-Opus-4.8, Codex uses GPT-5.5, and EulerFlow is evaluated with both Claude-Opus-4.8 and DeepSeek-V4-Pro.

Results from the paper's main table.

![SciProdBench main results](benchmarks/sciprodbench/assets/main-results.png)

## Data

The [original task package](benchmarks/sciprodbench/original/README.md) contains instructions for 184 tasks and 3,595 rubric items. File paths and hashes are listed in the [task manifest](benchmarks/sciprodbench/original/manifest.json).

**To be added:** complete execution environments, task attachments, and hidden verifiers.

## Installation

Requires Python 3.11–3.13 and uv.

```bash
git clone --branch release/sciprodbench-clean https://github.com/CMarsRover/SciProdBench.git
cd SciProdBench
uv sync --project EulerFlow
```

For the Docker backend, add `--extra sandbox-docker`. E2B is included in the standard dependencies. See the [EulerFlow guide](EulerFlow/README.md#一安装) for backend configuration.

## Quick Start

Set `model_name` in [the model configuration](EulerFlow/config/llm/base_custom.yaml), then configure the model endpoint and retrieval services. Replace the credentials and output path below with your settings; use an output directory outside the repository.

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_BASE_URL="https://api.openai.com/v1"
export SERPER_API_KEY="your-serper-key"
export JINA_API_KEY="your-jina-key"

cd EulerFlow
uv run python scripts/run_single_task.py \
  --config config/agent_multi_deep_research.yaml \
  --task-question "Your research question" \
  --output-dir /absolute/path/to/runs/eulerflow-example
```

Pass attachments with `--file-path`. For batch tasks, computation configurations, and the WebUI, see the [EulerFlow guide](EulerFlow/README.md) and [WebUI documentation](EulerFlow/docs/architecture/webapp.md).

## Evaluation

The [standalone report evaluator](EulerFlow/eval_rubric/README.md) scores saved reports without rerunning EulerFlow. From the repository root, use `python -m EulerFlow.eval_rubric.run --help`. Supply an evaluation manifest with the model, report and rubric paths for each task. RRE also uses the binary verifier result from the same trial.

Use `--dry-run` to check the inputs or `--verdicts` to recompute scores offline from matching judgments. Both modes work with standard Python. The guide covers Judge dependencies and configuration for new judgments.

## License and Acknowledgments

The code is licensed under [Apache-2.0](LICENSE). EulerFlow builds on and extends MiroFlow; see [NOTICE](NOTICE) for upstream attribution and copyright notices. Sources and rights information for the paper example are provided in the [example directory](ResearchFish/examples/paper/README.md). Dataset provenance and release scope are described in the [original task package](benchmarks/sciprodbench/original/README.md).
