"""Read-only observation of the isolated, inhibited integration trial."""
from pathlib import Path
import subprocess
import sys


def observe(root, status, estop, get):
    expected = (root / "config/trial/trial.ini").resolve(strict=True)

    def check_session():
        status.poll()
        if (not status.ini_filename or Path(status.ini_filename).resolve() != expected
                or status.task_state != estop):
            raise ValueError("Expected the staged trial in E-stop")

    check_session()
    pins = ["millguard.qualified", "millguard.permit", "millguard.fault",
            "restart.ok-out", "spindle-run.and", "hm2_7i95.0.pwmgen.00.enable",
            "hm2_7i95.0.ssr.00.out-00"]
    for i, axis in enumerate("xyz"):
        pins.extend([f"permit-{axis}.and", f"pid.{axis}.enable",
                     f"hm2_7i95.0.stepgen.0{i}.enable", f"hm2_7i95.0.ssr.00.out-0{i+1}"])
        if float(get(f"millguard.bound-{i}")) != 0.25:
            raise ValueError(f"Unexpected synthetic bound on {axis}")
    for pin in pins:
        if get(pin).strip().upper() not in ("FALSE", "0"):
            raise ValueError(f"Expected false on {pin}")
    check_session()
    print(f"Observed {len(pins)} false bits and three synthetic bounds in E-stop")


if __name__ == "__main__":
    import linuxcnc

    def get(pin):
        return subprocess.check_output(["halcmd", "getp", pin], text=True, timeout=3)

    observe(Path(sys.argv[1]), linuxcnc.stat(), linuxcnc.STATE_ESTOP, get)
