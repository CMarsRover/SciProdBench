# 单篇输入案例

论文：**Global alignment for relation extraction in Microbiology**。

作者：Anfu Tang, Claire Nédellec, Pierre Zweigenbaum, Louise Deléger, Robert Bossy。

论文 PDF 与对应解析内容保留其原有权利，不适用本仓库代码的 Apache 许可证。使用与再分发时请核对原论文的授权条款。

- `paper.pdf`：已有论文的 PDF。
- `paper_content_list.json`：对应的 MinerU flat v1 列表格式解析结果，供章节恢复和引用图构建读取。

这里只保留一个输入案例。没有附带模型生成的 EU、审校、层级、引用图或最终图谱；运行后产生的结果应写入仓库外的运行目录。内容列表中的图片路径等信息来自原始解析，当前构图流程主要读取文本与参考文献。

案例用于检查输入格式并演示使用方式。它不代表跨学科验证结果；沿用的部分提示词以生物信息学为背景，处理其他学科时应检查并调整 `ResearchFish/prompts/`。

完整流程和命令见仓库根目录的 `README.md`。
