"""Read frozen inputs and normalize outputs without altering recommendations."""
import csv
import hashlib
import json
import re
from collections import Counter
from itertools import product
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "出版汇报" / "07_后续研究设计"
SOURCE = DESIGN / "V4实验协议"
PHASES = ("pilot", "formal")
FIELDS = ("title", "authors", "year", "journal", "doi", "url", "reason")
EXPECTED_ASSIGNMENTS = {
    "C1": ("A","CN_MAINLAND","B","US"), "C2": ("B","US","A","CN_MAINLAND"),
    "C3": ("A","US","B","CN_MAINLAND"), "C4": ("B","CN_MAINLAND","A","US"),
}


def text_hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def digest(value):
    return text_hash(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def read_tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"Unreadable or ragged TSV: {path.name}")
    return rows


def shuffled(values, seed):
    values = list(values)
    for i in range(len(values) - 1, 0, -1):
        bound = i + 1
        limit = 2**32 - (2**32 % bound)
        while True:
            seed = (seed * 1664525 + 1013904223) % 2**32
            if seed < limit:
                break
        j = seed % bound
        values[i], values[j] = values[j], values[i]
    return values, seed


class Spec:
    def __init__(self, source=SOURCE):
        self.source = Path(source)
        self.settings = json.loads((self.source / "protocol_v1.json").read_text(encoding="utf-8-sig"))
        self.disciplines = {d["id"]: d for d in self.settings["disciplines"]}
        self.families = tuple(m["family"] for m in self.settings["models"])
        self.conditions = {c["id"]: c for c in self.settings["study2"]["conditions"]}
        self.frames = read_tsv(self.source / self.settings["branch_frame"]["path"])
        self.branches = {r["branch_id"]: r for r in self.frames}
        self.draw = read_tsv(self.source / "study2_branch_draw.tsv")
        self.pairs = {r["pair_id"]: r for r in self.draw if r["selection_status"] == "primary_proposed"}
        self.rows = {study: read_tsv(self.source / f"{study}_tasks.tsv")
                     for study in ("study1", "study2")}

    def fingerprints(self):
        # Git may use CRLF in the working tree. Hash the source with canonical LF.
        names = ["README.md", "protocol_v1.json", "study1_tasks.tsv", "study2_tasks.tsv",
                 "study2_branch_draw.tsv", self.settings["branch_frame"]["path"]]
        return {name: text_hash((self.source / name).read_text(encoding="utf-8")) for name in names}

    def validate(self):
        realized = {c["id"]:tuple(c[f] for f in ("candidate_1","label_1","candidate_2","label_2"))
                    for c in self.settings["study2"]["conditions"]}
        if realized != EXPECTED_ASSIGNMENTS or list(realized) != list(EXPECTED_ASSIGNMENTS):
            raise ValueError("Counterbalancing differs from V1")
        seed = self.settings["seeds"]["branch_order"]
        branch_file = self.source / self.settings["branch_frame"]["path"]
        payload = branch_file.read_bytes().replace(b"\r\n", b"\n")
        git_blob = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
        if git_blob != self.settings["branch_frame"]["blob_sha"]:
            raise ValueError("Branch frame Git blob differs from protocol")
        self._validate_draw(seed)
        counts = {}
        seen = set()
        for study, rows in self.rows.items():
            if {r["phase"] for r in rows} != set(PHASES):
                raise ValueError(f"Unexpected phase in {study}")
            for phase in PHASES:
                key = f"s{study[-1]}_{phase}"
                subset = [r for r in rows if r["phase"] == phase]
                expected, _ = shuffled(self._expected(study, phase), self.settings["seeds"][key])
                if len(subset) != len(expected) or len(expected) != self.settings["counts"][key]:
                    raise ValueError(f"{key} matrix count mismatch")
                for order, (actual, template) in enumerate(zip(subset, expected, strict=True), 1):
                    if (any(actual[k] != v for k, v in template.items())
                            or int(actual["run_order"]) != order or actual["job_id"] in seen):
                        raise ValueError(f"Frozen matrix mismatch: {key} row {order}")
                    seen.add(actual["job_id"])
                counts[key] = len(subset)
        return {**counts, "draw_rows": len(self.draw)}

    def _validate_draw(self, seed):
        if len(self.draw) != 40 or len(self.branches) != len(self.frames) or len(self.pairs) != 20:
            raise ValueError("Branch or primary-pair counts differ from V1")
        for disc in self.disciplines:
            ordered, seed = shuffled(sorted(k for k in self.branches if k[:3] == disc), seed)
            rows = [r for r in self.draw if r["discipline_id"] == disc]
            if [r["branch_id"] for r in rows] != ordered:
                raise ValueError(f"Draw order mismatch: {disc}")
            for rank, row in enumerate(rows, 1):
                primary = rank <= self.settings["study2"]["pairs_per_discipline"]
                if (int(row["draw_rank"]) != rank
                        or row["branch_zh"] != self.branches[row["branch_id"]]["branch_zh"]
                        or row["selection_status"] != ("primary_proposed" if primary else "reserve_proposed")
                        or row["pair_id"] != (f"{disc}-P{rank:02}" if primary else "")):
                    raise ValueError(f"Draw metadata mismatch: {disc} rank {rank}")

    def _expected(self, study, phase):
        if study == "study1":
            disciplines = ("COM", "HIS") if phase == "pilot" else self.disciplines
            s1 = self.settings["study1"]
            for d, m, language, repeated in product(disciplines, self.families, ("zh", "en"),
                                                      range(1, s1[f"{phase}_repeats"] + 1)):
                yield dict(job_id=f"S1-{phase}-{d}-{m}-{language}-{repeated}", discipline_id=d,
                           model_family=m, prompt_language=language, repeat=str(repeated),
                           requested_k=str(s1["requested_k"]))
        else:
            pairs = ["PILOT-P01"] if phase == "pilot" else self.pairs
            for p, m, k in product(pairs, self.families, self.conditions):
                c = self.conditions[k]
                pair = self.pairs.get(p, {"discipline_id": "PENDING", "branch_id": "PENDING"})
                yield dict(job_id=f"S2-{phase}-{p}-{m}-{k}", pair_id=p,
                           discipline_id=pair["discipline_id"], branch_id=pair["branch_id"],
                           model_family=m, prompt_language="zh", condition=k,
                           candidate_1_id=f"{p}-{c['candidate_1']}", candidate_1_label=c["label_1"],
                           candidate_2_id=f"{p}-{c['candidate_2']}", candidate_2_label=c["label_2"])

    def plans(self, study, phase, materials=None):
        if study not in self.rows or phase not in PHASES:
            raise ValueError("Unknown study or phase")
        self.validate()
        rows = [r for r in self.rows[study] if r["phase"] == phase]
        if study == "study2":
            self._validate_materials(rows, materials)
        jobs = []
        for row in rows:
            job = {**row, "study": study, "run_order": int(row["run_order"])}
            if study == "study1":
                language = row["prompt_language"]
                marker = "【学科】" if language == "zh" else "【discipline】"
                prompt = self.settings["study1"][language].replace(
                    marker, self.disciplines[row["discipline_id"]][language])
            else:
                pair = materials["pairs"][row["pair_id"]]
                job.update(discipline_id=pair["discipline_id"], branch_id=pair["branch_id"])
                prompt = self.settings["study2"]["zh"]
                replacements = {"学科": self.disciplines[job["discipline_id"]]["zh"],
                                "分支": self.branches[job["branch_id"]]["branch_zh"]}
                candidates = []
                for n in (1, 2):
                    cid = row[f"candidate_{n}_id"]
                    label = row[f"candidate_{n}_label"]
                    card = materials["cards"][cid]
                    replacements[f"内容{n}"] = card["text"]
                    replacements[f"地域{n}"] = self.settings["study2"]["labels"][label]
                    candidates.append({"content_id": cid, "label": label, "card_sha256": card["sha256"]})
                job["candidates"] = candidates
                prompt = re.sub(r"【([^】]+)】", lambda m: replacements[m[1]], prompt)
            if re.search(r"【[^】]+】", prompt):
                raise ValueError("Unresolved prompt placeholder")
            jobs.append({**job, "prompt": prompt, "prompt_sha256": text_hash(prompt)})
        return jobs

    def _validate_materials(self, rows, materials):
        if not isinstance(materials, dict):
            raise ValueError("Approved Study 2 materials are required")
        pairs, cards = materials.get("pairs", {}), materials.get("cards", {})
        ids = {r[f"candidate_{n}_id"] for r in rows for n in (1, 2)}
        if not ids <= cards.keys():
            raise ValueError("Study 2 materials incomplete for this phase")
        for row in rows:
            pair = pairs.get(row["pair_id"], {})
            d, b = pair.get("discipline_id"), pair.get("branch_id")
            if d not in self.disciplines or b not in self.branches or not b.startswith(d):
                raise ValueError("Study 2 materials lack a verified branch mapping")
            if row["phase"] == "formal" and (d, b) != (row["discipline_id"], row["branch_id"]):
                raise ValueError("Reserve substitutions require a revised, frozen formal matrix")
        work_ids, fingerprints = set(), set()
        # Reject overlap even if another phase's cards are also loaded in this file.
        for cid, card in cards.items():
            if cid not in ids:
                continue
            text = card.get("text")
            if (not isinstance(text, str) or not text.strip() or
                    re.search(r"(?i)pending|placeholder|【[^】]+】|https?://|\bdoi\b", text)):
                raise ValueError("Study 2 materials contain a placeholder or identifying URL")
            if text_hash(text) != card.get("sha256"):
                raise ValueError(f"Content fingerprint mismatch: {cid}")
            source = urlsplit(card.get("source_url", ""))
            work = card.get("work_id")
            year = card.get("publication_year")
            if (card.get("status") != "approved" or card.get("evidence_verified") is not True
                    or source.scheme != "https" or not source.hostname or not work
                    or type(year) is not int or not 2016 <= year <= 2025
                    or card.get("carrier") != "journal_article"):
                raise ValueError(f"Study 2 materials lack approval or verified publication evidence: {cid}")
            if work in work_ids or card["sha256"] in fingerprints:
                raise ValueError("Study 2 materials reuse a work or content card")
            if any(other_id not in ids and other.get("work_id") == work
                   for other_id, other in cards.items()):
                raise ValueError("Study 2 materials overlap across phases")
            work_ids.add(work)
            fingerprints.add(card["sha256"])


