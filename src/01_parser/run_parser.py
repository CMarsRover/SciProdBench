import argparse
import os
from pathlib import Path
from mineru.mineru_client import MinerUClient  # 根据你的报错信息修正了导入路径
from format_converter import MinerUConverter

# 1. 动态获取当前脚本的绝对路径，并向上推导项目根目录
SCRIPT_DIR = Path(__file__).resolve().parent  # 也就是 01_parser 目录
# 向上两级到达 Deep-Research-Analysis-Agent 根目录
PROJECT_ROOT = SCRIPT_DIR.parent.parent

# 2. 拼接出绝对路径作为默认值
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "mineru_config.yaml"
DEFAULT_INPUT = PROJECT_ROOT / "data" / "paper_filter"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "paper_filter_parsed_docs"


def main():
    parser = argparse.ArgumentParser(description="MinerU 本地 PDF 批量解析与结构化脚本")

    # 3. 将默认值替换为动态生成的绝对路径（将其转回字符串以防某些老旧API不支持Path对象）
    parser.add_argument("--config", type=str,
                        default=str(DEFAULT_CONFIG), help="配置文件路径")
    parser.add_argument("--input_dir", type=str,
                        default=str(DEFAULT_INPUT), help="待解析的PDF文件夹")
    parser.add_argument("--output_dir", type=str,
                        default=str(DEFAULT_OUTPUT), help="解析结果输出文件夹")
    args = parser.parse_args()

    client = MinerUClient(args.config)
    converter = MinerUConverter()
    input_path = Path(args.input_dir)

    if not input_path.exists():
        print(f"输入路径不存在: {input_path}")
        return

    for pdf_file in input_path.glob("*.pdf"):
        print("\n" + "="*50)
        task_name = pdf_file.stem
        target_dir = Path(args.output_dir) / task_name

        success = client.process_local_file(
            file_path=str(pdf_file),
            output_dir=args.output_dir
        )

        if success:
            print("[Info] 开始进行结构化数据清洗...")
            converter.process_directory(str(target_dir))


if __name__ == "__main__":
    main()
