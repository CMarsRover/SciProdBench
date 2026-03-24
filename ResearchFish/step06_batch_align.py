import os
import sys
import subprocess
from pathlib import Path

def main():
    current_dir = Path(__file__).parent.resolve()
    base_dir = current_dir.parent.resolve()
    
    align_dir = base_dir / "output_align"
    graphs_dir = base_dir / "output_graphs"
    
    os.chdir(current_dir)
    
    if not align_dir.exists():
        print(f"[错误] 找不到 output_align 目录: {align_dir}")
        return

    print("开始扫描 output_align 中的项目...")
    cnt_processed = 0
    cnt_skipped = 0
    
    # 按照项目文件夹遍历
    for paper_dir in sorted(align_dir.iterdir()):
        if not paper_dir.is_dir():
            continue
            
        paper_id = paper_dir.name
        vlm_dir = paper_dir / "vlm"
        eu_path = vlm_dir / f"{paper_id}_epistemic_units_corrected.json"
        
        if not eu_path.exists():
            # 只有生成了 step05 结果的才能做 step06
            continue
            
        out_path = vlm_dir / f"{paper_id}_cognitive_nodes_aligned_llm.json"
        if out_path.exists():
            cnt_skipped += 1
            # print(f"[跳过] 已存在对齐结果: {paper_id}")
            continue
            
        # 查找 Graph JSON 文件 (包含 references 信息，用来提供 citation_context)
        graph_dir = graphs_dir / paper_id
        if not graph_dir.exists():
            print(f"[警告] 找不到对应的 output_graphs/{paper_id} 目录")
            continue
            
        graph_files = list(graph_dir.glob(f"{paper_id}_v2_graph_[Ff]inal.json"))
        if not graph_files:
            graph_files = list(graph_dir.glob("*_v2_graph*.json"))
        if not graph_files:
            graph_files = list(graph_dir.glob("*_v1_graph.json"))
             
        if not graph_files:
            print(f"[警告] 找不到 graph json 数据: {paper_id}")
            continue
            
        graph_path = graph_files[0]
        
        print(f"\n==================================================")
        print(f"[Step06 正在对齐] paper_id: {paper_id}")
        
        cmd = [
            sys.executable, "step06_align_cognitive_nodes.py",
            "--eu", str(eu_path),
            "--graph", str(graph_path),
            "--output", str(out_path),
            "--config", "config/Claude.yaml",
            "--batch_size", "8"
        ]
        
        res = subprocess.run(cmd)
        if res.returncode != 0:
            print(f"[中断] Step06 对齐出错 => {paper_id}")
            # 如果出错可以选择抛出异常或继续执行，这里选择中断整个批处理或是单篇跳过。我们单篇跳过。
            continue
        else:
            cnt_processed += 1
            print(f"[成功] {paper_id} Step06 对齐完成！")
            
    print(f"\n==================================================")
    print(f"批量对齐任务结束！跳过了 {cnt_skipped} 个项目，新跑完了 {cnt_processed} 个项目。")

if __name__ == "__main__":
    main()
