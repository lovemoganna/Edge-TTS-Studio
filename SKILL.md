---
name: voiceover-engineering
description: Generate and verify Mandarin narration through the Edge-TTS-Studio GitHub workflow for public text; deliver actual audio files, not code or success claims.
---

# Voiceover Engineering

## Scope
Use for public Mandarin narration requested in ChatGPT web. Do not submit confidential or personal text to this public repository. Edge TTS is an unofficial service; no guaranteed quota or availability. Never substitute eSpeak.

## Execution
1. Preserve the user's script. Default to all-female for auditions, otherwise use the explicitly chosen live voice. Default rate -5%, pitch +0Hz, volume +0%. If custom parameters are required use the manual workflow inputs; the Issue route uses defaults.
2. Check repository lovemoganna/Edge-TTS-Studio main and authenticated owner. Create exactly one Issue titled TTS: all-female or TTS: <voice ShortName>, body containing only the approved public script. Record returned issue number, creation time and main SHA. If submission is uncertain, recover the Issue before retrying; never blindly replay.
3. Read Actions runs for the pinned commit and issues event. Correlate the run with the submitted issue (run metadata or event evidence); if ambiguous stop rather than assigning a different run. Preserve run ID. GitHub Actions concurrency may cancel queued runs; do not assume every issue ran.
4. Retrieve jobs and artifact for that run. A successful synthesis step is not final quality acceptance. Download the ZIP using GitHub artifact tool; verify archive paths, MP3/WAV SHA-256, report text hash, selected voices and actual decode.
5. Read report.json, audition.json, asr.json. Preserve raw CER and normalized CER. Flag any nonzero CER for human review; CER > 5% fails initial screening. Signal checks and ASR are not listening. Never claim unperformed listening.
6. Deliver actual MP3 and/or matched WAV with confirmed paths or the exact artifact URL, per-voice status, and remaining checks. If run is pending or blocked, return exact run URL and observed status, not a fabricated file. Preserve completed artifacts.
7. On failure locate the precise stage; repair only that stage if authorized, independently retest, never weaken gates. Do not submit private scripts to GitHub. Do not claim this skill is installed merely because this file exists.

## Evidence
Initial verified synthesis: run 47972811187. ChatGPT Issue entry: issue 1 / run 47973412986 (synthesis and loudness passed, ASR failed). ASR decode fix: run 47973547994 produced real transcripts, but script mismatch caused false-positive CER. Latest validation must be checked independently.

## Create-only web request protocol

Preferred for the authorized web runner: create one immutable public request at requests/<stable-id>.json using the contents create API (no update). Schema 1: id, text, voice, rate, pitch, volume. Record commit SHA, then look up the matching push run and edge-tts-web-audio artifact; verify request.json hashes, ID and commit. Retry only by read-only reconciliation of the same path; no blind replay. Public Git history is permanent. Existing Issue and manual workflows remain compatible.
