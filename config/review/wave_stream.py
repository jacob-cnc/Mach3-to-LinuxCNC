"""Synthetic samples for wave_model.py inside the disposable guest only."""
import subprocess
import time

import hal

observer = hal.component('wave-observer')
observer.ready()
frames = []
for tick in range(1200):
    direction = 0 if tick < 50 else 1 if tick < 800 else -1
    values = [direction * n for n in (101, -86, 63)]
    values.extend((8, -6, 4) if tick >= 450 else (0, 0, 0))
    frames.append(" ".join(str(n / 5080) for n in values) + " 1")
frames.append(frames[-1][:-1] + "0")
subprocess.run(["halstreamer"], input="\n".join(frames) + "\n", text=True, check=True)
subprocess.run(["halcmd", "setp", "streamer.0.enable", "1"], check=True)
time.sleep(2)
assert hal.get_value("millguard.permit") and not hal.get_value("millguard.fault")
assert not hal.get_value("sampler.0.overruns")
print("TRACE_BEGIN", flush=True)
subprocess.run(["halsampler", "-t", "-n", "1200"], check=True, timeout=60)
print("TRACE_END", flush=True)
