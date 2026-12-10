"""Word tokenizing and counting."""
import re
from collections import Counter

_WORD = re.compile(r"[a-z0-9']+")


def tokenize(text):
    """Lowercase words; apostrophes inside words are kept ("don't"), outer ones stripped."""
    words = []
    for raw in _WORD.findall(text.lower()):
        word = raw.strip("'")
        if word:
            words.append(word)
    return words


def count_words(text):
    """Return a Counter mapping each word to its number of occurrences."""
    return Counter(tokenize(text))


def unique_words(text):
    """Sorted list of distinct words."""
    return sorted(set(tokenize(text)))


def top_words(text, n, stopwords=None):
    """The n most frequent words as (word, count), ties broken alphabetically."""
    if n < 0:
        raise ValueError("n must be >= 0")
    counts = count_words(text)
    if stopwords is not None:
        excluded = {w.lower() for w in stopwords}
        counts = {w: c for w, c in counts.items() if w not in excluded}
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:n]
