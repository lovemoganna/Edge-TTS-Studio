"""Consume a single immutable, create-only public task from an owner push."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

def parse_request(raw, request_id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{7,79}", request_id):
        raise ValueError("invalid task id")
    data=json.loads(raw)
    if not isinstance(data,dict) or set(data)!={"schema","id","text","voice","rate","pitch","volume"}:
        raise ValueError("invalid task schema")
    if data["schema"]!=1 or data["id"]!=request_id:
        raise ValueError("task identity mismatch")
    text=data["text"]
    if not isinstance(text,str) or not text or text!=text.strip() or len(text)>5000 or "\0" in text:
        raise ValueError("invalid text")
    if not isinstance(data["voice"],str) or not re.fullmatch(r"(?:all-female|zh-CN-[A-Za-z0-9-]{1,80})",data["voice"]):
        raise ValueError("invalid voice")
    for field,unit,bound in (("rate","%",50),("pitch","Hz",30),("volume","%",50)):
        value=data[field]
        if not isinstance(value,str) or not re.fullmatch(r"[+-][0-9]{1,2}"+unit,value) or abs(int(value[:-len(unit)]))>bound:
            raise ValueError("invalid "+field)
    return data

def added_request(event):
    if event.get("forced") or event.get("deleted") or event.get("ref")!="refs/heads/main":
        raise ValueError("unexpected push")
    if event.get("sender",{}).get("id")!=31183446:
        raise ValueError("not owner")
    before,after=event.get("before"),event.get("after")
    if not all(isinstance(x,str) and re.fullmatch(r"[a-f0-9]{40}",x) for x in (before,after)):
        raise ValueError("invalid commit")
    changes=subprocess.run(["git","diff","--name-status","--no-renames",before,after],check=True,capture_output=True,text=True,timeout=30).stdout.splitlines()
    if len(changes)!=1:
        raise ValueError("expected exactly one new task file")
    match=re.fullmatch(r"A\trequests/([a-z0-9][a-z0-9-]{7,79})\.json",changes[0])
    if not match:
        raise ValueError("only new task files accepted")
    return match.group(1),after

def main():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    task_id,commit=added_request(event)
    if commit!=os.environ["GITHUB_SHA"]:
        raise ValueError("event SHA mismatch")
    raw=Path("requests",task_id+".json").read_bytes()
    task=parse_request(raw,task_id)
    out=Path("output");out.mkdir(exist_ok=True)
    receipt={"id":task_id,"commit":commit,"request_sha256":hashlib.sha256(raw).hexdigest(),"text_sha256":hashlib.sha256(task["text"].encode()).hexdigest(),"voice":task["voice"],"rate":task["rate"],"pitch":task["pitch"],"volume":task["volume"]}
    (out/"request.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding="utf-8")
    env={**os.environ,**{"TTS_"+k.upper():task[k] for k in ("text","voice","rate","pitch","volume")}}
    subprocess.run([sys.executable,"scripts/synthesize.py"],env=env,check=True)
    # Both checks consume the original; a loudness review must not suppress ASR.
    codes=[subprocess.run([sys.executable,"scripts/quality.py",*args],env=env,check=False).returncode
           for args in ([],["--asr"])]
    if any(codes):
        raise SystemExit(1)
if __name__=="__main__":
    main()
