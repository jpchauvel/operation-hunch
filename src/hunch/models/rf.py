"""Random Forest Hunch Model candidate (research.md R-7, scikit-learn).

Expected outcome is a Gate fail (draws are IID) and the system must handle
that gracefully — failed models never influence plans (FR-008).
"""

from __future__ import annotations

import numpy as np

from hunch.models.base import HunchModel
from hunch.models.features import draw_features, training_matrix
from hunch.store.store import Draw, POOL_SIZE


class RandomForestModel(HunchModel):
    model_id = "random_forest"

    def __init__(self, n_estimators: int = 100, max_depth: int = 6) -> None:
        self.parameters = {"n_estimators": n_estimators, "max_depth": max_depth}
        self._model = None
        self._last_features: list[list[float]] | None = None

    def fit(self, draws: list[Draw]) -> None:
        from sklearn.ensemble import RandomForestClassifier

        xs, ys = training_matrix(draws)
        if not xs or len(set(ys)) < 2:
            self._model = None  # insufficient training data — degrade to uniform
            return
        self._model = RandomForestClassifier(
            n_estimators=self.parameters["n_estimators"],
            max_depth=self.parameters["max_depth"],
            random_state=0,
            n_jobs=1,
        )
        self._model.fit(xs, ys)
        self._last_features = draw_features(draws)  # features for the next draw

    def number_probabilities(self, as_of=None) -> list[float]:
        if self._model is None or self._last_features is None:
            return [1.0 / POOL_SIZE] * POOL_SIZE
        probs = self._model.predict_proba(np.asarray(self._last_features))
        # binary classifier: columns ordered by class label
        classes = list(self._model.classes_)
        if 1 in classes:
            idx = classes.index(1)
            return [float(p[idx]) for p in probs]
        return [0.0] * POOL_SIZE
