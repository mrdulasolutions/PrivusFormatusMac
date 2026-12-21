import csv
import hashlib
import io
import json
from pathlib import Path
import re
from .orders import Order
from .security import checked, require, Stop

SECRET = re.compile(r"(?i)(?:password|api[_ -]?key|token|secret|authorization|private[_ -]?key|bearer|eyJ[\w-]{12,}\.|sk-[\w-]{12,}|AKIA[A-Z0-9]{16}|[\w.+-]+@[\w.-]+\.\w+|\b\d{3}-\d{2}-\d{4}\b)")
TYPES = {".txt", ".md", ".csv", ".json", ".jsonl"}


def safe(text):
    require(isinstance(text, str) and not SECRET.search(text) and "\0" not in text,
            "Remove possible credentials, personal fields or binary content before continuing.")
    return text


class LocalFiles:
    descriptor = dict(name="local-files", version=1, extensions=sorted(TYPES), mode="offline", access="read-only")

    @staticmethod
    def snapshot(path):
        p = Path(path)
        ext = p.suffix.lower()
        require(ext in TYPES and not p.name.startswith("."), "Choose CSV, TXT, Markdown, JSON or JSONL.")
        safe(p.name)
        with checked(p, 2**20) as file:
            raw = file.read(2**20 + 1)
        require(len(raw) <= 2**20, "Choose files up to 1 MiB.")
        key = hashlib.sha256(ext.encode()+b"\0"+raw).hexdigest()
        chunks = []
        try:
            text = safe(raw.decode("utf-8-sig"))
            if ext == ".csv":
                rows = csv.reader(io.StringIO(text), strict=True)
                header = [x.strip().lower() for x in next(rows)]
                require(len(set(header)) == len(header) <= 64 and all(header), "Fix empty or duplicate column names.")
                for i, row in enumerate(rows, 2):
                    require(len(row) == len(header), "Check the number of fields in each CSV row.")
                    chunks.append((i, json.dumps(dict(zip(header, row)), ensure_ascii=False)))
            elif ext in (".json", ".jsonl"):
                values = [json.loads(text)] if ext == ".json" else [json.loads(line) for line in text.splitlines()]
                for i, obj in enumerate(values, 1):
                    chunks.append((i, safe(json.dumps(obj, ensure_ascii=False, allow_nan=False))))
            else:
                chunks = [(i, line.strip()) for i, line in enumerate(text.splitlines(), 1) if line.strip()]
        except (ValueError, StopIteration, csv.Error, RecursionError):
            raise Stop("Check the file format and UTF-8 encoding.") from None
        require(0 < len(chunks) <= 5000 and all(len(body) <= 4096 for _, body in chunks),
                "Use 1–5,000 records of up to 4,096 characters each.")
        return key, p.name, chunks


def orders(db, ids):
    for key in ids:
        name = db.execute("select name from sources where id=?", (key,)).fetchone()[0]
        if name.lower().endswith(".csv"):
            for n, body in db.execute("select pos, body from chunks where src=?", (key,)):
                row = json.loads(body)
                if {"part_number", "quantity"} <= row.keys():
                    require(re.fullmatch(r"[1-9][0-9]{0,3}", row["quantity"]), "Check whole quantities in the CSV.")
                    yield Order(row["part_number"], int(row["quantity"]), key, int(n))


def retrieve(db, ids, query):
    words = [w for w in re.findall(r"\w+", query.lower()) if w not in
             {"a","an","are","is","the","where","what","how","at","do","i","to","of","and","when"}][:12]
    if not words:
        return []
    query = " OR ".join(f'"{w}"' for w in words)
    marks = ",".join("?" for _ in ids)
    return [dict(row) for row in db.execute(f"""select name,pos,body,src from chunks join sources on src=sources.id
             where chunks match ? and src in ({marks}) order by bm25(chunks) limit 3""", [query,*ids])]


def plan(objective, mode):
    require(mode in ("auto", "train") and 4 <= len(safe(objective).strip()) <= 500, "Describe the task in 4–500 characters.")
    q = objective.lower()
    if "part" in q and ("quantit" in q or "qty" in q) and "json" in q:
        return "Fine-tuned"
    require(mode == "auto" and not re.search(r"train|fine.tun|extract|classif|generat|summari|write|json", q),
            "This build trains only part number and quantity extraction into JSON. Rephrase the objective or use source search.")
    return "Retrieval only"
