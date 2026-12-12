"""F3-B capability registry (docs/F3B_ACCEPTANCE.md R1; architecture docs/F3A_ARCHITECTURE.md §2.1).

One static, closed table built at import from existing constants. Every key maps to code that already exists; nothing here
runs a capability, creates a record or calls a model. The 31 keys are frozen (F3-A.1, registry version `f3a1-31`): adding or
removing one invalidates the sealed Q2 set. Founder-only actions (approval, final approval, delivery acceptance, unlock,
supersede) are not in the registry and are unreachable from AI output.
"""
from .agency import ROUTABLE, UPSTREAM
from .proposals import TASKS
from .reasoning import CALCS

VERSION = "f3a1-31"
AI_STATES = ("suggestion", "proposal")  # the highest ladder states an AI path may reach; never approved
LADDER = ("suggestion", "proposal", "approved", "executed", "verified")
FOUNDER_ONLY_MARKS = ("approv", "accept", "lock", "supersed", "final", "deliver")
REQUIRES = ("runtime", "project", "plan", "bound")

CALC_CALLABLE = {"crop_equivalence": "cw.grounding.equivalent_ff", "shutter_180": "cw.grounding.shutter_180",
                 "light_per_frame": "cw.grounding.light_per_frame_ratio", "slow_motion": "cw.grounding.slow_motion_factor",
                 "spoken_duration": "cw.grounding.spoken_seconds", "aspect": "cw.grounding.aspect"}


def founder_only(key):
    k = (key or "").lower()
    return any(m in k for m in FOUNDER_ONLY_MARKS)


def _e(key, kind, max_ai_state, callable_, calls=0, requires=(), prereq=(), label=""):
    return {"key": key, "kind": kind, "max_ai_state": max_ai_state, "callable": callable_, "calls": calls,
            "requires": tuple(requires), "prereq": tuple(prereq), "label": label}


def _build():
    out = [_e("answer", "answer", "suggestion", "cw.conversations.Conversations.send", label="Discuss in the reply")]
    out += [_e("compute:" + c, "compute", "suggestion", CALC_CALLABLE[c], label="Calculation: " + c.replace("_", " "))
            for c in CALCS]
    out += [_e("plan:" + t, "record_proposal", "proposal", "cw.proposals.Bridge.create_request", 1,
               ("runtime", "project", "plan"), label="Plan proposal: " + t.replace("_", " ")) for t in TASKS]
    out += [_e("office:" + r, "office_task", "proposal", "cw.agency.Agency.confirm", 0, ("project",), UPSTREAM.get(r, ()),
               label="Office task: " + r.replace("_", " ")) for r in ROUTABLE]
    out += [_e("edit:assist", "edit_proposal", "proposal", "cw.edit_assist.EditAssist.create_request", 1,
               ("runtime", "project", "bound"), label="Editing assistance request"),
            _e("production:assemble", "production_action", "suggestion", "cw.production.Production.assemble", 0,
               ("project", "bound"), label="Assemble (founder only)"),
            _e("production:render", "production_action", "suggestion", "cw.editing.Editing.execute", 0,
               ("project", "bound"), label="Render (founder only)"),
            _e("fact:record", "fact_entry", "suggestion", "cw.store.Store.create_fact", label="Workspace fact (founder enters)")]
    return out


ENTRIES = _build()
REGISTRY = {e["key"]: e for e in ENTRIES}
KEYS = tuple(e["key"] for e in ENTRIES)


def _check():
    assert len(KEYS) == 31 and len(REGISTRY) == 31, "the registry is frozen at 31 keys"
    for e in ENTRIES:
        assert e["max_ai_state"] in AI_STATES, e["key"]
        assert not founder_only(e["key"]), e["key"]
        assert set(e["requires"]) <= set(REQUIRES), e["key"]
        assert ("runtime" in e["requires"]) == (e["calls"] == 1), e["key"]


_check()


def responsibility(key):
    """The W4-C responsibility whose fixed cue words apply to this key (V-C2 exclusion check), or None."""
    if key.startswith("office:"):
        return key[7:]
    if key.startswith("plan:") and key[5:] in ROUTABLE:
        return key[5:]
    return None
