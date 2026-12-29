"""Turns a typed phrase into the tokens the keyword spotting model understands,
e.g. "hey jarvis" -> ["▁HE", "Y", "▁JA", "R", "VI", "S"].

The same as the frontend's src/utils/keywordTokens.ts.
The model's vocabulary (bpe.vocab: "piece<tab>score" per line) comes from a SentencePiece
unigram model, so each word is split into the pieces with the highest total score.
"""
import math
from pathlib import Path

WORD_START = "▁"


def load_keyword_vocabulary(path: Path) -> dict[str, float]:
    vocabulary = {}

    for line in path.read_text(encoding="utf-8").strip().splitlines():
        piece, _, score = line.partition("\t")
        vocabulary[piece] = float(score or 0)

    return vocabulary


def to_clean_phrase(phrase: str) -> str:
    """"  Hey   Jarvis " -> "hey jarvis\""""
    return " ".join(phrase.lower().split())


def to_keyword_tokens(phrase: str, vocabulary: dict[str, float]) -> list[str] | None:
    """None when a word can't be built from the vocabulary (e.g. it has digits or symbols)."""
    tokens = []

    for word in phrase.upper().split():
        pieces = _split_word(WORD_START + word, vocabulary)

        if pieces is None:
            return None

        tokens.extend(pieces)

    return tokens or None


def _split_word(word: str, vocabulary: dict[str, float]) -> list[str] | None:
    """The best scoring split of the word into vocabulary pieces."""
    # best_splits[end] = the best split of the first `end` characters: (its score, where its last piece starts)
    best_splits = [(0.0, 0)] + [(-math.inf, -1)] * len(word)

    for end in range(1, len(word) + 1):
        for start in range(end):
            piece_score = vocabulary.get(word[start:end])
            score_before = best_splits[start][0]

            if piece_score is None or score_before == -math.inf:
                continue

            if score_before + piece_score > best_splits[end][0]:
                best_splits[end] = (score_before + piece_score, start)

    if best_splits[-1][0] == -math.inf:
        return None

    pieces = []
    end = len(word)

    while end > 0:
        start = best_splits[end][1]
        pieces.insert(0, word[start:end])
        end = start

    return pieces
