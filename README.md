<h1 align="center">
  <img src="benchmarks/sciprodbench/assets/sciprodbench-title.svg" alt="SciProdBench" width="272" height="48">
</h1>

<p align="center"><em>Evaluating and Improving Scientific Research by AI Agents</em></p>

<p align="center">
  <strong><a href="#sciprodbench-benchmark">Benchmark</a> &nbsp;·&nbsp; <a href="#eulerflow">EulerFlow</a> &nbsp;·&nbsp; <a href="#results">Results</a> &nbsp;·&nbsp; <a href="#installation">Quick Start</a> &nbsp;·&nbsp; <a href="#data">Dataset</a></strong>
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a>
</p>

![sciprodbench-RRE-example · 9-second preview at 30 fps](benchmarks/sciprodbench/assets/sciprodbench-RRE-example.gif)

<p align="center">
  <a href="benchmarks/sciprodbench/assets/sciprodbench-RRE-example.mp4">▶ sciprodbench-RRE-example (59 s, Chinese, MP4)</a>
</p>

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

[Graph Construction and Question Generation](ResearchFish/README.md#english) · [Rubric Generation](researchrubrics/README.md#english)

### Dataset Composition

The paper evaluates 184 tasks across 23 subdomains. Each subdomain contributes 3–15 tasks. Eleven subdomains include RRE tasks with runnable code and reference results.

<table>
  <tbody>
    <tr>
      <th align="left">Discipline</th>
      <th align="right">RR</th>
      <th align="right">RRE</th>
      <th align="right">Total</th>
      <td rowspan="6" width="60%" align="center" valign="middle">
        <a href="benchmarks/sciprodbench/assets/fig_task_distribution.pdf"><img src="benchmarks/sciprodbench/assets/fig_task_distribution.png" width="100%" alt="Tasks by subdomain, with hatched segments showing execution tasks"></a>
      </td>
    </tr>
    <tr>
      <td align="left">Biology</td>
      <td align="right">40</td>
      <td align="right">5</td>
      <td align="right">45</td>
    </tr>
    <tr>
      <td align="left">Chemistry</td>
      <td align="right">35</td>
      <td align="right">10</td>
      <td align="right">45</td>
    </tr>
    <tr>
      <td align="left">Computer Science</td>
      <td align="right">43</td>
      <td align="right">7</td>
      <td align="right">50</td>
    </tr>
    <tr>
      <td align="left">Physics</td>
      <td align="right">35</td>
      <td align="right">9</td>
      <td align="right">44</td>
    </tr>
    <tr>
      <td align="left"><strong>Total</strong></td>
      <td align="right"><strong>153</strong></td>
      <td align="right"><strong>31</strong></td>
      <td align="right"><strong>184</strong></td>
    </tr>
  </tbody>
</table>

## EulerFlow

**EulerFlow** is the multi-agent research harness introduced in the paper.

- **Architecture:** a Coordinator delegates evidence retrieval and synthesis to Research Agents and sandboxed computation to Coding Agents. Workers of the same type can run concurrently, return structured reports, and save artifacts to a shared filesystem.
- **Shared plan:** the plan records task scopes, expected artifacts, statuses, and delivery notes. Workers report progress; the Coordinator decides whether to accept their submissions.
- **Review and revision:** the Coordinator opens submitted files and checks reported values and conclusions against saved results and execution logs. Submissions with missing evidence or inconsistent results are returned for revision.

### Installation

Use Python 3.11–3.13 and `uv`. The multi-agent literature search below runs without Docker.

```bash
git clone https://github.com/CMarsRover/SciProdBench.git
cd SciProdBench/EulerFlow
uv sync --locked
cp -n .env.template .env
uv run --locked python scripts/run_single_task.py --help
```

The last command prints CLI help without using API keys. `cp -n` preserves an existing `.env`.

### Quick Start

Configure two files in `EulerFlow/`.

1. Fill in your local `.env` using the [environment template](EulerFlow/.env.template). Set `OPENAI_BASE_URL` and `OPENAI_API_KEY` for the same OpenAI-compatible Chat Completions endpoint with tool calling enabled.
2. Set `model_name` in the [model configuration](EulerFlow/config/llm/base_custom.yaml) to a model ID served by that endpoint. The coordinator and research workers share this configuration.

For this example, add `SERPER_API_KEY` for search and `JINA_API_KEY` for reading web pages to `.env`. Set `SUMMARY_LLM_BASE_URL`, `SUMMARY_LLM_API_KEY`, and `SUMMARY_LLM_MODEL_NAME` for page summaries.

```bash
uv run --locked python scripts/run_single_task.py \
  --config config/agent_multi_deep_research.yaml \
  --task-question "Compare two methods for detecting exoplanets. Cite sources and explain each method’s limitations." \
  --output-dir "$HOME/eulerflow-runs/exoplanets"
```

Find the report and run logs in `$HOME/eulerflow-runs/exoplanets`. Use `--file-path` to attach files. For the Docker compute backend, run `uv sync --locked --extra sandbox-docker`. See the [EulerFlow guide](EulerFlow/README.md#english) for more configurations.

## Results

The paper evaluates nine models under a shared base harness and compares Claude Code, Codex, and EulerFlow. Claude Code uses Claude-Opus-4.8, Codex uses GPT-5.5, and EulerFlow is evaluated with both Claude-Opus-4.8 and DeepSeek-V4-Pro.

Results from the paper's main table.

![SciProdBench main results](benchmarks/sciprodbench/assets/main-results.png)

### Paired RRE Results

Both the report score and the executable pass rate come from the same runs on all 31 RRE tasks. A task passes only if every check passes.

Arrows show the change from the base harness to the listed harness. Δ equals harness minus base, with pass rate changes in percentage points (pp). We computed 95% confidence intervals by resampling paired tasks 10,000 times. W/L counts tasks passed only by the listed harness / only by the base.

| Model | Harness | Report score (Δ [95% CI]) | Pass rate % (Δ pp [95% CI]) | W/L |
|---|---|---:|---:|---:|
| Claude-Opus-4.8 | EulerFlow | 40.8 → 49.2 (+8.4 [+2.5, +17.2]) | 51.6 → 58.1 (+6.5 [−9.7, +22.6]) | 4/2 |
| DeepSeek-V4-Pro | EulerFlow | 45.5 → 38.6 (−6.9 [−17.8, −1.2]) | 22.6 → 41.9 (+19.4 [+3.2, +35.5]) | 7/1 |
| Claude-Opus-4.8 | Claude Code | 40.8 → 56.0 (+15.2 [+1.7, +22.9]) | 51.6 → 45.2 (−6.5 [−22.6, +9.7]) | 2/4 |
| GPT-5.5 | Codex | 49.8 → 61.3 (+11.5 [+3.6, +19.8]) | 64.5 → 61.3 (−3.2 [−16.1, +9.7]) | 2/3 |


## Data

The [release manifest](benchmarks/sciprodbench/tasks/manifest.json) lists 184 tasks and 3,581 rubric items, with file paths and hashes.

| Mode | Input for the agent | Evaluation files |
|---|---|---|
| [RR example](benchmarks/sciprodbench/tasks/physics/RR/q_0f948913/) | Only the `query` field from `text.json` | `rubrics.json` |
| [RRE example](benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc/) | `instruction.md` and the inputs provided by the Harbor environment | `tests/rubrics/report_rubrics.json` and executable tests in `tests/` |

Keep grading criteria, reference solutions and tests out of the agent's context. For RRE, pair the report with the verifier result from the same trial.

## Evaluation

### Run an RR task

After configuring EulerFlow in Quick Start, return to the repository root to run this example. If you have a saved report, skip to scoring.

```bash
task=benchmarks/sciprodbench/tasks/physics/RR/q_0f948913
question=$(python -X utf8 -c 'import json, sys; print(json.load(sys.stdin)["query"])' < "$task/text.json")
output_dir="$PWD/../runs/q_0f948913"
(
  cd EulerFlow || exit 1
  uv run --locked python scripts/run_single_task.py \
    --config config/agent_multi_deep_research.yaml \
    --task-question "$question" \
    --output-dir "$output_dir"
)
```

The command prints the Markdown report path after `Report:`. Pair it with the dataset ID `q_0f948913` when scoring.

### Run an RRE task with Harbor

RRE tasks use the **standard Harbor task format**. Pass the [entire task directory](benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc/) to Harbor. It builds the environment, gives the agent `instruction.md` and the task inputs, then runs `tests/test.sh` to check the submitted artifacts.

This example uses Harbor's built-in Codex agent. Start Docker, install Harbor with `uv tool install harbor==0.20.0`, and export `OPENAI_API_KEY` and `CODEX_MODEL` (your model ID) in the shell. Run from the repository root.

```bash
task=benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc
harbor run --path "$task" --env docker --force-build \
  --agent codex --model "$CODEX_MODEL" \
  --artifact /app/report.md --artifact /app/results \
  --jobs-dir "$PWD/../runs/harbor"
```

Under `../runs/harbor/<job>/<trial>/`, pair `artifacts/app/report.md` with `verifier/reward.txt` from the **same trial**. The verifier returns `1` only when all required checks pass, otherwise `0`. Score the report separately using the manifest below. The RRE score averages the report score and the binary reward on a 0–1 scale.

To run EulerFlow instead of Codex, see the [EulerFlow Harbor guide](EulerFlow/README.md#evaluate-harbor-tasks). Its adapter and launch scripts require a separate `harborformat/` workspace.

### Score a saved report

The [standalone evaluator](EulerFlow/eval_rubric/README.md) accepts Markdown reports from any agent. Save the manifest as `../runs/manifest.json`. Keep only the tasks you ran and replace the example model names, report paths and RRE `verifier` value with your results.

```json
{
  "tasks": [
    {
      "model": "model-name",
      "subject": "physics",
      "query_id": "q_0f948913",
      "mode": "RR",
      "report_path": "/absolute/path/to/rr/report.md"
    },
    {
      "model": "model-name",
      "subject": "physics",
      "query_id": "q_23aa37fc",
      "mode": "RRE",
      "report_path": "harbor/<job>/<trial>/artifacts/app/report.md",
      "verifier": 1
    }
  ]
}
```

Check the inputs from the repository root without making model calls.

```bash
python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --output-dir ../runs/judged --dry-run
```

Next, [score the report](EulerFlow/eval_rubric/README.md#首次评分) or [recompute scores offline](EulerFlow/eval_rubric/README.md#离线复算) with an existing `verdicts.jsonl`.

## License and Acknowledgments

The code is licensed under [Apache-2.0](LICENSE). EulerFlow builds on MiroFlow. See [NOTICE](NOTICE) for upstream attribution and the source and rights of the example paper. See [Data](#data) for the release scope.
