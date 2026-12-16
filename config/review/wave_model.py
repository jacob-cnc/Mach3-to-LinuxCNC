"""Generate a disposable LinuxCNC HAL model only. No physical I/O."""
from pathlib import Path
import subprocess
import sys

base = subprocess.check_output([sys.executable, "-B", str(Path(__file__).with_name("count_model.py"))],
                               text=True).split("setp pid.x.command")[0]
print(base.rstrip())
print("loadrt streamer depth=2000 cfg=ffffffb")
print("loadrt sampler depth=2000 cfg=ffffffffffff")
print("setp streamer.0.enable 0")
print("net record-frame streamer.0.pin.6 => sampler.0.enable")
for i, a in enumerate("xyz"):
    print(f"setp pid.{a}.deadband {0.51 / 5080}")
    print(f"net {a}-target streamer.0.pin.{i} => pid.{a}.command")
    print(f"net {a}-bias streamer.0.pin.{i+3} => scale-{a}.in1")
    for j, signal in enumerate(("target", "measured", "pulse", "velocity")):
        print(f"net {a}-{signal} => sampler.0.pin.{4*i+j}")
print("addf streamer.0 model-thread 1")
print("addf sampler.0 model-thread")
print("loadusr -w python3 wave_stream.py")
print("stop")
