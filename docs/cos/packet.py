# <!-- COS:stamp version=0.2.2 source=bordenet/chief-of-staff -->
"""Reserve a packet in a shared Git checkout and verify its acceptance record."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ACTIVE_REF = "refs/cos/active"
IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}")


def git(*args, data=None, check=True, text=True):
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        input=data,
        text=text,
        capture_output=True,
    )
    if check and result.returncode:
        raise ValueError(os.fsdecode(result.stderr).strip() or f"git {args[0]} failed")
    return result


def object_id(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref).stdout.strip()


def commit_id(ref):
    return object_id(f"{ref}^{{commit}}")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(data):
    result = json.loads(data, object_pairs_hook=unique_keys)
    require(isinstance(result, dict), "expected a JSON object")
    return result


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def identifier(value):
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def named_entries(values, kind):
    require(isinstance(values, dict), f"packet {kind} must be an object")
    for key, description in values.items():
        require(identifier(key) and nonempty(description), f"invalid packet {kind} entry: {key}")


def read_packet(path):
    data = path.read_bytes()
    packet = load_json(data)
    require(
        identifier(packet.get("id")),
        "packet id must use letters, digits, dots, underscores, or hyphens",
    )
    base = packet.get("base")
    require(nonempty(base) and commit_id(base) == base, "packet base must be a full commit ID")
    named_entries(packet.get("criteria"), "criteria")
    require(packet["criteria"], "packet needs at least one criterion")
    named_entries(packet.get("gates"), "gates")
    paths = packet.get("paths")
    require(isinstance(paths, list) and paths, "packet paths must be a nonempty array")
    for path_claim in paths:
        require(
            nonempty(path_claim)
            and "\0" not in path_claim
            and all(
                part not in {"", ".", "..", ".git"}
                for part in path_claim.removesuffix("/").split("/")
            ),
            f"invalid packet path: {path_claim}",
        )
    return packet, hashlib.sha256(data).hexdigest()


def active_oid():
    result = git("rev-parse", "--verify", "--quiet", ACTIVE_REF, check=False)
    if result.returncode == 1:
        return None
    require(result.returncode == 0, result.stderr.strip() or "cannot read the active claim")
    return result.stdout.strip()


def claim(args):
    packet, digest = read_packet(args.packet)
    require(nonempty(args.owner), "claim owner must identify the coordinator session")
    claim_record = json.dumps(
        {
            "packet": packet["id"],
            "packet_sha256": digest,
            "base": packet["base"],
            "owner": args.owner,
            "nonce": uuid4().hex,
        }
    )
    oid = git("hash-object", "-w", "--stdin", data=claim_record).stdout.strip()
    result = git("update-ref", "--no-deref", ACTIVE_REF, oid, "0" * len(oid), check=False)
    if result.returncode:
        current = active_oid()
        if current:
            raise ValueError(f"another packet already holds the claim {current}; run status")
        raise ValueError(f"cannot create claim; run status ({result.stderr.strip()})")
    print(oid)


def claim_record(oid):
    return load_json(git("cat-file", "blob", oid).stdout)


def status(_args):
    oid = active_oid()
    if oid is None:
        print("No active claim.")
        return
    print(json.dumps({"claim": oid, **claim_record(oid)}, indent=2))


def release(args):
    oid = active_oid()
    require(oid is not None and oid == args.claim, "active claim changed or is missing; run status")
    git("update-ref", "--no-deref", "-d", ACTIVE_REF, args.claim)
    print(f"Released {args.claim}.")


def exact_entries(record, key, expected):
    entries = record.get(key)
    require(isinstance(entries, dict), f"evidence {key} must be an object")
    require(entries.keys() == expected.keys(), f"evidence {key} must match the sealed packet IDs")
    return entries


def verify(args):
    packet, digest = read_packet(args.packet)
    if args.claim:
        require(active_oid() == args.claim, "active claim changed or is missing; run status")
        require(
            claim_record(args.claim).get("packet_sha256") == digest,
            "sealed packet differs from the active claim",
        )
    record = load_json(args.evidence.read_bytes())
    head = commit_id(args.head)
    require(record.get("packet") == packet["id"], "evidence packet ID differs")
    require(record.get("packet_sha256") == digest, "evidence packet digest differs")
    require(record.get("commit") == head, f"evidence must name the full candidate commit {head}")
    require(
        identifier(args.implementer)
        and identifier(args.reviewer)
        and args.implementer != args.reviewer,
        "implementer and reviewer must be distinct sessions",
    )
    require(record.get("implementer") == args.implementer, "implementer differs from dispatch")
    require(record.get("reviewer") == args.reviewer, "reviewer differs from dispatch")
    base = packet["base"]
    ancestor = git("merge-base", "--is-ancestor", base, head, check=False)
    require(
        ancestor.returncode == 0,
        ancestor.stderr.strip() or "candidate does not descend from the sealed base",
    )
    changed = git(
        "diff",
        "--no-ext-diff",
        "--name-only",
        "--no-renames",
        "--no-relative",
        "--ignore-submodules=none",
        "-z",
        base,
        head,
        "--",
        text=False,
    ).stdout
    for raw_path in changed.split(b"\0")[:-1]:
        path = os.fsdecode(raw_path)
        require(
            any(
                path.startswith(claim) if claim.endswith("/") else path == claim
                for claim in packet["paths"]
            ),
            f"path outside the sealed packet: {path}",
        )

    for key, result in exact_entries(record, "criteria", packet["criteria"]).items():
        require(
            isinstance(result, dict)
            and result.get("result") == "PASS"
            and nonempty(result.get("evidence")),
            f"criterion {key} needs PASS and an evidence reference",
        )
    for key, result in exact_entries(record, "gates", packet["gates"]).items():
        require(
            isinstance(result, dict)
            and result.get("command") == packet["gates"][key]
            and type(result.get("exit_code")) is int
            and result["exit_code"] == 0
            and nonempty(result.get("evidence")),
            f"gate {key} needs the sealed command, exit code 0, and an evidence reference",
        )
    print(f"Acceptance record verified for {packet['id']} at {head}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    reserve = commands.add_parser("claim", help="reserve the queue in this Git repository")
    reserve.add_argument("packet", type=Path)
    reserve.add_argument("--owner", required=True)
    reserve.set_defaults(run=claim)
    commands.add_parser("status", help="show the active claim").set_defaults(run=status)
    unlock = commands.add_parser("release", help="release a specific active claim")
    unlock.add_argument("claim")
    unlock.set_defaults(run=release)
    check = commands.add_parser("verify", help="check a QA record against a sealed packet")
    check.add_argument("packet", type=Path)
    check.add_argument("evidence", type=Path)
    check.add_argument("--head", default="HEAD")
    check.add_argument("--claim", help="match the packet to a specific active claim")
    check.add_argument("--implementer", required=True)
    check.add_argument("--reviewer", required=True)
    check.set_defaults(run=verify)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
