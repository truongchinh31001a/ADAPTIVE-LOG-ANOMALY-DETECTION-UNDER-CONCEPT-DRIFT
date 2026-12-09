import numpy as np
import pandas as pd
import pytest
import torch

from adaptive_lad.detectors.deep_log import DeepLogDetector
from adaptive_lad.experiments.baseline_validation import infer_top_k
from adaptive_lad.experiments.oov_study import (
    SignatureCatalogue,
    parameter_signature,
    selected_prior_contexts,
)


def test_narrow_parameters_preserve_error_status_count_user_and_paths():
    a = "daemon[123]: ERROR status 500 count 7 user=root /data/x blk_-22 0xAB 10.1.2.3:80"
    b = "daemon[456]: ERROR status 500 count 7 user=root /data/x blk_33 0xCD 10.4.5.6:99"
    assert parameter_signature(a) == parameter_signature(b)
    for before, after in [
        ("ERROR", "INFO"),
        ("500", "404"),
        ("count 7", "count 8"),
        ("root", "guest"),
        ("/data/x", "/data/y"),
    ]:
        assert parameter_signature(a) != parameter_signature(a.replace(before, after))
    assert parameter_signature("999.1.2.3") == "999.1.2.3"
    assert parameter_signature("10.1.2.3:99999") == "10.1.2.3:99999"
    assert parameter_signature("literal <IP>") is None
    assert parameter_signature("deadbeef 1234") == "deadbeef 1234"


def test_catalogue_train_support_ambiguity_and_no_future_extension():
    catalogue = SignatureCatalogue(["A", "B"])
    for i in range(5):
        catalogue.observe("c", f"p[{i}]: ok", "A", f"h{i % 2}", i + 1)
        catalogue.observe("c", f"q[{i}]: ok", "A", "h", i + 1)
        catalogue.observe("c", f"r[{i}]: ok", "A" if i else "B", f"h{i % 2}", i + 1)
    catalogue.freeze()
    assert catalogue.lookup("c", "p[999]: ok")[:2] == ("A", "eligible")
    assert catalogue.lookup("c", "q[999]: ok")[1] == "insufficient_sequences"
    assert catalogue.lookup("c", "r[999]: ok")[1] == "ambiguous_templates"
    assert catalogue.lookup("other", "p[999]: ok")[0] is None
    for _ in range(1000):
        assert catalogue.lookup("c", "p[999]: fatal")[0] is None
    with pytest.raises(RuntimeError):
        catalogue.observe("c", "new", "A", "h", 100)


def test_target_alias_does_not_rewrite_history_or_read_future():
    codes = np.array([2, 1, 3, 4, 5])
    keys = np.array(["a", "a", "b", "a", "a"])
    positions = np.array([1, 3])
    contexts = selected_prior_contexts(codes, keys, positions, 2)
    assert contexts.tolist() == [[0, 2], [2, 1]]
    changed = codes.copy()
    changed[3:] = 99
    assert np.array_equal(selected_prior_contexts(changed, keys, positions, 2), contexts)
    assert codes.tolist() == [2, 1, 3, 4, 5]


def test_alias_still_uses_model_topk_instead_of_accepting_as_normal():
    detector = DeepLogDetector(sequence_length=2, embedding_dim=2, hidden_size=4, top_k=9)
    detector._ensure_templates(pd.DataFrame({"template_id": [f"T{i}" for i in range(10)]}))
    assert detector.model is not None
    with torch.no_grad():
        detector.model.output.weight.zero_()
        detector.model.output.bias.zero_()
        detector.model.output.bias[2] = 10
        detector.model.output.bias[11] = -10
    context = np.array([[0, 1], [0, 1]], dtype=np.int64)
    original = context.copy()
    result = infer_top_k(detector, context, np.array([2, 11], dtype=np.int64), [9])
    assert result["miss_k9"].tolist() == [0, 1]
    unknown = infer_top_k(detector, context, np.array([1, 1], dtype=np.int64), [9])
    assert unknown["miss_k9"].tolist() == [1, 1]
    assert np.array_equal(context, original)
