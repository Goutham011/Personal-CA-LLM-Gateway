import json
import asyncio
from typing import List, Dict, Any
from pathlib import Path
from datetime import datetime

async def load_tasks() -> List[Dict]:
    base = Path("/Users/gouthamsai/opencode_1/AI-Project")
    task_dir = base / "evals" / "tasks"
    
    all_tasks = []
    for f in sorted(task_dir.glob("*.json")):
        with open(f) as fp:
            tasks = json.load(fp)
            all_tasks.extend(tasks)
    return all_tasks

def score_task(task: Dict, result: Dict) -> Dict[str, Any]:
    from evals.scorer import score_answer, score_tools, score_steps
    
    answer_score = score_answer(task, result.get("answer_parsed", {}))
    tool_scores = score_tools(task, result.get("tools_used", []))
    step_score = score_steps(task, result.get("steps_taken", 0))
    
    overall = (answer_score * 0.5 + tool_scores["f1"] * 0.3 + step_score * 0.2)
    
    return {
        "task_id": task["task_id"],
        "bucket": task["bucket"],
        "prompt": task["prompt"][:80],
        "answer_score": round(answer_score, 2),
        "tool_recall": tool_scores["recall"],
        "tool_precision": tool_scores["precision"],
        "tool_f1": tool_scores["f1"],
        "step_efficiency": step_score,
        "overall_score": round(overall, 2),
        "success": overall >= 0.7,
        "cost_usd": result.get("cost_usd", 0),
        "policy": result.get("policy", ""),
    }

async def run_policy(policy: str) -> List[Dict]:
    from evals.personal_ca_agent import PersonalCAAgent
    from evals.scorer import score_task as score_fn
    
    tasks = await load_tasks()
    agent = PersonalCAAgent()
    results = []
    
    for task in tasks:
        print(f"Running {task['task_id']} [{task['bucket']}] ({policy})...")
        result = await agent.run_task(task, policy)
        result["policy"] = policy
        scored = score_fn(task, result)
        results.append(scored)
        
    return results

def aggregate_results(results: List[Dict]) -> Dict:
    by_policy = {}
    for r in results:
        policy = r["policy"]
        if policy not in by_policy:
            by_policy[policy] = {"scores": [], "costs": [], "count": 0}
        by_policy[policy]["scores"].append(r["overall_score"])
        by_policy[policy]["costs"].append(r["cost_usd"])
        by_policy[policy]["count"] += 1
    
    summary = {}
    for policy, data in by_policy.items():
        scores = data["scores"]
        costs = data["costs"]
        n = data["count"]
        
        # Calculate pass rate (score >= 0.7)
        passed = sum(1 for s in scores if s >= 0.7)
        pass_rate = (passed / n) * 100 if n > 0 else 0
        
        # Average cost per task
        avg_cost = sum(costs) / n if n > 0 else 0
        
        summary[policy] = {
            "pass_rate_pct": round(pass_rate, 1),
            "avg_score": round(sum(scores) / n, 2) if n > 0 else 0,
            "avg_cost_per_task": round(avg_cost, 4),
            "total_cost": round(sum(costs), 2),
            "task_count": n,
            "tasks_passed": passed,
        }
    
    return summary

async def main():
    policies = ["always-cheap", "always-strong", "router"]
    all_results = []
    
    for policy in policies:
        results = await run_policy(policy)
        all_results.extend(results)
        print(f"\n{policy}: {len(results)} tasks completed")
    
    # Aggregate and save
    summary = aggregate_results(all_results)
    
    output = {
        "timestamp": datetime.now().isoformat(),
        "summary": summary,
        "details": all_results,
    }
    
    output_path = "/Users/gouthamsai/opencode_1/AI-Project/evals/results.json"
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)
    
    print("\n=== BENCHMARK SUMMARY ===")
    for policy, stats in summary.items():
        print(f"{policy}:")
        print(f"  Pass Rate: {stats['pass_rate_pct']}%")
        print(f"  Avg Score: {stats['avg_score']}")
        print(f"  Total Cost: ${stats['total_cost']}")
        print(f"  Tasks: {stats['task_count']} passed {stats['tasks_passed']}/{stats['task_count']}")
    
    print(f"\nResults saved to {output_path}")
    return summary

if __name__ == "__main__":
    asyncio.run(main())
