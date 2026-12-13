"""Account in cents. Only a complete, version-matched 3D review can release funds."""
from decimal import Decimal
import math


def allocate(cents, weights):
    if any(w < 0 or not math.isfinite(w) for w in weights):
        raise ValueError("invalid weights")
    units = [Decimal(str(w)) for w in weights]
    total = sum(units)
    if not total:
        raise ValueError("empty pool")
    raw = [cents*w/total for w in units]
    whole = list(map(int, raw))
    order = sorted(range(len(raw)), key=lambda i: whole[i]-raw[i])
    for i in order[:cents-sum(whole)]:
        whole[i] += 1
    assert sum(whole) == cents
    return whole


def resolve(summary, spec, reviews):
    refund = dict(released=False, status="refunded", refund=spec.bounty_usd)
    pending = dict(released=False, status="pending", held=spec.bounty_usd)
    if summary["winner"] is None or not summary["acceptance"]["passed"]:
        return refund
    eligible = {}
    for m in summary["miners"]:
        if not m["real_passed"] or m["weight"] <= 0:
            continue
        row = reviews.get(m["name"])
        if not row or row.get("version") != m["version"] or row.get("n") != 30:
            return pending
        r = row["real3d"]
        if not all(0 <= r.get(k,-1) <= 1 for k in ("success","collision","dropped","timeout")) or not math.isclose(sum(r.values()),1):
            return pending
        if r["success"] >= spec.sla_success and r["collision"] <= spec.sla_collision:
            eligible[m["name"]] = m["weight"]
    if summary["winner"] not in eligible:
        return refund
    validators = {v["name"]:v["dividend"] for v in summary["validators"]}
    if not sum(validators.values()):
        return pending
    total = round(spec.bounty_usd*100)
    a,b,c,d = allocate(total,[70,15,10,5])
    def pay(pool, cents):
        return {k:v/100 for k,v in zip(pool,allocate(cents,pool.values()))}
    return dict(released=True,status="released",miners=pay(eligible,a),validators=pay(validators,b),
                protocol=c/100,insurance=d/100)
