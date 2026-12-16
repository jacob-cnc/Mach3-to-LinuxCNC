"""Stage a driver-free, inhibited millguard integration trial. Never launch LinuxCNC."""
import argparse
from hashlib import sha256
from pathlib import Path
import re

# Reviewed GUI 6881a1f. Re-review inputs before accepting any changed startup files.
INPUTS = {
    "config/live/industry-mill-live.ini": "e5e883490fb43751e080e622ce1b9c9727fca078385be68fcde146d5b8dad293",
    "config/live/hm2-7i95t.hal": "f3623334f91895d3ee85a2a3b814e01c0c2bf4d10b8392654f6d1acd8e9034e6",
    "config/live/no-panel.hal": "3a59a04ae1d8e16ea013d19aa3ad519bfc4b398604fb2a1a2c4c0cd236d6441b",
    "config/live/tool.tbl": "9c74177cc6239c6cff10d00c86d202b3d662300bec3aae4b6821b76a5082a724",
    "config/sim/mill-panel-sim.hal": "dc5fc87e3239be5b9987ba76a8e7a2a19b54b141fe344c61c4e452de298cb2af",
    "config/sim/display.sh": "89eb269b6dd8b4d63a4c739a4f73b26256d7deabed4aa8c664452e075157c091",
    "tools/live_smoke/fake_hm2.py": "bfd32cfc668846535fddff063f70e565e423d4e9be8c9027bc7dea250409a37f",
}


def stage(gui, out):
    files = {}
    for name, digest in INPUTS.items():
        data = (gui / name).read_bytes().replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Unreviewed input {name}")
        files[Path(name).name] = data.decode()
    fragment = (Path(__file__).resolve().parents[1] / "config/review/millguard.hal.in").read_text()
    hal = files.pop("hm2-7i95t.hal")
    files["pins.txt"] = "\n".join(line for line in hal.splitlines()
                                  if line.startswith(("setp ", "net ")))
    hal = re.sub(r"^(loadrt hostmot2|addf hm2_7i95\.0\.(read|write)).*\n", "", hal, flags=re.M)
    hal = re.sub(r"^loadrt \[HM2\].*", "loadusr -Wn hm2_7i95.0 python3 fake_hm2.py pins.txt",
                 hal, flags=re.M)
    hal = hal.replace("addf estop-chain servo-thread", fragment + "\naddf estop-chain servo-thread")
    hal = hal.replace("# No permit writer.", "# Trial monitor unqualified.")
    if ("millguard.qualified" in hal or "loadrt hostmot2" in hal or "[HM2]DRIVER" in hal
            or hal.count("addf millguard servo-thread") != 1):
        raise ValueError("Unexpected monitor or driver binding")
    files["trial.hal"] = hal
    ini = files.pop("industry-mill-live.ini")
    ini = ini.replace("DISPLAY = dummy", "DISPLAY = ../sim/display.sh")
    ini = ini.replace("hm2-7i95t.hal", "trial.hal").replace("PROFILE = live", "PROFILE = guard-trial")
    ini = ini.replace("ENCODER_SCALE = TBD", "ENCODER_SCALE = 5080\nTRAVEL_DISCREPANCY = 0.25")
    ini = re.sub(r"^(P|I|D|FF1|DEADBAND|MAX_OUTPUT|MAX_ERROR) = TBD$", r"\1 = 0", ini, flags=re.M)
    files["trial.ini"] = ini
    out.mkdir(mode=0o700)
    (out / "home").mkdir(mode=0o700)
    for name, content in files.items():
        group = "sim" if name in ("display.sh", "mill-panel-sim.hal") else "trial"
        path = out / "config" / group / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
        if name == "display.sh":
            path.chmod(0o755)
    print("Staged inhibited trial only", out / "config/trial/trial.ini")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gui", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    stage(args.gui, args.out)
