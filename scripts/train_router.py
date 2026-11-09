#!/usr/bin/env python3
"""
Train learned router from eval feedback.
Usage: python scripts/train_router.py
"""
import asyncio
import sys
sys.path.insert(0, "/app")

from app.learned_router import LearnedRouter, generate_training_data_from_evals

async def main():
    router = LearnedRouter()
    
    # Generate training data from latest eval results
    training_data = generate_training_data_from_evals("/app/evals/results.json")
    
    print(f"Generated {len(training_data)} training samples")
    for prompt, pool in training_data[:5]:
        print(f"  [{pool}] {prompt[:60]}...")
    
    if training_data:
        router.train(training_data)
        print(f"\nModel trained and saved to /app/data/learned_router.pkl")
        print(f"Weights: {router.weights}")
        print(f"Bias: {router.bias:.4f}")
    else:
        print("No training data available. Run benchmark first.")

if __name__ == "__main__":
    asyncio.run(main())
