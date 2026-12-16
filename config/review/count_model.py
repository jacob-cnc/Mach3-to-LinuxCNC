"""Print a standalone quantized variant of loop-sim.hal for a disposable guest."""
from pathlib import Path

base = Path(__file__).with_name("loop-sim.hal").read_text()
model, tests = base.split("setp pid.x.command", 1)
model = model.replace("loadrt millguard", "loadrt millguard\nloadrt simcount names=q-x,q-y,q-z")
for a in "xyz":
    route = f"net {a}-measured scale-{a}.out"
    if model.count(route) != 1:
        raise ValueError(f"unexpected feedback route for {a}")
    model = model.replace(route, f"addf q-{a} model-thread\n"
                          f"net {a}-travel scale-{a}.out => q-{a}.position\n"
                          f"net {a}-measured q-{a}.measured")
print(model.rstrip())


def set_counts(pin, counts):
    print(f"setp {pin} {counts / 5080:.15f}")


def check(phase):
    print(f"loadusr -w python3 observe_counts.py {phase}")


for axis, value in zip("xyz", (101.25, -85.5, 62.75)):
    set_counts(f"pid.{axis}.command", value)
check("unfiltered")
for axis in "xyz":
    set_counts(f"pid.{axis}.deadband", 0.51)
check("settled")
for axis, shift in zip("xyz", (8, -6, 4)):
    set_counts(f"scale-{axis}.in1", shift)
check("corrected")
for axis, value in zip("xyz", (-101.25, 85.5, -62.75)):
    set_counts(f"pid.{axis}.command", value)
check("reversed")
print("stop")
