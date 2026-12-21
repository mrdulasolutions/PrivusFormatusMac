"""One independently verifiable task. The teacher never chooses labels or splits."""
from dataclasses import dataclass, asdict
import hashlib
import json
import math
import re
from .security import PACK, require

SYSTEM = ('Extract one order. Output only compact JSON with keys "part_number" (string) '
          'and "quantity" (integer). If either is missing output {}. Never guess.')
PART = re.compile(r"[A-Z]{2,5}-[0-9]{3,6}")


@dataclass(frozen=True)
class Order:
    part_number: str
    quantity: int
    snapshot: str
    row: int

    def label(self):
        return dict(part_number=self.part_number, quantity=self.quantity)


@dataclass(frozen=True)
class Example:
    id: str
    scenario_family: str
    objective_id: str
    messages: list[dict]
    expected_output: dict
    source_refs: list[dict]
    validation: dict
    provenance: dict


def split(rows):
    unique = {}
    for o in rows:
        require(PART.fullmatch(o.part_number) and type(o.quantity) is int and 1 <= o.quantity <= 9999,
                "Use parts like AX-123 and positive whole quantities up to 9999.")
        require(o.part_number not in unique or unique[o.part_number].quantity == o.quantity,
                "Resolve inconsistent quantities for a part in this benchmark.")
        unique[o.part_number] = o
    ordered = sorted(unique.values(), key=lambda x: hashlib.sha256(x.part_number.encode()).digest())
    require(48 <= len(ordered) <= 128, "Attach an orders CSV with 48–128 distinct parts and columns part_number,quantity.")
    return dict(locked=ordered[:12], diagnostic=ordered[12:18], valid=ordered[18:24], train=ordered[24:])


def messages(text, label=None):
    out = [dict(role="system", content=SYSTEM), dict(role="user", content=text)]
    if label is not None:
        out.append(dict(role="assistant", content=json.dumps(label, separators=(",", ":"))))
    return out


def teacher_prompt(o, attempt):
    tone = ["short", "polite one-line", "brief urgent"][attempt]
    return (f"Write one {tone} purchase request for {o.quantity} units of {o.part_number}. "
            f"Include the exact digits {o.quantity} and code {o.part_number}. Only output the request, no other details.")


def grounded(text, o):
    # Only unambiguous imperative lines in a deliberately small vocabulary.
    body = text.replace(o.part_number, " ITEM ")
    if len(text) > 160 or not re.fullmatch(r"[A-Za-z0-9 .,!?]+", body):
        return False
    if body.count("ITEM") != 1 or re.findall(r"\d+", body) != [str(o.quantity)]:
        return False
    body = re.sub(r"\b" + str(o.quantity) + r"\b", " COUNT ", body)
    allowed = set("please supply need request order purchase requesting send provide deliver ship of units unit pieces pcs for kindly we i would like to buy urgently require can you us the item part number".split())
    words = re.findall("[a-z]+", body.lower())
    return "COUNT" in body and set(words) <= allowed | {"count"} and words.count("item") == 1


def cases(rows, group):
    templates = {"locked": "Warehouse ticket — {0} × {1} units",
                 "diagnostic": "Add {1} pieces to my order for {0}.",
                 "valid": "Need {0}, quantity {1}."}
    tasks = [(o, templates[group].format(o.part_number, o.quantity), o.label()) for o in rows]
    for i, o in enumerate(rows[:4 if group == "locked" else 2]):
        fragment = o.part_number if i % 2 else f"{o.quantity} units"
        prefix = {"locked": "Vendor note", "diagnostic": "Draft order", "valid": "Pending order"}[group]
        tasks.append((o, f"{prefix}: {fragment}", {}))
    return tasks


def transfer_suite(groups):
    """Frozen synthetic format checks, independent of the CSV and the training renderer."""
    known = {o.part_number for items in groups.values() for o in items}
    counts = {o.quantity for items in groups.values() for o in items}
    tasks = []
    layouts = ["Receiving worksheet / {0} / requested {1}", "For {0}, reserve {1} units.",
               "SKU={0}; demand={1}", "Allocate {1} pcs to {0}"]
    for i in range(16):
        part = f"YJ-{3147 + i*71}" if i%4 != 3 else f"KT-{267+i*17}"
        count = 213 + 31*i if i%4 != 2 else 18+i
        # Keep this test fixture disjoint even on user-supplied data.
        while part in known:
            part = part.split("-")[0] + "-" + str(int(part.split("-")[1])+1)
        known.add(part)
        while count in counts:
            count += 1
        counts.add(count)
        o = Order(part, count, "synthetic-transfer-v1", i+1)
        if i < 12:
            tasks.append((o, layouts[i%4].format(part, count), o.label()))
        else:
            fragment = part if i%2 else f"{count} pcs"
            tasks.append((o, f"Unfinished line / {fragment}", {}))
    return tasks


def example(o, text, label, origin, job):
    return asdict(Example(hashlib.sha256((job + text).encode()).hexdigest(), o.part_number, job,
                          messages(text, label), label, [dict(snapshot_id=o.snapshot, row=o.row)],
                          dict(schema=True, grounding=True, fixture=True),
                          dict(generator=origin, revision=PACK["revision"], seed=7, version=1)))


def correct(raw, expected):
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError
        return dict(pairs)
    try:
        value = json.loads(raw, object_pairs_hook=unique)
        return value == expected and (not expected or type(value["quantity"]) is int)
    except (ValueError, RecursionError):
        return False


def evaluate(tasks, predict):
    results = [correct(predict(text), label) for _, text, label in tasks]
    n, k = len(results), sum(results)
    p, z = k / n, 1.96
    spread = z * math.sqrt(p * (1-p) / n + z*z / (4*n*n))
    bounds = [round((p + z*z/(2*n) + sign*spread)/(1+z*z/n), 3) for sign in (-1, 1)]
    return dict(passed=k, total=n, abstained=sum(ok for ok, (_, _, label) in zip(results, tasks) if not label),
                wilson95=bounds, outcomes=results)


def qualifies(base, candidate):
    return (candidate["total"] == base["total"] == 16 and candidate["passed"] >= 15
            and candidate["abstained"] == 4 and all(not b or c for b, c in
                zip(base["outcomes"], candidate["outcomes"], strict=True)))
