"""Measure matched audition copies and independently transcribe original speech."""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sys
import subprocess
import unicodedata
from synthesize import command, inspect_audio, settings

def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold()
                   if not c.isspace() and not unicodedata.category(c).startswith(("P","Z")))

def cer(expected, actual):
    a,b=normalize(expected),normalize(actual)
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        next_row=[i]
        for j,y in enumerate(b,1):
            next_row.append(min(next_row[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=next_row
    return row[-1]/max(1,len(a))

def chinese_cer(expected, actual):
    from opencc import OpenCC
    converter=OpenCC("t2s")
    return cer(converter.convert(expected),converter.convert(actual))

def match_gain(lufs, peak, target=-20):
    lufs,peak=float(lufs),float(peak)
    if not all(map(math.isfinite,(lufs,peak))):
        raise ValueError("Non-finite audio metrics")
    return min(target-lufs,-1-peak)

def loudness_ok(metrics):
    return abs(float(metrics["integrated_lufs"])+20)<=0.5 and float(metrics["true_peak_dbtp"])<=-1

def match_audio(path, wav, item):
    # Preserve the original. Use transparent gain where it can meet both gates.
    gain=match_gain(item["integrated_lufs"],item["true_peak_dbtp"])
    command(["ffmpeg","-y","-v","error","-i",str(path),"-af",f"volume={gain:.3f}dB","-c:a","pcm_s16le",str(wav)])
    metrics=inspect_audio(wav)
    if loudness_ok(metrics):
        return metrics, {"method":"linear","gain_db":gain}
    # A peak-limited input needs dynamic normalization, not more global gain.
    filt="loudnorm=I=-20:TP=-1.2:LRA=7"
    stats=command(["ffmpeg","-hide_banner","-i",str(path),"-af",filt+":print_format=json","-f","null","-"]).stderr
    measured=json.loads(re.search(r'\{\s*"input_i".*?\}',stats,re.S).group())
    fields={"measured_I":"input_i","measured_TP":"input_tp","measured_LRA":"input_lra","measured_thresh":"input_thresh","offset":"target_offset"}
    for key in fields.values():
        if not math.isfinite(float(measured[key])):
            raise ValueError("Non-finite loudness measurement")
    filt+=":"+":".join(k+"="+measured[v] for k,v in fields.items())+":linear=false"
    command(["ffmpeg","-y","-v","error","-i",str(path),"-af",filt,"-ar",str(item["sample_rate"]),"-c:a","pcm_s16le",str(wav)])
    return inspect_audio(wav), {"method":"dynamic_two_pass","target_lufs":-20,"target_dbtp":-1.2}

def save(path, result):
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--asr",action="store_true")
    args=p.parse_args()
    out=Path("output")
    source=json.loads((out/"report.json").read_text(encoding="utf-8"))
    target=out/("asr.json" if args.asr else "audition.json")
    result={"status":"failed","items":[]}
    try:
        if args.asr:
            from faster_whisper import WhisperModel
            expected=settings(os.environ)["text"]
            if hashlib.sha256(expected.encode()).hexdigest()!=source["text_sha256"]:
                raise ValueError("Source text hash mismatch")
            model=WhisperModel("base",device="cpu",compute_type="int8",cpu_threads=2)
            result.update(model="faster-whisper/base",normalization="OpenCC t2s, NFKC, ignore punctuation and whitespace",threshold=0.05,manual_checks=["naturalness","pronunciation","semantic_delivery"])
        for item in source["items"]:
            if item["status"]!="passed":
                result["items"].append({"voice":item["voice"],"status":"blocked","reason":"synthesis failed"})
                continue
            path=out/item["file"]
            record={"voice":item["voice"],"status":"failed"}
            try:
                if hashlib.sha256(path.read_bytes()).hexdigest()!=item["sha256"]:
                    raise ValueError("Source audio hash mismatch")
                if args.asr:
                    import numpy as np
                    raw=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar","16000","-f","f32le","-"],check=True,capture_output=True,timeout=90).stdout
                    wave=np.frombuffer(raw,dtype="<f4").copy()
                    if not wave.size or not np.isfinite(wave).all():
                        raise ValueError("Invalid decoded speech")
                    segments,info=model.transcribe(wave,language="zh",beam_size=5,condition_on_previous_text=False)
                    transcript="".join(s.text for s in segments)
                    from opencc import OpenCC
                    normalized=OpenCC("t2s").convert(transcript)
                    error=chinese_cer(expected,transcript)
                    record.update(transcript=transcript,normalized_transcript=normalized,raw_cer=cer(expected,transcript),cer=error,manual_review_required=error>0,status="passed" if error<=0.05 else "review")
                else:
                    wav=out/(path.stem+"-matched.wav")
                    metrics,method=match_audio(path,wav,item)
                    record.update(metrics,**method,file=wav.name,status="passed" if loudness_ok(metrics) else "review")
            except Exception as exc:
                record["error"]=type(exc).__name__+": "+str(exc)[:200]
            result["items"].append(record)
            save(target,result)
            print(record["voice"],record["status"],flush=True)
        result["status"]="passed" if result["items"] and all(x["status"]=="passed" for x in result["items"]) else "review"
    except Exception as exc:
        result["error"]=type(exc).__name__+": "+str(exc)[:200]
    finally:
        save(target,result)
    return 0 if result["status"]=="passed" else 1

if __name__=="__main__":
    sys.exit(main())
