"""Scene-aware search phrases for stock footage.

This improves search intent only; returned footage still requires visual human review.
"""
import re
import unicodedata


_SCENE_QUERIES = {
    "cozy reading corner": (
        "parent and young child reading a picture book together in a cozy "
        "colorful home reading corner"
    ),
    "child choosing book": (
        "young child selecting and taking a picture book from a bookshelf "
        "in a children's library"
    ),
    "bright book shelf": (
        "bright colorful child-friendly reading nook with books and a young "
        "child sitting down to read"
    ),
    "parent observing child": (
        "parent sitting beside young child and encouraging the child while "
        "they read a picture book together at home"
    ),
}


def _normalize(value):
    value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def perluas_query_visual(kata_kunci):
    """Return a concrete action/context query for known generic scene labels.

    Unknown or already descriptive queries are preserved to avoid inventing
    scene intent. This is query expansion, not a claim of visual verification.
    """
    normalized = _normalize(kata_kunci)
    if not normalized:
        return ""
    return _SCENE_QUERIES.get(normalized, str(kata_kunci).strip())
