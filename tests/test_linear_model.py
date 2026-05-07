import pytest

from app.ml.linear import predict_linear


def test_predict_linear_returns_label_and_scores() -> None:
    config = {"n_features": 8, "classes": ["low", "medium", "high"]}
    result = predict_linear({"features": [0.1] * 8}, config)
    assert result["label"] in {"low", "medium", "high"}
    assert 0.0 <= result["confidence"] <= 1.0
    total = sum(result["scores"].values())
    assert pytest.approx(total, abs=1e-6) == 1.0


def test_predict_linear_rejects_bad_payload() -> None:
    config = {"n_features": 8, "classes": ["low", "medium", "high"]}
    with pytest.raises(ValueError):
        predict_linear({"features": []}, config)
    with pytest.raises(ValueError):
        predict_linear({"features": [1.0, 2.0]}, config)
    with pytest.raises(ValueError):
        predict_linear({"features": ["foo", "bar"] * 4}, config)
