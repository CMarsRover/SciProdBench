# paper_collection

按 topic / keyword 从公共论文元数据 API 收集候选文献列表。

当前支持：

- PubMed：通过 NCBI E-utilities 检索。
- Nature / Science / 化学专业期刊：通过 Crossref metadata API 按期刊名检索。
- Europe PMC：按 topic 直接检索并批量下载开放获取 PDF。

> 说明：这里收集的是论文元数据、摘要、DOI、PubMed 链接等，不直接批量抓取出版社全文网页或 PDF。这样更稳定，也更符合 PubMed、Crossref 和出版社站点的使用方式。

## 快速开始

在仓库根目录运行：

```bash
python paper_collection/paper_crawler.py "高分子类" \
  --from-year 2020 \
  --max-pubmed 30 \
  --per-journal 10 \
  --output paper_collection/outputs/polymer_papers.json \
  --csv paper_collection/outputs/polymer_papers.csv
```

脚本会把“高分子类”自动扩展为：

```text
高分子类 OR polymer OR macromolecule OR polymeric
```

如果你只想使用原始关键词：

```bash
python paper_collection/paper_crawler.py "高分子类" --no-expand
```

## 常用参数

- `keyword`：必填，检索 topic / keyword，例如 `"polymer electrolyte"`、`"高分子类"`。
- `--sources pubmed crossref`：选择数据源，可只填 `pubmed` 或 `crossref`。
- `--max-pubmed 20`：PubMed 最大返回条数。
- `--per-journal 10`：Crossref 每个期刊最大返回条数。
- `--from-year 2020` / `--to-year 2025`：按发表年份过滤。
- `--journals ...`：自定义 Crossref 查询的期刊列表。
- `--output ...json`：JSON 输出路径。
- `--csv ...csv`：额外输出 CSV。

## 默认 Crossref 期刊

默认会查询这些期刊：

- `Nature`
- `Nature Chemistry`
- `Nature Materials`
- `Nature Nanotechnology`
- `Nature Communications`
- `Science`
- `Science Advances`
- `Journal of the American Chemical Society`
- `Angewandte Chemie International Edition`
- `Chemical Reviews`
- `Chemical Science`
- `Chem`
- `ACS Macro Letters`
- `Macromolecules`
- `Polymer Chemistry`
- `Advanced Materials`

可以用 `--journals` 覆盖：

```bash
python paper_collection/paper_crawler.py "polymer" \
  --sources crossref \
  --journals "Macromolecules" "Polymer Chemistry" "ACS Macro Letters"
```

## 输出字段

每条记录包含：

- `title`
- `authors`
- `journal`
- `year`
- `doi`
- `pmid`
- `url`
- `abstract`
- `source`
- `query`

## 从 JSON 下载 PDF

先用 `paper_crawler.py` 生成论文列表 JSON，然后运行：

```bash
python paper_collection/download_pdfs.py \
  paper_collection/outputs/polymer_papers.json \
  --out-dir paper_collection/pdfs/polymer \
  --manifest paper_collection/outputs/polymer_pdf_manifest.csv \
  --email your_email@example.com
```

下载器会按以下顺序寻找开放 PDF：

- `pmid` -> PubMed Central PMCID -> PMC PDF。
- `doi` -> Unpaywall 的开放获取 PDF。
- `doi` -> Crossref metadata 中的 PDF 链接。
- `url` 本身已经是 `.pdf` 时直接下载。

没有开放 PDF 的文章会被跳过，并写入 manifest：

- `status=downloaded`：已下载。
- `status=skipped`：没有找到开放 PDF，或者出版社返回的不是 PDF。
- `source`：成功来源，例如 `pmc`、`unpaywall`、`crossref`。
- `reason`：跳过原因。

只测试前 5 篇：

```bash
python paper_collection/download_pdfs.py \
  paper_collection/outputs/polymer_papers.json \
  --limit 5 \
  --email your_email@example.com
```

注意：脚本只下载公开可访问的 PDF。Nature、Science、ACS、Wiley 等出版社的付费墙文章通常不能直接下载，除非有开放获取版本，或你在浏览器/机构网络里有合法访问权限。

## 直接按 topic 下载开放 PDF

如果目标是“直接下载一批开放获取 PDF”，推荐使用 Europe PMC 脚本：

