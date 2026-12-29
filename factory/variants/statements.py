"""Proof directions for the signed results, independent of CLI diagnostics.

The strategies are trusted source code. No tactics, declarations or names come
from a submitted artifact. The joint module replaces the Variant namespace.
"""

GROUPS = {
    "drop-twins": (False, "exact fun h => Variant.GroupReplay.lostRows h.1"),
    # Midnight on day two lies between 23:00 and 02:00 in the skipped group.
    "drop-overnight": (False, """intro h
refine h.2.2.2.2.2 (Variant.GroupReplay.sample.groups[1]'(of_decide_eq_true rfl)) ?_ ?_
  (some 86400000000) ?_ ?_ <;> decide +kernel"""),
    # With neither bounds nor a null count, even the epoch is covered.
    "drop-unknown": (False, """intro h
refine h.2.2.2.2.2 (Variant.GroupReplay.sample.groups[2]'(of_decide_eq_true rfl)) ?_ ?_
  (some 0) ?_ ?_ <;> decide +kernel"""),
    "past-cutoff": (False, "exact fun h => Variant.GroupReplay.lostRows h.1"),
}

WORKERS = {
    "cross-offsets": (True, "decide +kernel"),
    "erase-hidden": (False, "exact fun h => absurd h.2.2.2 (by decide +kernel)"),
    "shift-packet": (False, "exact fun h => absurd h.2.2.2 (by decide +kernel)"),
    "stale-gates": (True, "decide +kernel"),
}

OVERLAP = {
    "gather-ring": (False, """intro h
have first := (h.strict.coverage (0, 0)).mpr (.head _)
rw [Variant.OverlapReplay.order] at first
cases first"""),
    "crossed-groups": (False, """intro h
have first := (h.strict.coverage (3, 0)).mpr (of_decide_eq_true rfl)
rw [Variant.OverlapReplay.order] at first
cases first"""),
    "duplicate-wait": (False, """intro h
have hist := h.records.handles Variant.OverlapReplay.sample.streams[0] (.head _)
  (.submit, (0, 0)) (.head _)
rcases hist with eq | eq | ⟨_, _, eq⟩ <;> cases eq"""),
    "inverted-posts": (False, """intro h
have bad := h.records.fifo 0 Variant.OverlapReplay.sample.streams[0] rfl
  0 Variant.OverlapReplay.sample.groups[0] rfl
change [1, 0] = [0, 1] at bad
cases bad"""),
}


KV = {
    "inverse-value-cycle": (True, "exact ObservedEvents.stream_of_all Variant.KVReplay.sameEvents"),
    "double-identity": (True, "exact ObservedEvents.stream_of_all Variant.KVReplay.sameEvents"),
    "masked-twin-read": (True, """apply ObservedEvents.stream_of_all
decide +kernel"""),
    "stale-layer-order": (False, "exact fun h => absurd (h 0 _ rfl) (by decide +kernel)"),
}


def direction(label, tag, spec):
    # The continuation witness is a checkpoint test. Measurements have a
    # separate, stricter predicate. In these cases the checkpoint is intact.
    if label == "continuation":
        return True, "exact Reshard.Continuation.continuation Variant.ContinuationReplay.checked"
    table = {"kv-decode": KV, "groups": GROUPS, "overlap": OVERLAP, "workers": WORKERS}
    if label in table:
        return table[label][tag]
    # All three other families can use the pinned refusal tactic unchanged.
    return False, spec.deny.replace("FactoryFault.", "Variant.")
