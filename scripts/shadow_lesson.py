"""Create per-sentence English shadowing MP3 from an owner-created, public lesson request.

The browser supplies a single immutable JSON file under lessons/. GitHub Actions
uses its own GITHUB_TOKEN to publish a Release with MP3s and a manifest; no
browser token is included in the generated assets. This deliberately does not
modify the Chinese narration entrypoint.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REPO_OWNER_ID = 31183446
ID_RE = re.compile(r"lesson-[a-f0-9]{24}")
VOICE_RE = re.compile(r"en-(?:US|GB|AU)-[A-Za-z][A-Za-z0-9-]{0,79}Neural")
PERCENT_RE = re.compile(r"[+-](?:[0-9]|[1-4][0-9]|50)%")
PITCH_RE = re.compile(r"[+-](?:[0-9]|[12][0-9]|30)Hz")
MAX_SENTENCES = 40
MAX_CHARS = 4000


def sha(text: bytes) -> str:
    return hashlib.sha256(text).hexdigest()


def parse_request(raw: bytes, task_id: str) -> dict:
    if not ID_RE.fullmatch(task_id):
        raise ValueError("invalid lesson id")
    if len(raw) > 24_000:
        raise ValueError("request too large")
    payload = json.loads(raw)
    if not isinstance(payload, dict) or set(payload) != {"schema", "id", "sentences", "voice", "rate", "pitch", "volume"}:
        raise ValueError("invalid request fields")
    if type(payload["schema"]) is not int or payload["schema"] != 2 or payload["id"] != task_id:
        raise ValueError("request version or identity mismatch")
    items = payload["sentences"]
    if not isinstance(items, list) or not (1 <= len(items) <= MAX_SENTENCES):
        raise ValueError("expected 1-40 sentences")
    if not all(isinstance(s, str) and s and s.strip() == s and "\x00" not in s and "\n" not in s and len(s) <= 250 for s in items):
        raise ValueError("invalid sentence content")
    if sum(map(len, items)) > MAX_CHARS:
        raise ValueError("lesson exceeds 4000 characters")
    if not isinstance(payload["voice"], str) or not VOICE_RE.fullmatch(payload["voice"]):
        raise ValueError("expected supported English neural voice")
    if not isinstance(payload["rate"], str) or not PERCENT_RE.fullmatch(payload["rate"]):
        raise ValueError("invalid rate")
    if not isinstance(payload["pitch"], str) or not PITCH_RE.fullmatch(payload["pitch"]):
        raise ValueError("invalid pitch")
    if not isinstance(payload["volume"], str) or not PERCENT_RE.fullmatch(payload["volume"]):
        raise ValueError("invalid volume")
    return payload


def read_added_request(event: dict) -> tuple[str, str]:
    if event.get("forced") or event.get("deleted") or event.get("ref") != "refs/heads/main":
        raise ValueError("invalid push event")
    if event.get("sender", {}).get("id") != REPO_OWNER_ID:
        raise ValueError("only repository owner may trigger audio")
    before, after = event.get("before"), event.get("after")
    if not all(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) for value in (before, after)):
        raise ValueError("invalid commit references")
    diff = subprocess.run(
        ["git", "diff", "--name-status", "--no-renames", before, after],
        capture_output=True, text=True, check=True, timeout=30,
    ).stdout.splitlines()
    if len(diff) != 1:
        raise ValueError("push must contain exactly one new lesson")
    m = re.fullmatch(r"A\tlessons/(lesson-[a-f0-9]{24})\.json", diff[0])
    if not m:
        raise ValueError("only create-only lessons accepted")
    return m.group(1), after


def normal_words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", s.lower())


def word_error_rate(expected: str, actual: str) -> float:
    a, b = normal_words(expected), normal_words(actual)
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        curr = [i]
        for j, y in enumerate(b, 1):
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
        prev = curr
    return prev[-1] / max(1, len(a))


async def synthesize(payload: dict, task_id: str, commit: str, request_sha: str, output: Path) -> dict:
    import edge_tts
    from synthesize import inspect_audio

    output.mkdir(parents=True, exist_ok=True)
    selected_voice = payload["voice"]
    live = await asyncio.wait_for(edge_tts.list_voices(), timeout=30)
    if selected_voice not in {v.get("ShortName") for v in live if isinstance(v, dict)}:
        raise ValueError("voice not in current Edge voice catalog")

    manifest = {
        "schema": 2, "id": task_id, "commit": commit,
        "request_sha256": request_sha,
        "text_sha256": sha("\n".join(payload["sentences"]).encode("utf-8")),
        "voice": selected_voice,
        "rate": payload["rate"], "pitch": payload["pitch"], "volume": payload["volume"],
        "count": len(payload["sentences"]),
        "status": "audio_decoded; human_pronunciation_and_naturalness_review_pending",
        "items": [],
    }
    for index, sentence in enumerate(payload["sentences"], 1):
        filename = f"{index:03d}.mp3"
        file = output / filename
        await asyncio.wait_for(
            edge_tts.Communicate(
                sentence, selected_voice,
                rate=payload["rate"], pitch=payload["pitch"], volume=payload["volume"],
            ).save(str(file)), timeout=90,
        )
        check = inspect_audio(file)
        if check["duration_seconds"] <= 0 or not check["sha256"]:
            raise ValueError(f"invalid audio at sentence {index}")
        manifest["items"].append({
            "index": index, "file": filename,
            "text_sha256": sha(sentence.encode("utf-8")),
            "audio_sha256": check["sha256"],
            "duration_seconds": check["duration_seconds"],
            "bytes": check["bytes"],
        })
        print(f"synthesized {index}/{len(payload['sentences'])}", flush=True)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


async def main() -> None:
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    task_id, commit = read_added_request(event)
    if commit != os.environ["GITHUB_SHA"]:
        raise ValueError("push event and checkout SHA mismatch")
    path = Path("lessons") / (task_id + ".json")
    raw = path.read_bytes()
    payload = parse_request(raw, task_id)
    result = await synthesize(payload, task_id, commit, sha(raw), Path("output"))
    if len(result["items"]) != result["count"]:
        raise ValueError("incomplete lesson")
    Path(os.environ["GITHUB_OUTPUT"]).write_text(f"release_tag=shadow-{task_id}\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(f"Shadow lesson failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
