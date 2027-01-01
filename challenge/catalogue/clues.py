"""Reusable clue wording for the eight sabotage patterns used by Orbit Mart."""

CLUE_TEMPLATES = {
    "constant": {
        "module": "A numeric constant may have been changed in {module}.",
        "window": "The change was delivered {window}.",
        "pattern": "Look for a changed rate, threshold, limit or fixed value.",
    },
    "off_by_one": {
        "module": "A boundary in {module} may have shifted.",
        "window": "The change was delivered {window}.",
        "pattern": "Check equality and boundary conditions for a one-step difference.",
    },
    "flipped": {
        "module": "A comparison in {module} may have been reversed.",
        "window": "The change was delivered {window}.",
        "pattern": "Compare less-than, greater-than and equality operators.",
    },
    "rounding": {
        "module": "A rounding rule in {module} may have changed.",
        "window": "The change was delivered {window}.",
        "pattern": "Inspect decimal conversion, rounding mode and truncation.",
    },
    "swapped_args": {
        "module": "Two values may have been passed in the wrong order in {module}.",
        "window": "The change was delivered {window}.",
        "pattern": "Check function argument order and numerator/denominator roles.",
    },
    "validation": {
        "module": "A validation check in {module} may have been removed.",
        "window": "The change was delivered {window}.",
        "pattern": "Test rejected inputs, missing values and boundary quantities.",
    },
    "stale_cache": {
        "module": "A cached value in {module} may not be refreshing.",
        "window": "The change was delivered {window}.",
        "pattern": "Trace updates and confirm dependent cached values are invalidated.",
    },
    "timezone": {
        "module": "A time calculation in {module} may use the wrong timezone.",
        "window": "The change was delivered {window}.",
        "pattern": "Check UTC conversion, offsets, midnight and daylight boundaries.",
    },
}


def templates_for(pattern):
    """Return a fresh JSON-friendly clue template for a known sabotage pattern."""
    if pattern not in CLUE_TEMPLATES:
        raise KeyError("unknown sabotage pattern: %s" % pattern)
    return dict(CLUE_TEMPLATES[pattern])
