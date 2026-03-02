import os
import re
import json
from pathlib import Path
from typing import List, Dict, Any


class MinerUConverter:
    def __init__(self):
        # 匹配 Markdown 标题的正则，例如: "## 2. Methods"
        self.heading_pattern = re.compile(r'^(#{1,6})\s+(.*)$')
        # 匹配 Markdown 图片的正则，例如: "![](images/img_1.jpg)"
        self.image_pattern = re.compile(r'!\[.*?\]\((.*?)\)')
        # 匹配 MinerU 输出的 HTML 表格或 Markdown 表格占位
        self.table_pattern = re.compile(r'<table.*?>.*?</table>', re.DOTALL)

    def process_directory(self, extracted_dir: str) -> bool:
        """
        处理 MinerU 解压后的目录，寻找 .md 文件并转换为结构化 JSON
        """
        dir_path = Path(extracted_dir)
        if not dir_path.exists():
            print(f"[Error] 解压目录不存在: {dir_path}")
            return False

        # 1. 寻找主 Markdown 文件
        md_files = list(dir_path.rglob("*.md"))
        if not md_files:
            print(f"[Warning] 目录 {dir_path.name} 中未找到 Markdown 文件。")
            return False

        # 默认取第一个 md 文件（通常 MinerU 每个任务只产出一个主 md）
        md_file_path = md_files[0]

        # 2. 解析内容
        structured_data = self._parse_markdown(md_file_path)

        # 3. 落盘为标准 JSON
        output_json_path = dir_path / "structured_data.json"
        with open(output_json_path, 'w', encoding='utf-8') as f:
            json.dump(structured_data, f, ensure_ascii=False, indent=2)

        print(
            f"[Success] 结构化数据已生成: {output_json_path.name} (共 {len(structured_data['sections'])} 个章节块)")
        return True

    def _parse_markdown(self, md_path: Path) -> Dict[str, Any]:
        """
        按章节（Heading）切分 Markdown，分离出文本、图片引用和表格
        """
        with open(md_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        paper_data = {
            "paper_id": md_path.stem,
            "sections": []
        }

        current_section = {
            "heading": "Document Start",
            "level": 0,
            "content": [],
            "images_referenced": [],
            "tables_count": 0
        }

        for line in lines:
            heading_match = self.heading_pattern.match(line.strip())

            if heading_match:
                # 遇到新标题，先保存上一个 section（如果非空）
                if "".join(current_section["content"]).strip() or current_section["images_referenced"]:
                    current_section["content"] = "".join(
                        current_section["content"]).strip()
                    paper_data["sections"].append(current_section)

                # 初始化新 section
                level = len(heading_match.group(1))
                title = heading_match.group(2).strip()
                current_section = {
                    "heading": title,
                    "level": level,
                    "content": [],
                    "images_referenced": [],
                    "tables_count": 0
                }
            else:
                # 提取图片路径
                images = self.image_pattern.findall(line)
                if images:
                    current_section["images_referenced"].extend(images)

                # 粗略统计 HTML 表格数量
                tables = self.table_pattern.findall(line)
                if tables:
                    current_section["tables_count"] += len(tables)

                current_section["content"].append(line)

        # 保存最后一个 section
        if "".join(current_section["content"]).strip() or current_section["images_referenced"]:
            current_section["content"] = "".join(
                current_section["content"]).strip()
            paper_data["sections"].append(current_section)

        return paper_data
