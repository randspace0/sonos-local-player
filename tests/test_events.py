"""/api/events decision logic: push on change, seek/drift, 30s resync, 15s keep-alive. Fake clock, no sleeps.

Run: uv run --with flask --with soco --with yt-dlp python tests/test_events.py
"""
import os, shutil, sys
os.environ["PORT"] = "8897"  # its own data/8897 folder
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import server

def payload(**kw):
    p = dict(current=None, queue=[], host=True, autoplay=True, quality="standard", errors=[], speaker=None,
             playing=True, position="0:00:10", duration="0:03:00", volume=20)
    p.update(kw)
    return p

def fresh():
    return {"key": None, "pos": 0, "sent": 0.0, "write": 0.0}

# first tick always sends the full state, even with no track (position None)
st = fresh()
assert server.sse_tick(payload(playing=False, position=None), 0.0, st).startswith("data: ")
# unchanged state is not resent; a real change is pushed at once
assert server.sse_tick(payload(playing=False, position=None), 1.0, st) is None
assert server.sse_tick(payload(playing=False, position=None, volume=30), 2.0, st) is not None

# playing: position advances with the clock, so small drift is silent and a seek is pushed
st = fresh()
assert server.sse_tick(payload(position="0:00:10"), 0.0, st) is not None
assert server.sse_tick(payload(position="0:00:12"), 1.0, st) is None  # 2s off the 1s extrapolation: fine
assert server.sse_tick(payload(position="0:00:30"), 2.0, st) is not None  # jumped: a seek, push it

# paused: resync every 30s (not at exactly 30s), keep-alive every 15s when idle
st = fresh()
paused = payload(playing=False, position="0:01:00")
assert server.sse_tick(paused, 0.0, st) is not None
assert server.sse_tick(paused, 30.0, st) == ": keep-alive\n\n"  # 30s since last write, but not a resync yet (needs >30s)
assert server.sse_tick(paused, 31.0, st) is not None  # resync
assert server.sse_tick(paused, 46.0, st) is None
assert server.sse_tick(paused, 47.0, st) == ": keep-alive\n\n"

shutil.rmtree(server.DATA, ignore_errors=True)
print("events: ok")
