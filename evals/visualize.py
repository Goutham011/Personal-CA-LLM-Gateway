import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

with open("/Users/gouthamsai/opencode_1/AI-Project/evals/results.json") as f:
    data = json.load(f)

summary = data["summary"]

policies = list(summary.keys())
pass_rates = [summary[p]["pass_rate_pct"] for p in policies]
total_costs = [summary[p]["total_cost"] for p in policies]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))

colors = ['#e74c3c', '#2ecc71', '#3498db']

ax1.bar(policies, pass_rates, color=colors)
ax1.set_ylabel("Pass Rate (%)")
ax1.set_title("Agent Pass Rate by Policy")
ax1.set_ylim(0, 100)

ax2.bar(policies, total_costs, color=colors)
ax2.set_ylabel("Total Cost ($)")
ax2.set_title("Total LLM Cost by Policy")

plt.tight_layout()
plt.savefig("/Users/gouthamsai/opencode_1/AI-Project/evals/benchmark_chart.png", dpi=150)
print("Chart saved to evals/benchmark_chart.png")
