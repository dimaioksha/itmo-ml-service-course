from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression


_RNG_SEED = 42


def build_random_classifier(n_features: int = 8, classes: tuple[str, ...] = ("low", "medium", "high")) -> LogisticRegression:
    rng = np.random.default_rng(_RNG_SEED)
    n_samples = max(150, n_features * 25)
    X = rng.normal(size=(n_samples, n_features))
    weights = rng.normal(size=(len(classes), n_features))
    logits = X @ weights.T
    y = np.argmax(logits + rng.normal(scale=0.5, size=logits.shape), axis=1)

    model = LogisticRegression(max_iter=200)
    model.fit(X, y)
    model.classes_labels_ = list(classes)  # type: ignore[attr-defined]
    return model


_LINEAR_MODEL: LogisticRegression | None = None


def _get_model(n_features: int, classes: tuple[str, ...]) -> LogisticRegression:
    global _LINEAR_MODEL
    if _LINEAR_MODEL is None:
        _LINEAR_MODEL = build_random_classifier(n_features=n_features, classes=classes)
    return _LINEAR_MODEL


def predict_linear(payload: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    features = payload.get("features")
    if not isinstance(features, list) or not features:
        raise ValueError("payload.features должен быть непустым списком чисел")
    try:
        x = np.asarray(features, dtype=float).reshape(1, -1)
    except (TypeError, ValueError) as exc:
        raise ValueError("Все значения features должны быть числами") from exc

    classes = tuple(config.get("classes") or ("low", "medium", "high"))
    expected_features = int(config.get("n_features") or x.shape[1])
    if x.shape[1] != expected_features:
        raise ValueError(
            f"Ожидалось {expected_features} признаков, получено {x.shape[1]}"
        )

    model = _get_model(expected_features, classes)
    probs = model.predict_proba(x)[0]
    label_idx = int(np.argmax(probs))
    labels = getattr(model, "classes_labels_", [str(c) for c in model.classes_])
    return {
        "label": labels[label_idx],
        "confidence": float(probs[label_idx]),
        "scores": {labels[i]: float(probs[i]) for i in range(len(labels))},
    }
