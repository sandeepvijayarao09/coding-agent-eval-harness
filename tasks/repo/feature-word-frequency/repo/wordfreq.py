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