```bash
python paper_collection/download_europepmc_pdfs.py \
  --query "polymer OPEN_ACCESS:Y HAS_PDF:Y" \
  --out-dir paper_collection/pdfs/polymer_20 \
  --json paper_collection/outputs/polymer_20_europepmc_records.json \
  --csv paper_collection/outputs/polymer_20_pdf_manifest.csv \
  --target 20
```

参数说明：

- `--query`：Europe PMC 查询语句。建议加上 `OPEN_ACCESS:Y HAS_PDF:Y`，只返回开放获取且有 PDF 的论文。
- `--out-dir`：PDF 保存目录。
- `--json`：论文元数据 JSON 输出路径。
- `--csv`：论文元数据 CSV 清单输出路径。
- `--target`：成功下载的 PDF 数量。
- `--page-size`：候选论文数量，默认 `80`；如果某个 topic 下载不满，可以调大。

文件命名：

- 下载脚本会保存为 `0001.pdf`、`0002.pdf`、`0003.pdf` 这种纯编号文件名，避免标题、DOI、括号、斜杠等特殊字符造成解析问题。
- 论文标题、DOI、PMCID、PDF URL 等信息保存在对应的 JSON/CSV 清单中，通过 `file_path` 字段和 PDF 文件对应。
- 命令里的 `--query` 通常包含空格、括号、`OR` 等字符，必须用英文双引号包起来；路径如果包含空格，也需要加引号，或者在终端里用 Tab 补全。

已经使用过的调用方式：

```bash
# 高分子 / 聚合物
python paper_collection/download_europepmc_pdfs.py \
  --query "polymer OPEN_ACCESS:Y HAS_PDF:Y" \
  --out-dir paper_collection/pdfs/polymer_20 \
  --json paper_collection/outputs/polymer_20_europepmc_records.json \
  --csv paper_collection/outputs/polymer_20_pdf_manifest.csv \
  --target 20

# 量子化学 / 计算化学
python paper_collection/download_europepmc_pdfs.py \
  --query "(quantum chemistry OR computational chemistry OR density functional theory OR DFT OR ab initio) OPEN_ACCESS:Y HAS_PDF:Y" \
  --out-dir paper_collection/pdfs/quantum_computational_chemistry_20 \
  --json paper_collection/outputs/quantum_computational_chemistry_20_records.json \
  --csv paper_collection/outputs/quantum_computational_chemistry_20_manifest.csv \
  --target 20 \
  --page-size 100

# 理论有机化学
python paper_collection/download_europepmc_pdfs.py \
  --query "((theoretical organic chemistry OR molecular orbital theory OR valence bond theory OR aromaticity OR transition state OR reaction mechanism) AND (organic OR molecule OR molecular)) OPEN_ACCESS:Y HAS_PDF:Y" \
  --out-dir paper_collection/pdfs/theoretical_organic_chemistry_20 \
  --json paper_collection/outputs/theoretical_organic_chemistry_20_records.json \
  --csv paper_collection/outputs/theoretical_organic_chemistry_20_manifest.csv \
  --target 20 \
  --page-size 120

# 统计热力学
python paper_collection/download_europepmc_pdfs.py \
  --query "(statistical thermodynamics OR statistical mechanics OR partition function OR thermodynamic properties OR molecular thermodynamics) OPEN_ACCESS:Y HAS_PDF:Y" \
  --out-dir paper_collection/pdfs/statistical_thermodynamics_20 \
  --json paper_collection/outputs/statistical_thermodynamics_20_records.json \
  --csv paper_collection/outputs/statistical_thermodynamics_20_manifest.csv \
  --target 20 \
  --page-size 120
```

下载结果目录：

- `paper_collection/pdfs/polymer_20/`
- `paper_collection/pdfs/quantum_computational_chemistry_20/`
- `paper_collection/pdfs/theoretical_organic_chemistry_20/`
- `paper_collection/pdfs/statistical_thermodynamics_20/`

## API 礼貌配置

建议设置邮箱，方便 NCBI / Crossref 识别请求来源：

```bash
export NCBI_EMAIL="your_email@example.com"
export CROSSREF_MAILTO="your_email@example.com"
export UNPAYWALL_EMAIL="your_email@example.com"
```

Crossref 查询默认每个期刊之间等待 1 秒，可用 `--sleep` 调整。
