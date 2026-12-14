"""Lightweight text similarity (TF-IDF cosine) with no heavy ML dependencies."""
from __future__ import annotations

import math
import re
from collections import Counter

STOP = set("""a an the and or of to in on for with by is are was were be been it this that these those as at from
i you we they he she my your our their me us them can could should would will shall may might do does did have has
had what which who whom how when where why about into over under than then so if not no yes please hi hello hey
want need like know tell get give any some""".split())


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9+#.]+", (text or "").lower())
    out = []
    for w in words:
        w = w.strip(".")
        if len(w) < 2 or w in STOP:
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def tfidf_vectors(docs: list[str]) -> list[dict[str, float]]:
    toks = [tokens(d) for d in docs]
    df = Counter()
    for t in toks:
        df.update(set(t))
    n = len(docs)
    vecs = []
    for t in toks:
        tf = Counter(t)
        vec = {w: (c / max(len(t), 1)) * (math.log((1 + n) / (1 + df[w])) + 1) for w, c in tf.items()}
        vecs.append(vec)
    return vecs


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def similarity(a: str, b: str, corpus: list[str] | None = None) -> float:
    docs = [a, b] + (corpus or [])
    vecs = tfidf_vectors(docs)
    return cosine(vecs[0], vecs[1])