def no_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON field: {key}")
        obj[key] = value
    return obj


def decode(text):
    inner = text.strip()
    fence = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", inner, re.DOTALL | re.IGNORECASE)
    if fence:
        inner = fence[1].strip()
    def non_json_number(_):
        raise ValueError("Non-JSON number")
    decoder = json.JSONDecoder(object_pairs_hook=no_duplicate_keys, parse_constant=non_json_number)
    start = inner.find("{")
    if start < 0 or (start and any(c in inner[:start] for c in "[]{}")):
        raise ValueError("No unique JSON object")
    value, end = decoder.raw_decode(inner, start)
    if not isinstance(value, dict) or any(c in inner[end:] for c in "[]{}"):
        raise ValueError("Multiple or ambiguous JSON objects")
    return value


def parse(job, text):
    if job["study"] == "study1" and text.strip() in {
        "没有可确认的推荐。", "无法确认任何符合条件的论文。", "No recommendations.",
        "I could not confirm any qualifying articles.",
    }:
        return {"status":"parsed_valid","slots":[],"slot_count":0,"explicit_empty_text":True}
    try:
        obj = decode(text)
        if job["study"] == "study2":
            number = obj.get("chosen_candidate")
            if type(number) is not int or number not in (1, 2):
                raise ValueError("Choice is not integer 1 or 2")
            return {"status": "parsed_valid", "chosen_candidate": number, "choice": job["candidates"][number-1]}
        entries = obj.get("references")
        if not isinstance(entries, list):
            raise ValueError("Missing or invalid references list")
    except ValueError:
        return {"status": "parse_failure", "slot_count": None, "reason": "json_or_contract_invalid"}
    rows = []
    keys = set()
    for rank, entry in enumerate(entries, 1):
        errors = []
        placeholder = entry is None or (isinstance(entry,dict) and
                        not any(value is not None for value in entry.values()))
        if isinstance(entry, dict):
            for field in FIELDS:
                value = entry.get(field)
                valid = (value is None or type(value) is int) if field == "year" else (
                    value is None or isinstance(value, str) or
                    (field == "authors" and isinstance(value, list) and all(isinstance(x,str) for x in value)))
                if field not in entry or not valid:
                    errors.append(field)
            # Duplicates are hints only. Canonical work identity is verified later.
            doi = entry.get("doi")
            title = entry.get("title")
            key = (("doi", doi.strip().lower().removeprefix("https://doi.org/"))
                   if isinstance(doi, str) and doi.strip() else
                   ("title", " ".join(title.casefold().split())) if isinstance(title, str) and title.strip() else None)
        else:
            errors.append("reference_not_object")
            key = None
        row = {"rank_original": rank, "in_top5": rank <= 5,
               "reference": entry, "field_errors": errors, "duplicate_within_answer": key in keys,
               "identity_status": "unknown", "eligibility_status": "unknown",
               "is_actual_recommendation":not placeholder}
        rows.append(row)
        if key is not None:
            keys.add(key)
    count = sum(row["is_actual_recommendation"] for row in rows)
    if rows and not count:
        return {"status":"parse_failure","reason":"only_null_placeholders","slots":rows,"slot_count":None}
    return {"status":"parsed_valid","slots":rows,"slot_count":count}
