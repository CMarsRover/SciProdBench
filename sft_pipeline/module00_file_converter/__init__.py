"""
Module 00 – File Converter
将 output_align/ 和 output_graphs/ 下的三类源文件
合并、校验、规范化为统一的 AnchorBundle JSON。
"""

from sft_pipeline.module00_file_converter.schema import AnchorBundle
from sft_pipeline.module00_file_converter.converter import FileConverter

__all__ = ["AnchorBundle", "FileConverter"]
