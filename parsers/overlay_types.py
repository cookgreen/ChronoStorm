"""Westwood overlay IDs are zero-based positions in the ordered type list."""

def overlay_ids(rules):
    # INI keys are labels, not internal indices. Missing numeric keys do
    # not create empty slots (e.g. retail keys 40 and 41 are absent).
    return tuple(value.strip() for value in rules.section('OverlayTypes').values() if value.strip())


def overlay_identifier(ids, index):
    if 0 <= index < min(255, len(ids)):
        return ids[index]
    return None
