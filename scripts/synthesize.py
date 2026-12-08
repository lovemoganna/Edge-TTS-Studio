"""Generate and verify Chinese voice samples. All input is treated as data."""
import asyncio
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

SAMPLE = "真正的进步，不是把同一件事情做得越来越快，而是逐渐发现，哪些事情根本不需要再做。\n\n真正值得优化的，不只是执行速度，而是我们解决问题的方式。"

def settings(env):
    text = env.get("TTS_TEXT", "").strip() or SAMPLE
    if len(text) > 5000:
        raise ValueError("Text exceeds 5000 character application limit")
    voice = env.get("TTS_VOICE", "") or "all-female"
    if voice != "all-female" and not re.fullmatch(r"[A-Za-z0-9-]{1,100}", voice):
        raise ValueError("Invalid voice")
    result = {"text": text, "voice": voice}
    for field, unit, bound in (("rate", "%", 50), ("pitch", "Hz", 30), ("volume", "%", 50)):
        default = "-5%" if field == "rate" else "+0" + unit
        value = env.get("TTS_" + field.upper(), "") or default
        if not re.fullmatch(r"[+-][0-9]{1,2}" + unit, value) or abs(int(value[:-len(unit)])) > bound:
            raise ValueError("Invalid " + field)
        result[field] = value
    return result

def select_voices(voices, requested):
    names = {v["ShortName"] for v in voices if isinstance(v.get("ShortName"), str)}
    if requested == "all-female":
        return sorted({v["ShortName"] for v in voices if v.get("Locale") == "zh-CN" and v.get("Gender") == "Female" and v.get("ShortName") in names})
    if requested not in names:
        raise ValueError("Voice not in live catalog")
    return [requested]

def command(args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=90)

def inspect_audio(path):
    info = json.loads(command(["ffprobe","-v","error","-show_format","-show_streams","-of","json",str(path)]).stdout)
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    duration = float(info["format"]["duration"])
    if not math.isfinite(duration) or duration <= 0.1 or path.stat().st_size == 0:
        raise ValueError("Empty or invalid audio")
    decoded = command(["ffmpeg","-v","error","-xerror","-i",str(path),"-f","null","-"])
    stats = command(["ffmpeg","-hide_banner","-i",str(path),"-af","volumedetect","-f","null","-"]).stderr
    peak_match = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?) dB", stats)
    mean_match = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?) dB", stats)
    if not peak_match or float(peak_match.group(1)) < -50:
        raise ValueError("Silent audio or unavailable peak measurement")
    loud = command(["ffmpeg","-hide_banner","-i",str(path),"-af","loudnorm=print_format=json","-f","null","-"]).stderr
    match = re.search(r'\{\s*"input_i".*?\}', loud, re.S)
    metrics = json.loads(match.group()) if match else {}
    return {"duration_seconds":round(duration,3),"sample_rate":int(audio["sample_rate"]),"bytes":path.stat().st_size,"peak_dbfs":float(peak_match.group(1)),"mean_dbfs":float(mean_match.group(1)) if mean_match else None,"integrated_lufs":metrics.get("input_i"),"true_peak_dbtp":metrics.get("input_tp"),"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}

def write_report(out, report):
    (out / "report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    rows = []
    for item in report.get("items", []):
        name = html.escape(item["voice"])
        if item["status"] == "passed":
            filename = html.escape(item["file"],quote=True)
            rows.append(f'<section><h2>{name}</h2><audio controls preload="none" src="{filename}"></audio><p><a href="{filename}" download>下载 MP3</a></p></section>')
        else:
            rows.append(f'<section><h2>{name}</h2><p>合成或检测失败</p></section>')
    (out / "index.html").write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Edge TTS Studio</title><style>body{font:16px system-ui;max-width:720px;margin:32px auto;padding:0 16px;background:#f6f7fa;color:#172033}section{background:white;border:1px solid #ddd;padding:16px;margin:12px 0;border-radius:12px}audio{width:100%}h2{font-size:18px}a{color:#1456b8}</style><h1>中文女声试听</h1><p>同一文稿、同一参数。仅通过基础信号检测的音频可试听；自然度仍需人工验收。</p><p><a href="report.json">检测报告</a></p>'+''.join(rows)+'</html>',encoding="utf-8")

async def main():
    import edge_tts
    out = Path("output")
    out.mkdir(exist_ok=True)
    report = {"items": [], "status":"failed","unverified":["pronunciation","naturalness","semantic_delivery"]}
    try:
        cfg = settings(os.environ)
        report["settings"] = {k:v for k,v in cfg.items() if k != "text"}
        report["text_sha256"] = hashlib.sha256(cfg["text"].encode()).hexdigest()
        voices = await asyncio.wait_for(edge_tts.list_voices(), timeout=30)
        selected = select_voices(voices,cfg["voice"])
        report["selected_voices"] = selected
        if not selected:
            raise ValueError("No matching voices in live catalog")
        for voice in selected:
            path = out / (voice + ".mp3")
            item = {"voice":voice,"status":"failed"}
            try:
                if not re.fullmatch(r"[A-Za-z0-9-]{1,100}",voice):
                    raise ValueError("Invalid catalog voice name")
                await asyncio.wait_for(edge_tts.Communicate(cfg["text"],voice,rate=cfg["rate"],pitch=cfg["pitch"],volume=cfg["volume"]).save(str(path)),timeout=90)
                item.update(inspect_audio(path),file=path.name,status="passed")
            except Exception as exc:
                item["error"] = type(exc).__name__ + ": " + str(exc)[:250]
                if path.exists(): path.unlink()
            report["items"].append(item)
            write_report(out, report)
            print(voice, item["status"],flush=True)
        report["status"] = "passed" if all(i["status"] == "passed" for i in report["items"]) else "partial"
    except Exception as exc:
        report["error"] = type(exc).__name__ + ": " + str(exc)[:250]
    finally:
        write_report(out, report)
    return 0 if report["status"] == "passed" else 1

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
