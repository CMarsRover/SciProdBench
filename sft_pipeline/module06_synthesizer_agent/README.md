# Module 06：严谨溯源合成智能体 (Grounded Synthesizer Agent)

> **Pipeline 位置**：Module 05 → **Module 06** → SFT 训练数据

---

## 模块职责

Module 06 是 SFT Pipeline 的**最终合成层**，负责将 Module 05 输出的 `judged_results.json` 转化为高质量的 SFT 训练数据。

**核心范式**：模拟 Deep Research 过程。模型在 CoT 中扮演一个"研究者"，通过不断搜索、阅读文献、思考、再搜索的迭代过程，最终合成出有溯源的回答。

---

## 目录结构

```
module06_synthesizer_agent/
├── __init__.py            # 导出 SynthesizerEngine, SynthesizerConfig
├── __main__.py            # python -m 入口
├── engine.py              # SynthesizerEngine 主类，串联所有流程
├── builder.py             # ContextBuilder：构建搜索轮次上下文
├── prompts.py             # Prompt 模板（英文）
├── validator.py           # CitationValidator：验证引用 ID 有效性
├── formatter.py           # OutputFormatter：格式化最终 SFT 数据
├── config.py              # SynthesizerConfig 配置类
├── cli.py                 # CLI 入口（单篇 / 批量）
├── README.md              # 本文档
└── tests/
    ├── __init__.py
    └── test_engine.py     # 单元测试（使用 MockLLM，26 个测试）
```

---

## 快速开始

### Mock 模式（测试用，不调用真实 API）

```bash
python -m sft_pipeline.module06_synthesizer_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --mock
```

### 真实 LLM 模式

```bash
python -m sft_pipeline.module06_synthesizer_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --base-url http://your-endpoint/v1/ \
    --model gpt-4o \
    --max-tokens 8000
```

### 批量处理

```bash
python -m sft_pipeline.module06_synthesizer_agent \
    --batch sft_pipeline/sft \
    --base-url http://your-endpoint/v1/ \
    --skip-invalid
```

---

## 输入输出

### 输入

| 文件 | 来源 | 说明 |
|------|------|------|
| `judged_results.json` | Module 05 | 主输入，含 ref_judgments + extra_hits |

### 输出

| 文件 | 说明 |
|------|------|
| `sft_data.jsonl` | 每行一条 SFT 数据（JSONL 格式） |
| `synthesis_report.json` | 合成统计报告 |

### sft_data.jsonl 格式

```json
{
  "id": "paper_id_seed_001",
  "paper_id": "paper_id",
  "seed_id": "seed_001",
  "query_style": "comprehensive_review",
  "generated_at": "2026-03-30T10:00:00+00:00",
  "messages": [
    {"role": "user", "content": "Research question..."},
    {"role": "assistant", "content": "<think>\n...\n</think>\n\nFinal answer [ref_27]."}
  ],
  "citations_used": [
    {"cite_key": "ref_27", "ref_id": "ref_27", "title": "...", "source": "ref_judgment"}
  ],
  "search_rounds_count": 5,
  "validation": {
    "status": "valid",
    "citation_check": "passed",
    "invalid_refs": []
  }
}
```

---

## CLI 参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--input DIR` | — | 单篇输入目录（包含 `judged_results.json`） |
| `--batch ROOT_DIR` | — | 批量处理根目录 |
| `--output PATH` | 同 input 目录 | 输出文件路径（仅单篇模式） |
| `--model MODEL` | `gpt-4o` | LLM 模型名称 |
| `--base-url URL` | — | LLM API base URL |
| `--api-key KEY` | — | LLM API Key |
| `--max-tokens N` | `8000` | LLM 最大生成 token 数 |
| `--max-articles-per-round N` | `8` | 每轮最多展示文章数 |
| `--skip-invalid` | `False` | 验证失败的条目跳过不写入 |
| `--mock` | `False` | Mock 模式 |
| `-v` / `--verbose` | `False` | 详细日志 |

---

## Python API

```python
from sft_pipeline.module06_synthesizer_agent import SynthesizerEngine, SynthesizerConfig
from pathlib import Path

config = SynthesizerConfig(
    llm_model="gpt-4o",
    llm_base_url="http://your-endpoint/v1/",
    llm_api_key="your-api-key",
    llm_max_tokens=8000,
    skip_invalid=False,
)
engine = SynthesizerEngine(config)

# 文件接口
output_path = engine.synthesize_file(Path("sft_pipeline/sft/paper_id"))
```

---

## 运行测试

```bash
python -m pytest sft_pipeline/module06_synthesizer_agent/tests/test_engine.py -v
```

---

## 关键设计决策

1. **模型不知道 EU 节点的 text**：EU 节点的 `text` 字段是希望模型通过推理自主生成的内容，不暴露给模型。
2. **模型视角是"搜索者"**：模型看到的是通过 subquery 搜索到的一系列文章，不知道这些文章的具体来源。
3. **强制溯源**：每个论断必须标注 `[ref_XX]` 或 `[extra_N]`，引用 ID 必须有效。
4. **extra_hits 使用短格式**：`[extra_1]` 比完整 URL 更节省 token，URL 映射在 `citations_used` 中维护。
