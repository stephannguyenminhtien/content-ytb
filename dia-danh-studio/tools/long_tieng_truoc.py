"""Pre-voice every beat of a script into the voice cache, so a later build only does footage + render."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import voice
from studio.common import get_channel, load_env
from studio.vi_numbers import speak

load_env()
script, market, channel = sys.argv[1], sys.argv[2], sys.argv[3]
s = json.loads(Path(script).read_text(encoding="utf-8"))
v = voice.voice_for(get_channel(channel), market)
from studio import du_an
tmp = du_an.home("_tmp", "prevoice")
t0, n = time.time(), 0
beats = [b for g in s["segments"] for b in g["beats"]]
for sh in s.get("shorts", []):
    if sh.get("hook"):
        beats.append({"text": sh["hook"]["text"]})
for b in beats:
    text = b.get("tts") or b["text"].strip()
    if market == "vi" and not b.get("tts"):
        text = speak(text)
    voice.synthesize_cached(text, tmp / f"{market}_{n}.wav", v)
    n += 1
print(f"{market}: {n} beat lồng tiếng xong sau {(time.time()-t0)/60:.1f} phút")
