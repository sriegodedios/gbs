def normalize_tokens(tokens: dict) -> dict:
    """Translate X scopes while preserving an omitted refresh scope."""
    normalized = dict(tokens)
    if "scope" in normalized:
        normalized["scopes"] = (normalized.pop("scope") or "").split()
    return normalized
