import os
import sys
import json
import subprocess
from pathlib import Path

def main():
    # 获取项目根目录 (ResearchFish 的上一级)
    current_dir = Path(__file__).parent.resolve()
    base_dir = current_dir.parent.resolve()
    
    graphs_dir = base_dir / "output_graphs"
    align_dir = base_dir / "output_align"
    parsed_dir = base_dir / "parsed_papers"
    
    # 确保当前工作目录是 ResearchFish，因为脚本依赖于相对路径读取 config/ 和 prompts/
    os.chdir(current_dir)
    
    if not graphs_dir.exists():
        print(f"[错误] 找不到 output_graphs 目录: {graphs_dir}")
        return

    print("开始扫描未完成的项目...")
    cnt_processed = 0
    cnt_skipped = 0
    
    for folder in graphs_dir.iterdir():
        if not folder.is_dir():
            continue
            
        paper_id = folder.name
        
        # 断点续传检查：如果 corrected.json 已经存在，说明该项目四个步骤已全部跑完
        vlm_dir = align_dir / paper_id / "vlm"
        corrected_path = vlm_dir / f"{paper_id}_epistemic_units_corrected.json"
        
        if corrected_path.exists():
            cnt_skipped += 1
            continue
            
        print(f"\n==================================================")
        print(f"[开始处理缺失项目] paper_id: {paper_id}")
        
        # 尝试从 v2_graph / v1_graph 获取 source_file 路径
        v2_files = list(folder.glob(f"{paper_id}_v2_graph_[Ff]inal.json"))
        if not v2_files:
            v2_files = list(folder.glob("*_v2_graph*.json"))
        if not v2_files:
            v2_files = list(folder.glob("*_v1_graph.json"))
            
        source_file_path = None
        if v2_files:
            graph_json_path = v2_files[0]
            try:
                with open(graph_json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "meta" in data and "source_file" in data["meta"]:
                        source_file_path = data["meta"]["source_file"]
            except Exception as e:
                print(f"[警告] 无法读取 {graph_json_path.name} 的 meta 字段: {e}")
        
        # Fallback 猜测 parsed_papers 中的内容文件路径
        if not source_file_path:
            p_v2 = parsed_dir / paper_id / "vlm" / f"{paper_id}_content_list_v2.json"
            p_v1 = parsed_dir / paper_id / "vlm" / f"{paper_id}_content_list.json"
            if p_v2.exists():
                source_file_path = str(p_v2)
            elif p_v1.exists():
                source_file_path = str(p_v1)
            else:
                input_align_v2 = target_dir = graphs_dir.parent / "parsed_papers" / paper_id / "vlm" / f"{paper_id}_content_list_v2.json"
                if input_align_v2.exists():
                    source_file_path = str(input_align_v2)
                else:
                    print(f"[跳过] 找不到输入源文件 (content_list.json) => {paper_id}")
                    continue
                
        source_path = Path(source_file_path)
        if not source_path.exists():
            print(f"[跳过] 输入源文件不存在: {source_path}")
            continue
            
        print(f"[源文件定位成功] {source_path.name}")
        
        # 确立所有的产出物绝对路径
        restored_path = vlm_dir / f"{paper_id}_restored_sections.json"
        epistemic_path = vlm_dir / f"{paper_id}_epistemic_units.json"
        review_path = vlm_dir / f"{paper_id}_review_claude.json"
        
        # -------------------------------------------------------------
        # STEP 02: run step02_restore_ocr_sections.py
        # -------------------------------------------------------------
        if not restored_path.exists():
            print(f"  -> 运行 Step 02 (Restore OCR Sections)...")
            cmd2 = [
                sys.executable, "step02_restore_ocr_sections.py",
                "--input", str(source_path),
                "--output", str(restored_path)
            ]
            res2 = subprocess.run(cmd2)
            if res2.returncode != 0:
                print(f"[中断] Step 02 失败 => {paper_id}")
                continue
        else:
            print(f"  -> Step 02 结果已存在，跳过。")
            
        # -------------------------------------------------------------
        # STEP 03: run step03_extract_epistemic_units_gemini.py
        # -------------------------------------------------------------
        if not epistemic_path.exists():
            print(f"  -> 运行 Step 03 (Extract Epistemic Units by Gemini)...")
            cmd3 = [
                sys.executable, "step03_extract_epistemic_units_gemini.py",
                "--restored", str(restored_path),
                "--sys-prompt", "prompts/bioinformatics_sys.yaml",
                "--config", "config/gemini.yaml",
                "--output", str(epistemic_path)
            ]
            res3 = subprocess.run(cmd3)
            if res3.returncode != 0:
                print(f"[中断] Step 03 失败 => {paper_id}")
                continue
        else:
            print(f"  -> Step 03 结果已存在，跳过。")
            
        # -------------------------------------------------------------
        # STEP 04: run step04_validate_epistemic_units_claude.py
        # -------------------------------------------------------------
        if not review_path.exists():
            print(f"  -> 运行 Step 04 (Validate Epistemic Units by Claude Reviewer)...")
            cmd4 = [
                sys.executable, "step04_validate_epistemic_units_claude.py",
                "--config", "config/Claude.yaml",
                "--sys-prompt", "prompts/bioinformatics_sys.yaml",
                "--units", str(epistemic_path),
                "--restored", str(restored_path),
                "--report", str(review_path)
            ]
            res4 = subprocess.run(cmd4)
            if res4.returncode != 0:
                print(f"[中断] Step 04 失败 => {paper_id}")
                continue
        else:
            print(f"  -> Step 04 结果已存在，跳过。")
            
        # -------------------------------------------------------------
        # STEP 05: run step05_decoupled_epistemic_review.py
        # -------------------------------------------------------------
        if not corrected_path.exists():
            print(f"  -> 运行 Step 05 (Batch Correction by GPT)...")
            cmd5 = [
                sys.executable, "step05_decoupled_epistemic_review.py",
                "--config", "config/gpt.yaml",
                "--units", str(epistemic_path),
                "--review", str(review_path),
                "--output", str(corrected_path)
            ]
            res5 = subprocess.run(cmd5)
            if res5.returncode != 0:
                print(f"[中断] Step 05 失败 => {paper_id}")
                continue
        
        print(f"[成功] {paper_id} 步骤 02-05 全部完成！")
        cnt_processed += 1
        
    print(f"\n==================================================")
    print(f"任务结束！共跳过 {cnt_skipped} 个已完成文件，新处理了 {cnt_processed} 个漏掉的文件。")

if __name__ == "__main__":
    main()
