"""Compact, action-focused Pixabay queries for stock footage.

Short phrases reduce noisy matches from long natural-language descriptions.
Returned footage still requires visual human review.
"""
import re
import unicodedata


_SCENE_QUERIES = {
    "cozy reading corner": "parent child reading book",
    "child choosing book": "child choosing book bookshelf",
    "bright book shelf": "child reading books library",
    "parent observing child": "parent child reading together",
}


_SCENE_VARIANTS = {
    "cozy reading corner": (
        "parent child reading book",
        "mother child storytime",
        "father daughter reading book",
    ),
    "child choosing book": (
        "child choosing book bookshelf",
        "kid picking book library",
        "child selecting picture book",
    ),
    "bright book shelf": (
        "child reading books library",
        "children reading corner",
        "kids reading nook books",
    ),
    "parent observing child": (
        "parent child reading together",
        "mother child reading picture book",
        "father child story book",
    ),
}


def _normalize(value):
    value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def perluas_query_visual(kata_kunci):
    """Return a compact action-focused query for known generic scene labels.

    Unknown or already descriptive queries are preserved. This is query
    refinement, not semantic verification or automatic footage approval.
    """
    normalized = _normalize(kata_kunci)
    if not normalized:
        return ""
    return _SCENE_QUERIES.get(normalized, str(kata_kunci).strip())


def varian_kueri_visual(kata_kunci):
    """Return ordered, concise alternatives for supported scene types."""
    normalized = _normalize(kata_kunci)
    if not normalized:
        return ()
    return _SCENE_VARIANTS.get(normalized, (str(kata_kunci).strip(),))
