import argparse
from pathlib import Path
from mineru.mineru_client import MinerUClient
from format_converter import MinerUConverter  # 引入刚才写的转换器


def main():
    parser = argparse.ArgumentParser(description="MinerU 本地 PDF 批量解析与结构化脚本")
    parser.add_argument(
        "--config", type=str, default="../../configs/mineru_config.yaml", help="配置文件路径")
    parser.add_argument("--input_dir", type=str,
                        default="../../data/01_raw_pdfs", help="待解析的PDF文件夹")
    parser.add_argument("--output_dir", type=str,
                        default="../../data/02_parsed_docs", help="解析结果输出文件夹")
    args = parser.parse_args()

    client = MinerUClient(args.config)
    converter = MinerUConverter()  # 实例化转换器
    input_path = Path(args.input_dir)

    if not input_path.exists():
        print(f"输入路径不存在: {input_path}")
        return

    for pdf_file in input_path.glob("*.pdf"):
        print("\n" + "="*50)
        task_name = pdf_file.stem
        target_dir = Path(args.output_dir) / task_name

        # 1. 调用 API 解析并下载解压
        success = client.process_local_file(
            file_path=str(pdf_file),
            output_dir=args.output_dir
        )

        # 2. 如果解析成功，立刻进行结构化转换
        if success:
            print("[Info] 开始进行结构化数据清洗...")
            converter.process_directory(str(target_dir))


if __name__ == "__main__":
    main()
