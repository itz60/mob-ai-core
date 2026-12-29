"""Offline review of behind-the-scenes creative opportunities, never outreach."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import ipaddress
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

WEIGHTS = dict(credibility=20, fit=25, pay=20, network=10, clarity=10)
FLAGS = {"upfront_fee", "fake_engagement", "suspicious_link", "uncertain_identity", "rights_unconfirmed"}
KINDS = {"paid", "exposure", "collaboration", "unknown"}
BEHIND_SCENES = {"radio", "playlist", "sync", "licensing", "beat_production",
                 "remote_collaboration", "artwork_commission", "creative_freelance"}
LIVE_APPEARANCE = re.compile(
    r"\b(?:live\s+(?:gigs?|performances?|sets?|shows?|showcases?)|"
    r"on[- ]stage|perform\s+(?:live|on stage)|in[- ]person\s+(?:sets?|performances?|auditions?)|"
    r"stage\s+(?:bookings?|performances?|appearances?))\b", re.I
)
TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid"}
MAX_BYTES = 1_048_576
MAX_ROWS = 500
HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def canonical_url(value: str) -> str:
    """Return a deduplication key, not a safety or ownership verification."""
    if not isinstance(value, str) or not value or len(value) > 1500 or re.search(r"[\x00-\x20\x7f\\]", value):
        raise ValueError("invalid source URL")
    try:
        u = urlsplit(value)
        if u.scheme != "https" or not u.hostname or u.username is not None or u.port not in (None, 443):
            raise ValueError
        host = u.hostname.rstrip(".").encode("idna").decode("ascii").lower()
        labels = host.split(".")
        if len(host) > 253 or len(labels) < 2 or any(not HOST_LABEL.fullmatch(label) for label in labels):
            raise ValueError
        if labels[-1] in {"local", "localhost", "internal", "lan", "home"} or labels[-1].isdigit():
            raise ValueError
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError
        q = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True, max_num_fields=50)
             if not k.lower().startswith("utm_") and k.lower() not in TRACKING]
        return urlunsplit(("https", host, u.path or "/", urlencode(q), ""))
    except (ValueError, UnicodeError):
        raise ValueError("source must be a public-looking hostname in an HTTPS URL without credentials") from None


def _text(row, key, limit=1000):
    value = row.get(key)
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit or len(value) > limit:
        raise ValueError(f"invalid {key}")
    return value.strip()


def _run(rows, as_of):
    if type(as_of) is not dt.date:
        raise ValueError("as_of must be a date")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("input must be a JSON list of 0–500 leads")
    chosen = {}
    withheld = set()
    withheld_rows = 0
    for n, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict):
                raise ValueError("lead must be an object")
            url = canonical_url(row.get("source"))
            title, evidence, category = (_text(row, k) for k in ("title", "evidence", "category"))
            category = category.lower()
            # A missing or unknown appearance requirement is not permission to include it.
            if (category not in BEHIND_SCENES
                    or row.get("requires_live_appearance") is not False
                    or LIVE_APPEARANCE.search(title + " " + evidence)):
                withheld.add(url)
                withheld_rows += 1
                continue
            kind = row.get("kind")
            if not isinstance(kind, str) or kind not in KINDS:
                raise ValueError("invalid compensation kind")
            advertised = row.get("advertised_compensation")
            if advertised is not None:
                advertised = _text(row, "advertised_compensation", 200)
            ratings = row.get("ratings")
            if (not isinstance(ratings, dict) or set(ratings) != set(WEIGHTS)
                    or any(type(ratings[k]) is not int or not 0 <= ratings[k] <= WEIGHTS[k] for k in WEIGHTS)):
                raise ValueError("ratings outside rubric")
            if (kind != "paid" or not advertised) and ratings["pay"]:
                raise ValueError("pay points require explicitly advertised compensation")
            raw_flags = row.get("flags", [])
            if not isinstance(raw_flags, list) or len(raw_flags) > len(FLAGS) or any(
                not isinstance(flag, str) or flag not in FLAGS for flag in raw_flags
            ):
                raise ValueError("invalid review flag")
            flags = set(raw_flags)
            posted = row.get("posted")
            if posted is None:
                age = None
            else:
                if not isinstance(posted, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", posted):
                    raise ValueError("invalid posted date")
                try:
                    age = (as_of - dt.date.fromisoformat(posted)).days
                except ValueError:
                    raise ValueError("invalid posted date") from None
                if age < 0:
                    raise ValueError("future post date")
            recency = 0 if age is None else 15 if age <= 7 else 10 if age <= 14 else 5 if age <= 30 else 0
            lead = dict(id=hashlib.sha256(url.encode()).hexdigest()[:16], source=url, title=title,
                        category=category, kind=kind, advertised_compensation=advertised, posted=posted,
                        evidence=evidence, score=sum(ratings.values()) + recency,
                        score_breakdown={**ratings, "recency": recency}, flags=flags, duplicate_count=0)
            if url in chosen:
                old = chosen[url]
                old["duplicate_count"] += 1
                old["flags"].update(flags)
                if (old["kind"], old["advertised_compensation"]) != (kind, advertised):
                    old["flags"].add("conflicting_compensation")
                if old["category"] != category:
                    old["flags"].add("conflicting_category")
                # Keep the lowest reviewer score for duplicates, including its breakdown.
                if lead["score"] < old["score"]:
                    old["score"] = lead["score"]
                    old["score_breakdown"] = lead["score_breakdown"]
            else:
                chosen[url] = lead
        except ValueError as exc:
            raise ValueError(f"row {n}: {exc}") from None
    removed_by_duplicate = sum(url in chosen for url in withheld)
    for url in withheld:
        chosen.pop(url, None)
    for lead in chosen.values():
        lead["flags"] = sorted(lead["flags"])
        lead["decision"] = "hold_for_review" if lead["flags"] else "owner_review"
    ranked = sorted(chosen.values(), key=lambda lead: (lead["decision"] != "owner_review", -lead["score"], lead["id"]))
    return ranked, {
        "input_rows": len(rows),
        "withheld_rows": withheld_rows,
        "withheld_unique_sources": len(withheld),
        "eligible_sources_removed_by_conflicting_scope": removed_by_duplicate,
        "reviewable_unique_sources": len(ranked),
    }


def triage(rows, as_of):
    """Compatibility API: return ranked leads only."""
    return _run(rows, as_of)[0]


def review(rows, as_of):
    """Return the review-only report and scope counts."""
    leads, summary = _run(rows, as_of)
    return {"as_of": as_of.isoformat(), "sandbox_only": True,
            "review_only": True, "summary": summary, "leads": leads}


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(_literal):
    raise ValueError("invalid JSON numeric constant")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("intake", type=Path, help="local JSON input; never a URL")
    parser.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    args = parser.parse_args(argv)
    try:
        with args.intake.open("rb") as f:
            data = f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("input exceeds one MiB")
        try:
            rows = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_reject_duplicate_keys,
                              parse_constant=_reject_constant)
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            raise ValueError("invalid UTF-8 JSON input") from None
        print(json.dumps(review(rows, args.as_of), ensure_ascii=True, indent=2))
    except OSError:
        print("intake rejected: could not read local input", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"intake rejected: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
