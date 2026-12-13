"""F3-E.1 one ledger of integrated model calls (docs/F3E1_ACCEPTANCE.md R1-R3).

Every integrated call is reserved before it is sent, inside `BEGIN IMMEDIATE` (count, then insert), and settled once after:
`sent` (a reply arrived), `failed` (the request may have left Content Warrior; counted) or `released` (nothing left; not
counted). Counted = today's reserved, sent and failed rows, across workspaces: the cap is per runtime. The manual bridge never
reserves. A crash between reserving and settling leaves `reserved`, which stays counted (the conservative side).
"""
from .runtime import DAILY_CAP, today
from .store import new_id, now

ROUTES = ("conversation", "proposal", "retry", "more_context", "specialist_run")
COUNTED = ("reserved", "sent", "failed")


class CapExceeded(Exception):
    pass


def counted(c):
    return c.execute("SELECT count(*) FROM ai_calls WHERE day=? AND state IN ('reserved','sent','failed')", (today(),)).fetchone()[0]


def reserve(c, b, route, refs):
    """Inside the caller's BEGIN IMMEDIATE transaction: one reservation per ref, all or none. Returns the ledger ids."""
    assert route in ROUTES and c.in_transaction
    if counted(c) + len(refs) > DAILY_CAP:
        raise CapExceeded(f"the daily limit of {DAILY_CAP} AI requests would be exceeded; nothing was sent")
    ids = []
    for ref in refs:
        i = new_id("ac")
        c.execute("INSERT INTO ai_calls (id, brand_id, route, ref_id, day, state, created_at) VALUES (?,?,?,?,?,?,?)",
                  (i, b, route, ref, today(), "reserved", now()))
        ids.append(i)
    return ids


def reserve_one(store, b, route, ref=None):
    """Its own transaction: reserve one call now, immediately before sending. Raises CapExceeded."""
    with store._conn() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            i = reserve(c, b, route, [ref])[0]
            c.execute("COMMIT")
            return i
        except BaseException:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise


def settle(c, call_id, state, ref=None):
    assert state in ("sent", "failed", "released")
    if ref is not None:
        c.execute("UPDATE ai_calls SET state=?, settled_at=?, ref_id=coalesce(ref_id, ?) WHERE id=? AND state='reserved'",
                  (state, now(), ref, call_id))
    else:
        c.execute("UPDATE ai_calls SET state=?, settled_at=? WHERE id=? AND state='reserved'", (state, now(), call_id))


def settle_now(store, call_id, state, ref=None):
    with store._conn() as c:
        settle(c, call_id, state, ref)


def settle_ref(c, route, ref, state):
    """Settle the open reservation recorded for one reference (a specialist run), if any."""
    c.execute("UPDATE ai_calls SET state=?, settled_at=? WHERE route=? AND ref_id=? AND state='reserved'", (state, now(), route, ref))
