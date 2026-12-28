"""Shared WeSearch extraction metrics."""

from __future__ import annotations

from collections import Counter
from typing import cast

import re


def tokenize(text: str) -> list[str]:
    """Return lowercase alphanumeric tokens."""
    return cast(list[str], re.findall(r"[A-Za-z0-9_]+", text.lower()))


def token_f1(pred: str, ref: str) -> float:
    """Return token-overlap F1 between prediction and reference.

    Args:
      pred: The predicted text.
      ref: The reference text.

    Returns:
      score: Token F1 in ``[0, 1]``.

    """
    pred_tokens = tokenize(pred)
    ref_tokens = tokenize(ref)
    if not pred_tokens and not ref_tokens:
        return 1.0
    if not pred_tokens or not ref_tokens:
        return 0.0
    common = sum((Counter(pred_tokens) & Counter(ref_tokens)).values())
    if common == 0:
        return 0.0
    precision = common / len(pred_tokens)
    recall = common / len(ref_tokens)
    return 2 * precision * recall / (precision + recall)


def normalized_char_similarity(pred: str, ref: str) -> float:
    """Return bigram Jaccard similarity after whitespace normalization.

    Args:
      pred: The predicted text.
      ref: The reference text.

    Returns:
      score: Bigram Jaccard similarity in ``[0, 1]``.

    """
    pred_text = " ".join(pred.split())
    ref_text = " ".join(ref.split())
    if not pred_text and not ref_text:
        return 1.0
    if not pred_text or not ref_text:
        return 0.0
    pred_bigrams = _bigrams(pred_text)
    ref_bigrams = _bigrams(ref_text)
    intersection = sum((pred_bigrams & ref_bigrams).values())
    union = sum((pred_bigrams | ref_bigrams).values())
    return intersection / union if union else 1.0


def _bigrams(text: str) -> Counter[str]:
    if len(text) < 2:
        return Counter([text])
    return Counter(text[index : index + 2] for index in range(len(text) - 1))


__all__ = ["normalized_char_similarity", "token_f1", "tokenize"]
