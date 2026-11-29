"""Plan incremental writes and protect the last validated financial state."""

from dataclasses import dataclass

from simulators.source_layout import HEADERS

from .validation import Rejection, validate_source, violations


def marker(tab, key):
    return tab, tuple(map(str, key))


@dataclass
class Publication:
    writes: dict
    deletes: dict
    pending: set
    rejects: list
    summary: dict


def reconcile(raw, previous, pending):
    accepted, observed, locations, rejects, unknown_keys = validate_source(raw)
    proposed = {tab: {**previous[tab], **accepted[tab]} for tab in HEADERS}
    candidates = set()
    blocked = {}
    for tab in HEADERS:
        missing = previous[tab].keys() - observed[tab]
        limit = max(1, len(previous[tab]) // 20)
        if missing and (tab in unknown_keys or len(missing) > limit):
            blocked[tab] = {"missing_rows": len(missing), "limit": limit, "invalid_primary_keys": tab in unknown_keys}
            continue
        for key in missing:
            identity = marker(tab, key)
            if identity in pending:
                del proposed[tab][key]
            candidates.add(identity)

    changes = {
        (tab, key)
        for tab in HEADERS
        for key in proposed[tab].keys() | previous[tab].keys()
        if proposed[tab].get(key) != previous[tab].get(key)
    }
    while True:
        rejected_changes = {}
        for involved, reason in violations(proposed, previous):
            affected = changes.intersection(involved)
            if not affected:
                raise ValueError(f"Previously published data failed validation: {reason}.")
            for identity in affected:
                rejected_changes.setdefault(identity, reason)
        if not rejected_changes:
            break
        for (tab, key), reason in rejected_changes.items():
            source_row, values = locations[tab].get(key, (None, None))
            rejects.append(Rejection(tab, source_row, key, "CROSS_RULE", reason, values))
            if key in previous[tab]:
                proposed[tab][key] = previous[tab][key]
            else:
                proposed[tab].pop(key, None)
            changes.remove((tab, key))

    writes, deletes, counts = {}, {}, {}
    for tab in HEADERS:
        writes[tab] = {key: values for key, values in proposed[tab].items() if (tab, key) in changes}
        deletes[tab] = sorted(previous[tab].keys() - proposed[tab].keys())
        for key in deletes[tab]:
            candidates.discard(marker(tab, key))
        inserted = sum(key not in previous[tab] for key in writes[tab])
        counts[tab] = {"source": len(raw[tab]), "inserted": inserted, "updated": len(writes[tab]) - inserted,
                       "deleted": len(deletes[tab]), "published": len(proposed[tab])}
    summary = {"tables": counts, "rejected": len({(r.tab, r.row, r.key) for r in rejects}),
               "validation_errors": len(rejects), "delete_candidates": len(candidates), "deletions_blocked": blocked}
    return Publication(writes, deletes, candidates, rejects, summary)
