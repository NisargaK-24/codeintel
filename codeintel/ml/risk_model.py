import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

try:
    from sklearn.ensemble import RandomForestClassifier
    import joblib
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

from codeintel.ml.features import CommitFeatureExtractor

# Heuristic regex matching bug-fix / defect-remedy commit messages
BUG_FIX_PATTERN = re.compile(
    r"\b(fix|fixed|fixes|bug|patch|hotfix|crash|error|issue|defect|regression|revert|resolve|broken)\b",
    re.IGNORECASE
)


class CommitRiskModel:
    """
    Local Machine Learning model for predictive commit risk and defect likelihood.
    Trained strictly locally on repository commit history software metrics without external APIs or LLMs.
    """

    def __init__(self, model_path: Optional[Path] = None):
        self.extractor = CommitFeatureExtractor()
        self.model_path = model_path
        self._clf: Optional[Any] = None
        self._is_trained = False
        self._feature_importances: Dict[str, float] = {}

        if model_path and model_path.exists() and HAS_SKLEARN:
            self.load(model_path)

    @property
    def is_trained(self) -> bool:
        return self._is_trained

    def train_on_commits(
        self,
        commits: List[Any],
        impacts: Optional[Dict[str, Any]] = None,
        author_history: Optional[Dict[str, int]] = None
    ) -> Dict[str, Any]:
        """
        Train the model locally on extracted commit features using SZZ-inspired bug-fix labeling.
        """
        if not commits:
            return {"trained": False, "reason": "No commits provided"}

        X_list: List[List[float]] = []
        y_list: List[int] = []

        # Collect features and heuristic labels
        for commit in commits:
            imp = impacts.get(commit.hash) if impacts else None
            author_exp = author_history.get(commit.author, 1) if author_history else 1
            feat = self.extractor.extract_features(commit, imp, author_exp)
            vec = self.extractor.features_to_vector(feat)
            X_list.append(vec)

            # SZZ-inspired heuristic: Commits addressing bugs or high-churn hotfixes are positive samples
            msg = commit.message or ""
            is_fix = bool(BUG_FIX_PATTERN.search(msg))
            total_churn = feat.get("total_churn", 0.0)
            blast = feat.get("blast_radius", 0.0)

            # Label 1 (risky/defect-prone) if fixing a prior bug or large unreviewed blast radius
            label = 1 if (is_fix or (total_churn > 300 and blast > 5)) else 0
            y_list.append(label)

        pos_count = sum(y_list)
        neg_count = len(y_list) - pos_count
        can_train_classifier = (
            HAS_SKLEARN and
            len(commits) >= 5 and
            pos_count >= 1 and
            neg_count >= 1
        )

        if can_train_classifier:
            X = np.array(X_list, dtype=np.float32)
            y = np.array(y_list, dtype=np.int32)
            self._clf = RandomForestClassifier(
                n_estimators=50,
                max_depth=5,
                random_state=42,
                class_weight="balanced"
            )
            self._clf.fit(X, y)
            self._is_trained = True

            importances = self._clf.feature_importances_
            self._feature_importances = {
                name: round(float(imp), 4)
                for name, imp in zip(self.extractor.FEATURE_NAMES, importances)
            }
        else:
            self._clf = None
            self._is_trained = True
            # Calibrated empirical JIT-DP prior feature importances
            self._feature_importances = {
                "total_churn": 0.25,
                "blast_radius": 0.25,
                "critical_components_count": 0.15,
                "file_entropy": 0.15,
                "files_changed_count": 0.10,
                "author_experience_commits": 0.10
            }

        return {
            "trained": True,
            "sample_count": len(commits),
            "defect_samples": int(pos_count),
            "classifier_active": can_train_classifier,
            "feature_importances": self._feature_importances
        }

    def predict_defect_probability(self, features: Dict[str, float]) -> Tuple[float, List[Tuple[str, float]]]:
        """
        Predict probability (0.0 to 1.0) of this commit introducing a defect or regression.
        Combines empirical JIT-DP prior weights with local Random Forest classification.
        Returns (probability, top_contributing_features).
        """
        churn = features.get("total_churn", 0.0)
        blast = features.get("blast_radius", 0.0)
        crit = features.get("critical_components_count", 0.0)
        entropy = features.get("file_entropy", 0.0)
        files = features.get("files_changed_count", 1.0)
        exp = features.get("author_experience_commits", 1.0)

        # Baseline snapshot normalization: if a large codebase is imported (>15 files, >1000 churn)
        # evaluate churn density per file to prevent misleading churn spikes
        if files > 15 and churn > 1000:
            churn_density = churn / max(1.0, files)
            churn_comp = min(churn_density / 200.0, 1.0)
        else:
            churn_comp = min(churn / 400.0, 1.0)

        # Calibrated empirical JIT-DP prior
        prior_score = (
            churn_comp * 0.25 +
            min(blast / 12.0, 1.0) * 0.25 +
            min(crit / 3.0, 1.0) * 0.15 +
            min(entropy / 2.0, 1.0) * 0.15 +
            min(files / 8.0, 1.0) * 0.10 +
            max(0.0, 1.0 - (exp / 20.0)) * 0.10
        )
        prior_prob = round(min(1.0, max(0.0, prior_score)), 3)

        if self._is_trained and HAS_SKLEARN and self._clf is not None:
            vec = self.extractor.features_to_vector(features)
            X = np.array([vec], dtype=np.float32)
            rf_prob = float(self._clf.predict_proba(X)[0][1])
            # Bayes shrinkage blend between RF and calibrated prior
            proba = round(0.65 * rf_prob + 0.35 * prior_prob, 3)
        else:
            proba = prior_prob

        # Identify top contributing factors for this prediction
        contributions: List[Tuple[str, float]] = []
        for name in self.extractor.FEATURE_NAMES:
            val = features.get(name, 0.0)
            weight = self._feature_importances.get(name, 0.05)
            impact_val = val * weight
            if impact_val > 0:
                contributions.append((name, round(float(impact_val), 3)))

        contributions.sort(key=lambda x: x[1], reverse=True)

        return round(proba, 3), contributions[:5]

    def save(self, path: Path) -> None:
        """Persist trained model weights to disk."""
        if HAS_SKLEARN and self._clf:
            path.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump({"model": self._clf, "importances": self._feature_importances}, str(path))

    def load(self, path: Path) -> None:
        """Load trained model weights from disk."""
        if HAS_SKLEARN and path.exists():
            data = joblib.load(str(path))
            self._clf = data.get("model")
            self._feature_importances = data.get("importances", {})
            self._is_trained = True
