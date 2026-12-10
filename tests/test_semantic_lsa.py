import numpy as np
from sklearn.feature_extraction.text import TfidfTransformer

from adaptive_lad.experiments.semantic_lsa import (
    CausalLSA,
    normalize_message,
    prior_mean,
    tfidf,
    vectorizer,
    weighted_idf,
)


def test_error_negation_and_body_error_codes_are_not_normalized_away():
    cases = [
        "daemon[123]: operation completed",
        "daemon[456]: operation not completed",
        "daemon[789]: no error",
        "daemon[789]: error",
        "exit code 0",
        "exit code 1",
        "connection established",
        "connection failed",
    ]
    text = [normalize_message(x) for x in cases]
    matrix = vectorizer().transform(text)
    for a, b in [(0, 1), (2, 3), (4, 5), (6, 7)]:
        assert (matrix[a] != matrix[b]).nnz > 0
    assert normalize_message("daemon[123]: error code 17") == "daemon[pid]: error code 17"
    assert "not" in vectorizer().build_analyzer()(text[1])
    assert "no" in vectorizer().build_analyzer()(text[2])
    assert "0" in vectorizer().build_analyzer()(text[4])


def test_weighted_unique_idf_matches_expanded_document_oracle():
    counts = vectorizer(1024).transform(["alpha beta", "alpha not gamma"])
    weights = np.array([3, 2])
    result = weighted_idf(counts, weights)
    repeated = counts[np.repeat([0, 1], weights)]
    oracle = TfidfTransformer(sublinear_tf=True).fit(repeated)
    assert np.allclose(result, oracle.idf_, atol=1e-12)
    assert np.allclose(
        tfidf(counts, result).toarray(), oracle.transform(counts).toarray(), atol=1e-12
    )


def test_causal_mean_excludes_current_future_and_other_hosts():
    vectors = np.array(
        [[1.0, 2.0], [100.0, 200.0], [3.0, 4.0], [5.0, 6.0], [7.0, 8.0]], dtype=np.float32
    )
    hosts = np.array(["a", "b", "a", "a", "a"])
    result = prior_mean(vectors, hosts, 2)
    assert np.array_equal(result, [[0, 0], [0, 0], [1, 2], [2, 3], [4, 5]])
    changed = vectors.copy()
    changed[3:] = -999
    assert np.array_equal(result[:4], prior_mean(changed, hosts, 2)[:4])


def test_numeric_restore_and_lexical_score_cannot_be_bypassed_by_semantic_similarity(tmp_path):
    model = CausalLSA(np.ones(16), np.eye(2, 16), np.eye(2), np.zeros(2), 1.0, 0.1)
    current = previous = np.array([[1.0, 0.0], [1.0, 0.0]])
    score = model.scores(current, previous, np.array([0.0, 0.8]))
    assert np.array_equal(score, [0.0, 8.0])
    file = tmp_path / "model.npz"
    model.save(file)
    restored = CausalLSA.restore(file)
    assert np.array_equal(score, restored.scores(current, previous, np.array([0.0, 0.8])))
    assert model.embed([""])[1][0] == 1.0
