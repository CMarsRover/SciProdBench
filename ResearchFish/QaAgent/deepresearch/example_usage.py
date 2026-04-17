"""
Example: How to use the Trajectory Evolution API.

用法:
  1. 启动服务: cd trajectory_evolution && bash run.sh
  2. 运行本脚本: python example_usage.py
"""

import httpx
import time
import json

BASE = "http://localhost:8000"


def main():
    # ─── 1. 提交一个科学问题进行 trajectory 进化 ────────────
    
    question = (
        "Does the rebuttal of the classical view on invertebrate immunity "
        "depend on generalizing from DENV-2 infection in a mosquito-derived "
        "cell culture system, and what limitations would that create when "
        "extending the claim to invertebrates more broadly?"
    )
    
    seed_context = (
        "Seed paper: Tassetto et al. 2019, eLife 8:e41244. "
        "Studied piRNA-based immunity in Aedes aegypti Aag2 cells "
        "(NOT C6/36) against SINV and CFAV. Showed EVE-derived piRNAs "
        "load onto Piwi4 to inhibit virus replication."
    )
    
    print("Submitting evolution task...")
    resp = httpx.post(f"{BASE}/evolve", json={
        "question": question,
        "max_iters": 5,
        "emit_threshold": 0.80,
        "seed_paper_context": seed_context,
    })
    result = resp.json()
    tid = result["trajectory_id"]
    print(f"Trajectory ID: {tid}")
    
    # ─── 2. 轮询进度 ────────────────────────────────────────
    
    while True:
        status = httpx.get(f"{BASE}/trajectory/{tid}").json()
        print(f"  iter={status['current_iter']}  "
              f"score={status['current_score']}  "
              f"status={status['status']}")
        
        if status["status"] in ("completed", "aborted", "error"):
            break
        time.sleep(10)
    
    # ─── 3. 获取最终结果和训练三元组 ─────────────────────────
    
    final = httpx.get(f"{BASE}/trajectory/{tid}/result").json()
    
    print(f"\n=== RESULT ===")
    print(f"Quality: {final['quality_tier']}")
    print(f"Iterations: {final['iterations']}")
    print(f"Final score: {final['final_score']:.3f}")
    print(f"Training tuples: {len(final['training_tuples'])}")
    print(f"DAG summary: {json.dumps(final['dag_summary'], indent=2)}")
    
    # ─── 4. 查看训练三元组 (for CW-GRPO) ────────────────────
    
    for i, t in enumerate(final["training_tuples"]):
        print(f"\n--- Training Tuple {i+1} ---")
        print(f"Score delta: {t['score_delta']:.3f}")
        print(f"Q: {t['Q'][:80]}...")
        print(f"A_bad length: {len(t['A_bad'])} chars")
        print(f"A_good length: {len(t['A_good'])} chars")
        print(f"Critique dims: {t['critique'].get('failed_dimensions', [])}")
    
    # ─── 5. 批量提交 ────────────────────────────────────────
    
    questions = [
        "What is the molecular identity of the host integrase involved in vcDNA integration in Penaeus shrimp?",
        "To what extent does the piRNA pathway contribute to antiviral defense in Drosophila vs Aedes mosquitoes?",
        "How does the ERASE mechanism achieve template selectivity for viral RNA over endogenous transcripts?",
    ]
    
    batch = httpx.post(f"{BASE}/batch_evolve", json=questions).json()
    print(f"\nBatch submitted: {batch['count']} trajectories")
    print(f"IDs: {batch['trajectory_ids']}")


if __name__ == "__main__":
    main()
