"""Local BM25 over the synthetic knowledge base."""
import csv
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from importlib.resources import files

import snowballstemmer


DATA = files("support_seminar").joinpath("data")
RUSSIAN_STEMMER = snowballstemmer.stemmer("russian")


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-zа-я0-9]+", text.lower().replace("ё", "е"))
    return RUSSIAN_STEMMER.stemWords(words)


@dataclass(frozen=True)
class Article:
    document_id: str
    domain: str
    version: str
    valid_from: str
    valid_until: str
    title: str
    section: str
    text: str

    @property
    def source(self) -> str:
        return f"{self.document_id}@{self.version}"

    def active_on(self, day: str) -> bool:
        return (not self.valid_from or day >= self.valid_from) and (
            not self.valid_until or day <= self.valid_until
        )


class KnowledgeBase:
    def __init__(self) -> None:
        with DATA.joinpath("kb.tsv").open(encoding="utf-8", newline="") as source:
            self.articles = [Article(**row) for row in csv.DictReader(source, delimiter="\t")]
        self.terms = [
            Counter(tokens(f"{article.title} {article.title} {article.section} {article.text}"))
            for article in self.articles
        ]
        self.document_frequency = Counter(term for counts in self.terms for term in counts)
        self.lengths = [sum(counts.values()) for counts in self.terms]
        self.mean_length = sum(self.lengths) / len(self.articles)

    def search(self, query: str, as_of: str, top_k: int = 3) -> list[dict]:
        query_terms = set(tokens(query))
        k1, b = 1.5, 0.75
        results = []
        for article, counts, length in zip(self.articles, self.terms, self.lengths):
            if not article.active_on(as_of):
                continue
            norm = k1 * (1 - b + b * length / self.mean_length)
            score = 0.0
            for term in sorted(query_terms & counts.keys()):
                frequency = self.document_frequency[term]
                idf = math.log1p((len(self.articles) - frequency + 0.5) / (frequency + 0.5))
                score += idf * counts[term] * (k1 + 1) / (counts[term] + norm)
            if score:
                results.append({**asdict(article), "source": article.source, "score": round(score, 4)})
        return sorted(results, key=lambda result: (-result["score"], result["source"]))[:top_k]
