"""Tests for shared WeSearch extraction metrics."""

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.scorers import (
    normalized_char_similarity,
    token_f1,
)


def test_token_f1_is_one_for_identical_text() -> None:
    assert token_f1("Hello World", "hello world") == 1.0


def test_token_f1_is_zero_when_prediction_is_empty() -> None:
    assert token_f1("", "main content") == 0.0


def test_char_similarity_is_one_for_identical_text() -> None:
    assert normalized_char_similarity("Hello  World", "Hello World") == 1.0


def test_char_similarity_is_zero_when_prediction_is_empty() -> None:
    assert normalized_char_similarity("", "main content") == 0.0


def test_empty_texts_score_as_identical() -> None:
    assert token_f1("", "") == 1.0
    assert token_f1("alpha", "") == 0.0
    assert token_f1("abc", "xyz") == 0.0
    assert normalized_char_similarity("", "") == 1.0
    assert normalized_char_similarity("a", "") == 0.0
    assert normalized_char_similarity("a", "a") == 1.0


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
