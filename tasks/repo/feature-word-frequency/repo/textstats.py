"""Simple readability statistics built on wordfreq.tokenize."""
import re

from wordfreq import tokenize

_SENTENCE_END = re.compile(r"[.!?]+")


def sentence_count(text):
    """Number of non-empty sentences terminated by ., ! or ? (a trailing fragment counts)."""
    return sum(1 for part in _SENTENCE_END.split(text) if part.strip())


def average_word_length(text):
    """Mean length of the tokens in text (0.0 when there are none)."""
    words = tokenize(text)
    if not words:
        return 0.0
    return sum(len(w) for w in words) / len(words)


def lexical_density(text):
    """Distinct words divided by total words (0.0 for empty text)."""
    words = tokenize(text)
    return len(set(words)) / len(words) if words else 0.0
