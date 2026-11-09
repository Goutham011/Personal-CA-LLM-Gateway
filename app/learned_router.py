"""
Learned Router - Trained on eval feedback to replace rule-based routing.

Architecture:
- Input: prompt features (length, keywords, embeddings)
- Model: Lightweight classifier (logistic regression or small MLP)
- Training: Offline from eval results (router decisions vs optimal pool)
- Inference: <2ms latency target
"""

import json
import os
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np

MODEL_PATH = Path("/app/data/learned_router.pkl")
FEATURE_KEYS = [
    "prompt_length", "has_code", "has_complex_kw", "has_multi_tool_kw",
    "word_count", "char_count", "question_count", "number_count"
]

COMPLEX_KEYWORDS = {"wealth", "plan", "strategy", "depreciation", 
                    "section", "HUF", "80EEB", "44ADA", "loan", "EMI"}
MULTI_TOOL_INDICATORS = {"compare", "versus", "vs", "between", "alternative"}


def extract_features(prompt: str) -> Dict[str, float]:
    """Extract numerical features from prompt."""
    prompt_lower = prompt.lower()
    words = prompt_lower.split()
    
    return {
        "prompt_length": len(prompt),
        "has_code": 1.0 if "```" in prompt else 0.0,
        "has_complex_kw": 1.0 if any(kw in prompt_lower for kw in COMPLEX_KEYWORDS) else 0.0,
        "has_multi_tool_kw": 1.0 if any(kw in prompt_lower for kw in MULTI_TOOL_INDICATORS) else 0.0,
        "word_count": float(len(words)),
        "char_count": float(len(prompt)),
        "question_count": float(prompt.count("?")),
        "number_count": float(sum(1 for w in words if any(c.isdigit() for c in w))),
    }


class LearnedRouter:
    """
    Lightweight logistic regression router.
    Trained offline on eval feedback: (prompt, optimal_pool) pairs.
    """
    
    def __init__(self):
        self.weights: Optional[np.ndarray] = None
        self.bias: float = 0.0
        self.is_trained = False
        self._load_model()
    
    def _load_model(self):
        """Load trained model from disk."""
        if MODEL_PATH.exists():
            try:
                with open(MODEL_PATH, "rb") as f:
                    data = pickle.load(f)
                self.weights = data["weights"]
                self.bias = data["bias"]
                self.is_trained = True
            except Exception:
                self.is_trained = False
    
    def _save_model(self):
        """Save model to disk."""
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(MODEL_PATH, "wb") as f:
            pickle.dump({"weights": self.weights, "bias": self.bias}, f)
    
    def predict_proba(self, features: Dict[str, float]) -> float:
        """Return probability of 'strong' pool."""
        if not self.is_trained or self.weights is None:
            return 0.5  # fallback to rule-based
        
        x = np.array([features.get(k, 0.0) for k in FEATURE_KEYS])
        logit = np.dot(self.weights, x) + self.bias
        return 1.0 / (1.0 + np.exp(-logit))
    
    def predict(self, prompt: str, threshold: float = 0.5) -> Tuple[str, float]:
        """Predict pool and confidence."""
        features = extract_features(prompt)
        prob_strong = self.predict_proba(features)
        
        if prob_strong >= threshold:
            return "strong", prob_strong
        return "cheap", 1.0 - prob_strong
    
    def train(self, training_data: List[Tuple[str, str]]):
        """
        Train on (prompt, optimal_pool) pairs using gradient descent.
        
        Args:
            training_data: List of (prompt, "cheap"/"strong") pairs
        """
        if not training_data:
            return
        
        n_features = len(FEATURE_KEYS)
        self.weights = np.zeros(n_features, dtype=np.float32)
        self.bias = 0.0
        
        # Prepare data
        X = []
        y = []
        for prompt, pool in training_data:
            feat = extract_features(prompt)
            X.append([feat.get(k, 0.0) for k in FEATURE_KEYS])
            y.append(1.0 if pool == "strong" else 0.0)
        
        X = np.array(X, dtype=np.float32)
        y = np.array(y, dtype=np.float32)
        
        # Gradient descent
        lr = 0.01
        epochs = 1000
        
        for _ in range(epochs):
            logits = X @ self.weights + self.bias
            probs = 1.0 / (1.0 + np.exp(-logits))
            
            # Binary cross-entropy gradients
            grad_w = (X.T @ (probs - y)) / len(y)
            grad_b = np.mean(probs - y)
            
            self.weights -= lr * grad_w
            self.bias -= lr * grad_b
        
        self.is_trained = True
        self._save_model()


def generate_training_data_from_evals(eval_results_path: str) -> List[Tuple[str, str]]:
    """
    Generate training data from eval results.
    For each task, the optimal pool is the one that achieved highest score.
    """
    with open(eval_results_path) as f:
        data = json.load(f)
    
    # Group by task, find best performing pool
    task_scores = {}
    for result in data.get("details", []):
        task_id = result["task_id"]
        pool = result["policy"].replace("always-", "")
        score = result["overall_score"]
        
        if task_id not in task_scores:
            task_scores[task_id] = {}
        if pool not in task_scores[task_id] or score > task_scores[task_id][pool]:
            task_scores[task_id][pool] = score
    
    # Load original tasks for prompts
    from evals.benchmark import load_tasks
    import asyncio
    tasks = asyncio.run(load_tasks())
    task_map = {t["task_id"]: t for t in tasks}
    
    training_data = []
    for task_id, scores in task_scores.items():
        if task_id in task_map:
            best_pool = max(scores, key=scores.get)
            training_data.append((task_map[task_id]["prompt"], best_pool))
    
    return training_data
