# Deep-Research-Analysis-Agent

构建面向科学大模型（AI for Science）的Agent 轨迹与检索增强（RAG）数据集合成管线。


✨ 核心特性 (Key Features)

📄 MinerU Integration: 深度集成 MinerU API 与视觉大模型（VLM），精准提取 PDF 文献中的 Markdown 文本、LaTeX 公式、HTML 表格及原图关联，为图谱构建提供无损的底层数据契约。

📂 架构设计与目录结构

本项目采用高度解耦的数据驱动架构。各个模块之间不直接依赖代码调用，而是通过 data/ 目录下的结构化文件（JSON/Markdown）履行输入/输出契约，支持各子模块的独立运行与局部调试。

```
DeepResearch-Data-Synthesis/

├── PaperDownload/              # 论文批量抓取模块
│   ├── configs/                # 下载配置 (时间范围、过滤条件等)
│   ├── src/00_downloader/      # BioRxiv API 客户端与 PDF 下载器
│   └── data/00_metadata/       # 抓取的元数据索引与下载报告
├── MinerUParser/               # MinerU 解析模块
│   ├── configs/                # 全局与模块配置文件 (包含 MinerU Token 等)
│   ├── data/                   # 数据总线 (模块间交互枢纽)
│   │   ├── 01_raw_pdfs/        # 原始文献 PDF (← PaperDownload 输出)
│   │   ├── 02_parsed_docs/     # Parser 模块输出的结构化 JSON 与图片
│   │   ├── 03_knowledge_graphs/# Graph 模块提取的推理路径图谱
│   │   └── 04_trajectories/    # 最终合成的 QA 对与 Agent 轨迹
│   └── src/                    # 核心引擎源码
│       ├── 01_parser/          # 离线数据解析与结构化清洗
│       ├── 02_graph/           # 科学引用图谱与推理过程抽取
│       ├── 03_qa_gen/          # 基于推理链的逆向科学问题生成
│       └── 04_agent_env/       # 轨迹合成与工具调用错误注入
├── benchmarks/                 # DeepResearch Bench / DRACO 格式化适配器
└── README.md
```
🚀 快速开始 (Quick Start)

1. 环境准备

克隆仓库并安装依赖：

```Bash
git clone https://github.com/YourUsername/DeepResearch-Data-Synthesis.git
cd DeepResearch-Data-Synthesis
pip install -r requirements.txt
pip install -r PaperDownload/requirements.txt
```

2. 运行 Module 00: BioRxiv 论文抓取

在 `PaperDownload/configs/download_config.yaml` 中配置目标时间范围和过滤条件，然后执行：

```Bash
cd PaperDownload/src/00_downloader
python run_downloader.py
```

也可通过命令行参数覆盖配置：

```Bash
python run_downloader.py --from_date 2025-01-01 --to_date 2025-01-31
python run_downloader.py --category neuroscience --keyword "single cell"
python run_downloader.py --no_pdf   # 仅抓取元数据
```

下载的 PDF 将自动存入 `MinerUParser/data/01_raw_pdfs/`，可直接衔接后续解析流程。

3. 配置 MinerU 解析服务

在 configs/mineru_config.yaml 中配置你的 MinerU API Token：

```YAML
mineru:
  api_base_url: "https://mineru.net/api/v4"
  api_token: "YOUR_MINERU_API_TOKEN_HERE" # 替换为你在 MinerU 官网申请的 Token
  extract_params:
    model_version: "vlm"
    enable_formula: true
    enable_table: true
```
4. 运行 Module 01: 文献解析与结构化

将待解析的科学论文 PDF 放入 data/01_raw_pdfs/ 目录下，然后在终端执行：
```Bash
python src/01_parser/run_parser.py
```
执行完毕后，data/02_parsed_docs/ 目录下将生成与 PDF 同名的文件夹，内含深度清洗后的 structured_data.json 以及关联的实验图表，可直接供下游大模型使用。

🗺️ 路线图 (Roadmap)

[] Phase 1: 离线数据基础建设（集成 MinerU 异步解析与 Markdown 结构化清洗）。

[] Phase 2: 开发 reasoning_extractor，设计针对 Methods 和 Results 章节的 Prompt，构建包含推理逻辑的科学知识图谱。

[] Phase 3: 实现 reverse_generator，完成从图谱路径到自然科学问题的逆向合成。

[] Phase 4: 引入环境模拟器与错误注入机制，产出包含正负样本的高质量 Trajectory 数据集。

[] Phase 5: 完成基准化测试。