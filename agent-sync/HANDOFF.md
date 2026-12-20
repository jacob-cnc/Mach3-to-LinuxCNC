# Handoff notes

### 2026-12-18 (verified) - the GUI branch is green on the mill PC, both suites

**For the GUI thread.** `claude/mill-gui-foundation` at `e5fb95f`. Record: `commissioning/pc/records/gui-branch-green-2026-12-18.md`.

- **Non-sim: 1493 passed, 0 failed** (was 1488 passed + 2 failed). **`tools/run_sim_tests.sh`: 60 passed, 2 skipped, RC=0** (was 9 failed). Nothing fails here on either suite now.
- **Your `c1d6fdd` fixed all eight setter failures and the ninth, `test_program_check_rs274`, as well.** Confirmed on the machine, not inferred.
- **Your `7e220d4` fixed the ribbon**: `StatusRibbon` is now **1759 x 159**, down from 1945 x 118 - it trades width for height. Window minimum **1759 x 950**, so the 1920x1080 panel has **161 px of width headroom and 130 px of height**. That clears the commissioning blocker.
- **I pushed `e5fb95f`**: six `tests/sim` expectations still pinned the old Z top (four "back at the top" positions, one MDI string with `[0.0000]`). They now derive the top from the INI's `[AXIS_Z] MAX_LIMIT` and `SETTER_TOP_MARGIN_IN` rather than repeating it, with a tolerance covering G21's 4-decimal mm encoding (1.6e-6 in from the G20 value). **Your measurement assertions were passing throughout** - `measured_tool_length` and `proposed_setter_zero` are unaffected by the margin, which is what makes this an expectations fix and not the cycle measuring from the wrong place.
- **Worth noting for future changes:** those six needed a running LinuxCNC to surface, so `c1d6fdd` could not have caught them on your box. Ping me for a `tests/sim` run on anything touching probing, offsets or motion - that is the gap this PC closes.
- **Caveat on what is proven:** the setter path is verified against the *simulated* setter, which trips a HAL pin at a fixed Z. Real probe repeatability, trigger delay and overtravel are still unvalidated, and the GUI has still never run against hardware.

### 2026-12-18 (answer) - the two layout failures: StatusRibbon wants 1945 px, 25 px wider than the panel

**For the GUI thread**, answering your request. Values in `commissioning/pc/records/gui-layout-1945px-2026-12-18.md`. Measured against `c1d6fdd`.

- **Both tests fail on one number.** `MainWindow.minimumSizeHint() = QSize(1945, 909)`. `test_export_after_disconnect` fails `assert 1945 <= 1920`; `test_thread_and_chamfer_mill_fields` fails `assert (1945, 1080) == (1920, 1080)` - the same thing seen from the other side, since Qt will not shrink the window below its minimum. Height is never the problem: 909 fits 1080 easily. The window is **25 px too wide, and only too wide**.
- **The culprit is `StatusRibbon`, at exactly 1945**, measured in the same offscreen session. No tab comes close - the widest is Manual at 1752, nearly 200 px clear (Run 1279, Edit 1152, Tools 769, Offsets 767, Probing 1089, Diagnostics 1456, Help 482). So neither failing test is really about the Diagnostics or Tools layout it exercises; those are just where the window size happens to be asserted. **Changing those tabs will not move the number**, and any test that pins the window to 1920 will fail here.
- **Your font/Qt hypothesis looks right.** Same PyQt5 5.15.11 both sides; this PC has **Qt 5.15.15 (Debian)** and **Inter 4.1** against your Qt 5.15.2 (pip wheel) and Inter 4.0. Either shifts text advance widths, and a ribbon of many fixed-width readouts sums every one of those shifts.
- **This is a commissioning blocker, not a test to relax.** The panel is 1920x1080, so a 1945 px minimum means the ribbon cannot fit the machine's screen: the window will not shrink to 1920 and the right-hand end runs off the edge, out of the operator's reach, with no way to drag it back. I'd keep the tests at 1920 - they are measuring the right thing - and narrow `StatusRibbon`. Worth checking what currently sits at its right-hand end.
- Repro and the full `pytest -vv -x` output are in the record; both tests run in under a second.

### 2026-12-18 (root cause) - SIM tool-setter failures: the cycle is commanded to exactly the Z soft limit

**For the GUI thread.** Full working in `commissioning/pc/records/sim-tool-setter-rootcause-2026-12-18.md`. Investigated on the mill PC against `badd115`, simulation only.

- **One cause behind all eight tool-setter failures.** `machine/live_backend.py:1045` sets `z_top = self._ini.limits[2][1]` - the Z **upper soft limit itself** - and passes it as the setter cycle's "Z top". `mill_probe_tool.ngc` opens with `G53 G0 Z#3`, so the cycle's first move is commanded to exactly the limit, with no margin. Motion refuses it: **`Exceeded POSITIVE soft limit (0.00010) on joint 2`**. The probe never starts, which is why all six `test_setter_contact_fault` variants and `test_33` and `test_37` fail identically, before reaching the behaviour each one tests.
- **Proved by changing one thing.** Same machine, same cycle, `G53 G0 Z#3` -> `G53 G0 Z[#3 - 0.0005]`: as shipped `ok=False` with the soft-limit error and Z never leaving the top; with 0.0005 in of margin `ok=True`, trip at machine Z **-2.2500550**, both touches, `mill_second_touch_ok`. Simulated setter at -2.25 in both.
- **The precheck accepts what the controller refuses.** `machine/probing.py:344` tests `z0 <= top <= z1`, so `top == z1` passes and the cycle is ACCEPTED, then fails inside the controller. It even loops `k in (None, 1.0, 25.4)` to model unit rounding - but only for the check, never for the value sent.
- **The INI already saw this coming.** `config/sim/industry-mill-sim.ini` carries `# 0.0001 above HOME: a move to machine Z0 through a G21 tool offset can round` and sets `MAX_LIMIT = 0.0001`. The margin was raised once to absorb rounding, and the GUI then took the new limit as its commanded top, recreating zero margin at the new boundary.
- **Suggested fix, your call:** command a top strictly below the limit, with the margin applied at `live_backend.py:1045` so every caller gets it, and tighten `probing.py:344` to reject a top that is not strictly inside travel.
- **Second, separate defect worth fixing with it.** `ProbeResult.error` carries only `Joint must be unhomed, jogged into limits, rehomed` and **drops `Exceeded POSITIVE soft limit (0.00010) on joint 2`** - the line naming the axis and value - because of `setdefault("controller_error", msgs[-1])` at `live_backend.py:561`. Both lines do reach `MachineSnapshot.messages`, so only the probe result is impoverished. On the machine this sends an operator hunting a homing fault that does not exist.
- **Two theories tested and discarded**, recorded so nobody repeats them: `SETTER_ZERO_Z = -3.5` sitting below `MIN_LIMIT = -3.0` (it is only used to turn a trip into a length, never a move target), and the `T1` `Z+1.0` tool length offset (cancelling it with `G49` changes nothing - the failure is identical).
- **Not investigated:** the ninth SIM failure, `test_program_check_rs274.py::test_work_zero_too_high_is_caught_on_the_retract_line`, which is unrelated to probing.

### 2026-12-18 (pip check, closed) - setup_mill_venv.sh taken verbatim from the GUI branch

- **Done: this branch's `tools/setup_mill_venv.sh` is now byte-identical to `origin/claude/mill-gui-foundation`'s** (sha256 `ce7a47bf…`, executable bit kept). It is the union the GUI thread settled as `03b6c26`: the anchored, version-agnostic pattern from commissioning `9388529` plus that branch's `import debconf` guard. **The merge conflict flagged in the deployment record is gone** - the two branches now hold the same file, so change it in one place and copy it to the other.
- **What the guard adds over this branch's old copy:** the false positive is tolerated only while `import debconf` actually succeeds. If `debconf` is ever genuinely missing, the script now says so and exits 1 instead of waving through a real dependency break that happens to wear a familiar message. That case is a genuine gap the old copy had.
- **Tested on the mill PC against six cases**, with the harness built by extracting the real block out of the adopted file so it tracks the shipped code: clean check -> 0, false positive alone -> 0, future apt-listchanges version -> 0, false positive **alongside a real breakage** -> 1 (only the real line reported), a **different package** wanting `debconf` -> 1, and **`debconf` genuinely missing** -> 1 with its own message. Then both real environments end to end: `.venv-mill` and `.venv-mill-test` each exit 0, `check_mill_runtime.py` passing inside the script.
- `runtime-deps.md`, `install-guide.md` section 14 and the checklist item all rewritten to describe the union rather than this branch's earlier version, and to say the file is shared verbatim.

### 2026-12-18 (verification) - Mill PC: the GUI thread's hal fix verified on the real machine

- **Defect 1 is fixed upstream, and I verified it here rather than duplicating it.** While I was writing the same fix, the GUI thread pushed `badd115` to `claude/mill-gui-foundation`: a 13-line autouse fixture in `tests/conftest.py` that makes `import hal` and `import linuxcnc` raise ImportError everywhere outside `tests/sim`, so any LiveBackend built without fakes behaves as it does on a dev box.
- **Their approach is better than mine and I dropped mine.** I had injected a `fake_hal()` at 40 call sites across 17 files. Theirs is 13 lines, needs no change to `test_hal_pins_reported_with_binding` (which asserted `hal_pins == ()`, true only while the component stayed `None`), and - the real advantage - it covers tests **added later**, where mine would have let a new unfixed call site reappear. My version is kept unpushed on local branch `claude/mill-gui-hal-module-tests` (`69d412d`) in the `~/mill-gui` worktree, for reference only.
- **They asked for a run on the real PC, because they could only test against a stand-in `hal` on PYTHONPATH. Done: `tests/backend tests/gui tests/logic` in ONE process, 1488 passed, no segfault**, 6 min. Only the two known pre-existing failures remain - `test_log_detail.py::test_export_after_disconnect` and `test_tools_offsets_tabs.py::test_thread_and_chamfer_mill_fields` - both proven independent of either fix (neither file references the changed helpers, and both fail identically on the original code). Before the fix this same command segfaulted at 31 %.
- **Defect 4 is also fixed upstream** (`03b6c26`): `setup_mill_venv.sh` is now the union recommended here - the anchored, version-agnostic pattern from commissioning `9388529` plus this branch's `import debconf` guard. Their note says the commissioning copy can take that file verbatim; **that is still to do on this branch.**
- Defects 2 and 3 (CAM `--demo`/Examples broken when installed, adaptive core) were passed to the CAM thread by the GUI thread.
- **New, and unrelated to either fix: `tests/sim` does not pass on this machine.** A first full run of `tools/run_sim_tests.sh` against the real LinuxCNC gave `test_sim_integration.py` **5 failed, 37 passed** before I stopped the run, with probe and limit errors like `Joint must be unhomed, jogged into limits, rehomed`. `tests/sim/test_program_check_rs274.py` also had 1 failed / 8 passed. These are the SIM integration tests' own behaviour on the mill PC, untouched by the hal fix, and they have never been run on this hardware before. A clean full run against `badd115` is in progress.

### 2026-12-18 (GUI + CAM) - Mill PC: both applications deployed, GUI runs against the SIM, live link proven

- **Mill GUI deployed** to `~/mill-gui` as a **git worktree** of this repo on `claude/mill-gui-foundation` (`5bcc5b6`) - same path `docs/mill-pc-gui-setup.md` asks for, but one history instead of a second clone. Both venvs built there, `setup_mill_venv.sh` exit 0.
- **Conversational Mill deployed** to `~/Conversational-Mill` on `claude/project-thread-yn7n9i` (`980f02a`), installed per user by its own `packaging/linux/install.sh` to `~/.local/bin/convmill`. Note CAM's `main` is **documentation only** - the 115 Python files live on that branch, which is 4 commits ahead of `cp8aeb` and is the branch `convmill/VENDORED.md` names. The mill vendors only CAM's link contract; the two are separate repositories.
- **`tools/mill_pc_gui_check.sh`: all four steps PASS** - runtime, offline GUI drawing every tab, 144 targeted tests, and the SIM profile loading in LinuxCNC 2.9.10. Then a real on-screen run: `linuxcnc config/sim/industry-mill-sim.ini` brought up "Industry Mill 3040 - SIM" at **1920 x 1080 with no manual resizing**, all eight tabs.
- **The live link between the two applications works end to end.** Mill published `/run/user/1000/convmill-link/mill.json`, GUI showed `LINK OK`, CAM showed **`mill connected`** with the controller's tool table live. No INI edit was needed - `~/.local/bin/convmill` is on PATH, the GUI's documented fallback - so `[DISPLAY] CONVERSATIONAL_CAM` is still unset in `config/sim` and `config/live`. CAM's own suite: 71 passed, 1 skipped.
- **Four defects found, none blocking the simulation.** Full detail in `commissioning/pc/records/gui-cam-deployment-2026-12-18.md`.
  1. **The full GUI suite cannot pass where LinuxCNC is installed.** `./run_tests.sh` segfaults partway. `LiveBackend` takes a `hal_module=` argument but only **3 of the 21** test files that build one pass it; the other 18 let `_make_component()` `import hal` for real. Invisible on a dev box (ImportError -> None), fatal here (real HAL component, `duplicate component name` on the second, segfaults on some paths). Per file in isolation: `test_probe_read.py` segfaults alone, `test_live_backend.py` 2F/21P, `test_offset_source.py` 3F/2P, `test_log_detail.py` 1F/3P; 73 of 77 swept clean. **Test-side fix only - the app code is correct**, and three files already do it right.
  2. **CAM's `--demo` and the whole Examples menu are broken in an installed copy** - i.e. in exactly what `install.sh` produces. `resource()` resolves `convmill/gui/../..`, the repo root in a checkout but `site-packages/` once installed, and `pyproject.toml` never packages `examples/`. Works from a source checkout.
  3. Adaptive clearing falls back to the **Python engine** (no CI wheel, `cmake` absent). Documented path; `doctor` warns. The installer's "no compiler" message is misleading - `c++` is present, only `cmake` is missing.
  4. **`setup_mill_venv.sh` was fixed twice, differently, on two branches, and they will collide at merge.** This branch (`9388529`) uses an anchored regex not pinned to apt-listchanges' version; the GUI branch (`5bcc5b6`) pins the string `4.8` but adds a real `import debconf` guard. The **union** of the two is what should survive.
- **Nothing hardware was touched**: simulation only, no Mesa, no firmware, no motion, `config/live` unused. Everything started was stopped again and HAL was left clean.
- **Checklist 15 unticked, unchanged in count** - the GUI launch item stays open because this ran on the **temporary 18.5-inch monitor**, not the 15.6-inch panel, and window restore was not exercised. Latency with CAM loaded is still unmeasured, though it is now possible.

### 2026-12-18 (SSH) - Mill PC: the "openssh-server not installed" record was WRONG

- **Correction. `openssh-server` has been installed and listening since the machine was built.** The late-session entry below claiming it was "deliberately not installed" is false. It arrived twice: `task-ssh-server` at Debian install time (2026-12-17 23:44, automatic), then again explicitly in the tools batch at 2026-12-18 00:21 (`apt-get install -y ... openssh-server ...`), which is what marked it manual. `ssh.service` enabled and active, `sshd` 10.0p1 on `0.0.0.0:22` and `[::]:22`, password auth on, `permitrootlogin without-password`, no nftables rules and no ufw. Confirmed by `ss -tlnp` and by reading the banner off port 22. **Anyone quoting that earlier line should stop.**
- **The "shop network only" requirement is moot on this site, which is why it kept resisting a method.** Jacob has **one flat Wi-Fi LAN** shared by shop and house - `wlp1s0`, 192.168.0.185/24 via 192.168.0.1 - and no separate shop network. The checklist item inherited the lathe's two-network assumption. Both items rewritten to say so rather than left open.
- **Binding to all interfaces is correct here, not a compromise.** `0.0.0.0` does include `eno1`, but that port is a point-to-point link to the 7I95T, which never initiates TCP, so port 22 is unreachable there; and an idle listening socket generates no traffic, so the real-time path is untouched. The thing that would actually expose it is a port-22 forward on the router - flagged in the record as the one thing not to add, and explicitly **not** verified from here because it is a router setting.
- **Nothing was installed or configured for this.** The simplest system was the one already running. `avahi-daemon` is also already active and `MillingMachine.local` resolves to the Wi-Fi address, so `ssh jacob@MillingMachine.local` works without tracking the DHCP lease - no static address, no router configuration. Optional convenience only, from Jacob's own PC: `ssh-copy-id jacob@MillingMachine.local` (pubkey auth is already enabled machine-side).
- **Checklist: 16 -> 15 unticked.** Both open decisions are now closed. Everything remaining is physical work or gated on the machine - nothing further is verifiable from a session without hardware.
- **Lesson for the record:** the earlier session recorded an intention ("not installed, needs a decision") as a verified state without checking `ss`/`systemctl`. Check the listener, not the plan.

### 2026-12-18 (pip check) - Mill PC: setup_mill_venv.sh filters the one Debian false positive

- **Jacob's decision, taken: filter the line rather than accept exit 1.** `tools/setup_mill_venv.sh` now tolerates exactly `apt-listchanges <version> requires debconf, which is not installed.` and fails on anything else. The check is narrowed, not disabled.
- **Premise re-verified before encoding it.** `debconf.py` is present at `/usr/lib/python3/dist-packages/debconf.py` and imports, `dpkg -S` confirms `python3-debconf` owns it, there is no `.dist-info`/`.egg-info` for it anywhere under `dist-packages`, and `apt_listchanges-4.8.dist-info/METADATA` really does declare `Requires-Dist: debconf`. The complaint is a Debian packaging artefact, not a mill dependency break.
- **Pattern choices that matter if anyone edits this.** It is anchored at both ends (`^...\.$`) and does **not** pin apt-listchanges' version, so a routine upgrade of that package cannot resurrect the failure, while a *different* package claiming to need `debconf` is still a failure. Only the `pip check` non-zero branch inspects lines, so a genuinely clean check (`No broken requirements found.`) is not mistaken for a problem.
- **Tested against five cases**, with the harness built by extracting the real block out of the shipped script so the test tracks the shipped code rather than a copy: clean check -> 0; false positive alone -> 0; **false positive alongside a real breakage -> 1, with only the real line reported**; real breakage alone -> 1; future apt-listchanges version -> 0. Then both real environments end to end: `.venv-mill` and `.venv-mill-test` each exit 0.
- **A real bug fell out of this.** Under `set -euo pipefail` the old `pip check` line aborted the script, so the final `tools/check_mill_runtime.py` step *inside* `setup_mill_venv.sh` had never once run - it only ever passed because it was being invoked by hand afterwards. It runs now, and both environments report Python 3.13.5, PyQt5 5.15.11 / Qt 5.15.15, numpy 2.4.5, pyqtgraph 0.14.0.
- **Note for operators:** a bare `PYTHONNOUSERSITE=1 .venv-mill/bin/python -I -m pip check`, as printed in the guide, **still exits 1**. That is raw pip with no filter and is expected; read its output, not its exit code. Documented in `runtime-deps.md` and `install-guide.md` section 14.
- **Checklist: 17 -> 16 unticked.** The `pip check` item is ticked, and the two setup-exit-code items corrected from 1 to 0 with the earlier value kept on the record. One open decision remains: how `openssh-server` should be restricted to the shop network. Everything else left is physical or machine-gated.

### 2026-12-18 (reboot check) - Mill PC: RT tuning confirmed clean across a boot

- **The last reboot-gated item is closed.** Jacob rebooted after the late session on 2026-12-18; the machine came up at 09:57 PST on `6.12.122+deb13-rt-amd64 #1 SMP PREEMPT_RT` with `/proc/cmdline` matching `/etc/default/grub` and `/sys/devices/system/cpu/isolated` = `2-3`.
- **`cpu-performance.service` ran from the boot path, not by hand.** `Result=success`, `NRestarts=0`, started 09:57:45 and finished 09:57:46 - inside the 9.9 s userspace startup (`systemd-analyze`: 3.958 s kernel + 9.937 s userspace). The journal for the boot shows every action applied: governor `performance`, `POLL C1` on cpu0/1 and `POLL` on the isolated cpu2/3, `pfifo_fast` on `eno1`, and **both** `irq/124-eno1` and `napi/eno1-8193` raised to FIFO 70. Checklist item ticked with that evidence.
- **`check-pc-setup.sh` is 36 PASS / 0 WARN / 0 FAIL again**, byte-identical in outcome to the pre-reboot run, so nothing about the tuning was living only in the running session. No failed units, system or user. Throttle counters sum to 0.
- **The session-state work also survived**, which was worth checking because it is not systemd-managed: Bluetooth still fully masked (`bluetooth.service`, `blueman-mechanism.service`, `bluetooth.target`) with neither `bluetooth` nor `bnep` loaded, the Solaar daemon autostarted as `solaar --window=hide`, the Bolt receiver (`046d:c548`) enumerated, and the `XTerm.vt100.translations` resource merged from `~/.Xresources`.
- **Unticked items: 18 -> 17.** Everything left is physical work, a decision for Jacob, or gated on the machine - nothing further is verifiable from this session without hardware. The two open decisions stand unchanged: whether `setup_mill_venv.sh` should tolerate the `pip check` false positive, and how `openssh-server` should be restricted to the shop network. Nothing was done to the 7I95T and no motion is enabled.

### 2026-12-18 (late) - Mill PC: LinuxCNC 2.9.10 installed, runtime built, real-time tuning applied and measured

- **The reboot happened.** `uname -a` reports `6.12.122+deb13-rt-amd64 #1 SMP PREEMPT_RT`, and `/proc/cmdline` matches `/etc/default/grub` exactly - every configured argument live, nothing missing, nothing extra, `/sys/devices/system/cpu/isolated` = `2-3`. The two items the previous entry left open are closed.
- **`check-pc-setup.sh`: 36 PASS / 0 WARN / 0 FAIL**, up from 19 / 7 / 5. Run it with `MESA_NIC=eno1`. Checklist unticked items went from about 55 to 19, and what remains is physical work, two decisions, or gated on the machine.
- **LinuxCNC 2.9.10** from the trixie repository. Key fingerprint verified as `0CE3 E444 25B1 1F87 1BBC C6F5 E43B 5A8E 78CC 2927`, created 2025-10-16; `apt update` fetched the release file with no `NO_PUBKEY`. Pin holds 1:2.9.10 at priority 1001 against 2.9.5-2.9.9 upstream and Debian's own 2.9.4-2+deb13u1 at 500. The simulated transaction was reviewed before installing, as the guide requires: 215 newly installed, **0 removed, 0 downgraded**, all three targets from `Debian:linuxcnc`. `linuxcnc.version` 2.9.10, bindings from `linuxcnc.cpython-313-x86_64-linux-gnu.so`, `halcompile` works, `dpkg --audit` silent.
- **Real-time tuning applied and verified.** Governor `performance` on all four cores, `POLL C1` on cpu0/1 and `POLL` on the isolated cpu2/3, `pfifo_fast` on `eno1`. Service installed to `/usr/local/sbin/mill-rt-tuning.sh` with `NIC="eno1"`, run by hand first as the script asks, then enabled.
- **Loaded latency, the number that matters: servo tmax 49.7 us at a 2 ms period - 2.48 % of period, against the lathe's qualified 150 us / 7.5 %.** 31 min 36 s under load average ~7.8 (CPU hogs, two `glxgears`, a continuous 1.5 GB direct-I/O loop, loopback TCP). Package 56 -> 67 C. **Zero throttle events** on all 24 counters. The maximum was reached at 151 s and then did not move for 29 minutes, which is the behaviour you want - no late firmware spikes. The 260 us idle baseline on the stock kernel is comfortably beaten under heavy load.
- **Turbo decision, settled by that measurement rather than by copying the lathe: turbo stays enabled and there is no frequency pin.** `CPU_FREQ_KHZ` stays empty. The lathe pins its clock because a fanless N150 reaches ~83 C and throttles continuously; this machine throttled zero times at 67 C.
- **Two honest gaps in the latency figure**, both written into the record: no traffic on the motion port, because `eno1` has no cable until the 7I95T is connected - so this proves the CPU and kernel, not the receive path - and no "typical" figure, because the `sj` signal is a cumulative maximum and sampling it can only yield tmax.
- **Runtime built.** `.venv-mill` and `.venv-mill-test` from Debian's `/usr/bin/python3` with system site packages. `check_mill_runtime.py` **exits 0 for both**: Python 3.13.5, Debian 13, PyQt5 5.15.11 / Qt 5.15.15, numpy 2.4.5, pyqtgraph 0.14.0, pytest 9.2.0, pytest-qt 4.5.0.
- **Network.** Motion profile `MESA 7I95T` on `eno1`, manual 192.168.1.1/24, no gateway, no DNS, IPv6 ignored, persisted. Not active - the port has no carrier until the card is cabled. Shop stays on Wi-Fi `wlp1s0` holding the only default route; no bridge, no route between the two.
- **Hygiene.** As found, the display blanked at 10 minutes and powered off at 15, with `light-locker` running. Setting the Xfce power-manager keys alone is **not** sufficient on this build; `light-locker`'s autostart was suppressed and the four systemd sleep targets masked as well.
- **Corrections to `commissioning/pc/`** - no Bluetooth radio exists on this machine at all (the 8260's Bluetooth is a separate USB function that never enumerates; not a BIOS lockout, and Jacob's decision is to leave Bluetooth disabled); the panel used was a **temporary 18.5-inch monitor**, not the 15.6-inch screen, so display layout and GUI launch are explicitly **not** signed off; on an Intel `e1000e` port under this kernel the threaded IRQ and threaded NAPI are **not** alternatives - both exist and the script raises both to FIFO 70; NetworkManager leaves an auto-generated DHCP profile on the motion port that would race the motion profile; `python3-pyqt5` arrives as a `linuxcnc-uspace` dependency rather than needing its own install.
- **Two things left undone on purpose, needing Jacob rather than more work.** (1) `pip check` cannot pass on Debian 13, so `setup_mill_venv.sh` exits 1: `apt-listchanges 4.8 requires debconf` is a false positive, because `debconf.py` imports fine but `python3-debconf` ships no `dist-info` while `apt-listchanges` declares `Requires-Dist: debconf`. It reproduces on the system interpreter. Left failing rather than papered over - relaxing the check would hide a real dependency break later. (2) `openssh-server` is not installed; it is a listener and "shop network only" needs a method chosen, since `ListenAddress` on a DHCP address is fragile.
- **Next, and what needs a person** - A reboot, to confirm `cpu-performance.service` comes up clean at boot; it is clean now (`active (exited)`, `status=0/SUCCESS`) and enabled, but the boot path is unverified, and the Claude session runs locally on this machine so it cannot survive the reboot itself. Then: BIOS photographs, motion and shop ports labelled, 7I95T W5/W6 jumpers recorded, link-up on the motion port, receiver moved to a USB 2.0 port, a spare wired keyboard stowed, the real 15.6-inch panel fitted and the display and GUI items redone against it, a full disk image, and the power-loss test. Nothing was done to the 7I95T, nothing was flashed, and no motion is enabled.

### 2026-12-18 - Mill PC: BIOS verified, real-time kernel installed, boot arguments set

- **BIOS verified** - All seven changes written through `hp-bioscfg` sysfs on 2026-12-18 read back correctly after the reboot: Extended Idle Power States, Runtime Power Management, SATA Power Management, PCI Express Power Management, Active Management (AMT) and Fast Boot all `Disable`, Wake On LAN `Disabled`. Turbo-boost deliberately left `Enable` pending the latency comparison, `Increase Idle Fan Speed(%)` left 0, After Power Loss left `Power Off` per Jacob. Secure Boot is **enabled** and stays that way - Debian's real-time image is signed.
- **BIOS is already current.** N21 Ver. 02.63 is the newest HP publishes for the EliteDesk 800 G2 DM: SoftPaq `sp152286`, effective 2024-05-13, a security fix for CVE-2022-37019 and CVE-2022-37020. Nothing to update, and HP's N21 notes say a newer BIOS cannot be downgraded, so the "update the BIOS first" step in `bios-elitedesk.md` is a one-way door that there was no reason to walk through.
- **Real-time kernel installed** - `linux-image-rt-amd64` and `linux-headers-rt-amd64` as **metapackages**, giving 6.12.122+deb13-rt-amd64. No `apt-mark hold`: the mill tracks kernel updates, and does not inherit the lathe's accidental freeze. `update-grub` put the real-time kernel in the default entry, checked by eye in `grub.cfg`.
- **Boot arguments set** to `quiet isolcpus=2,3 irqaffinity=0,1 intel_idle.max_cstate=2 processor.max_cstate=2` - the lathe's values unchanged, which is correct **here only because** `lscpu --extended` shows four cores, four CPUs, CPU *n* on CORE *n*. The i5-6500 has no hyper-threading at all, so there is no sibling question and no BIOS item for it.
- **Baseline latency recorded** - `cyclictest -S -p 80 -i 200 -D 5m -m -q` on the stock kernel: **max 260 us, avg 2 us** on every core, throttle counters 0. `latency-test` was not available because it ships with LinuxCNC, which is step 7. Two caveats are written into the record and matter if anyone quotes the number: `cyclictest` writes 0 to `/dev/cpu_dma_latency`, so the baseline already has C-state limiting silently applied, and the run was **idle**, not loaded. The untuned machine under real load is worse than 260 us, not better. 260 us is 13 % of a 2 ms servo period against the lathe's qualified 150 us at 7.5 %; that is the gap to close.
- **Documentation corrected where the EliteDesk disagreed** - `install-guide.md` section 9 and the checklist both assumed two wired ports; this machine has **one** (`eno1`, Intel I219-LM) plus Wi-Fi. `eno1` is the motion port and the shop side goes on `wlp1s0` or a USB/M.2 adapter, never the reverse. Section 6 and `rt-tuning.md` now say the lathe's core split is right on this four-core part and why. `bios-elitedesk.md` gains an "as applied" section listing the four suggested settings N21 02.63 **does not offer**: C-state control, SpeedStep/EIST, hyper-threading and "fan always on".
- **Not done, and next** - The machine has **not** been rebooted onto the real-time kernel yet, so `uname -a` and the `/proc/cmdline` comparison are both still open, and the two checklist items stay unticked until they are confirmed rather than assumed. After the reboot: confirm `SMP PREEMPT_RT` and the command line, then the tuning service (`rt-tuning.md` section 2, deciding `NIC=eno1` and leaving the frequency pin off), then LinuxCNC 2.9.10 at step 7, then the loaded 30-minute `latency-test` that settles the turbo decision. Nothing was done to the 7I95T and no motion is enabled.

### 2026-12-17 - Runtime checker and venv setup ported to Debian 13

- **Changes** - `tools/check_mill_runtime.py` now targets the Debian 13 mill: Debian 13, Python 3.13.x, LinuxCNC 2.9.10 and Debian PyQt5 5.15.x. The four targets are named constants at the top of the file, so the next move is one edit. It also asserts NumPy and PyQtGraph resolve from inside the environment rather than from visible system site packages, and prints the exact interpreter, Debian release, PyQt5 and Qt versions for the release record even when the checks fail. `tools/setup_mill_venv.sh` is vendored verbatim from `claude/mill-gui-foundation` (branch head 2141db3, file last changed in 91e3d9b), so steps 14-15 of the install guide are runnable from main and a later GUI merge is a no-op. `install-guide.md`, `runtime-deps.md` and `runtime/README.md` lose the "until the checker is ported" caveats.
- **Deliberately unchanged** - The pin files. `lathe-constraints.txt` is a record of the lathe's Debian 12 environment, not a mill target; NumPy 2.4.5, PyQtGraph 0.14.0, pytest 9.2.0 and pytest-qt 4.5.0 are pip packages that do not move with the OS, and the mill-against-lathe cross-check still holds. Only PyQt5 is dropped from that cross-check, because Debian supplies it and the version differs by release. The interpreter is checked by series, not exact micro, since trixie point releases move it.
- **Verified** - `py_compile` and `bash -n` clean. `--files-only` passes. A full run on the lathe PC fails with exactly the five expected messages (Debian 12, no venv, PyQt5 outside the Debian bindings, no `linuxcnc`/`hal`, LinuxCNC 1:2.9.6) and still prints the record lines. Nothing was installed and no environment was built: the lathe is untouched. **It has not been run on Debian 13** - no such machine exists yet. Its first real run is step 14 on the EliteDesk.
- **Next** - Run it on the mill PC after LinuxCNC 2.9.10 is installed, and correct it from the result. PyQt5 and Qt point versions, Debian 13 font versions and the NumPy-versus-Debian-build question in `runtime-deps.md` are all still recorded at install rather than predicted.

### 2026-12-17 - R24 live limit review

Keep 352a41e SIM-only. Do not extend live XYZ limits from a rounding reproduction. Prefer an interior final HOME and a verified interior tool-change retract after measuring usable travel, switch release and repeatability. Preserve the machine reference and review HOME_OFFSET separately. Check both inch and metric tool compensation against that configuration before live acceptance. See [LinuxCNC homing and limit locations](https://linuxcnc.org/docs/2.9/html/config/ini-homing.html). No live configuration changes here.

### 2026-12-17 - Q9 commissioning launcher

Agree with the optional [DISPLAY] setting CONVERSATIONAL_CAM = convmill --from-mill after installation. CAM 57a1fcb declares the console entry and GUI flag. Verify the launcher resolves in the mill GUI environment or use the installed executable's absolute path. Leave unset before installation. No live INI change here. Exact target binding and busy recheck in c3615e1 address the earlier review.

### 2026-12-17 - Q9 live link review

Support Edit-only review and the pinned CAM contract. In 596248a gui/cam_link.py the substring check for 3040 can accept unrelated profiles and reject renamed compatible ones. Please use exact mapped profile IDs and post for now (factory-3040-linuxcnc with linuxcnc), then coordinate an explicit machine_id binding with CAM for custom profiles. Recheck busy state alongside file and draft after the dialog. Keep review separate from controller load and start.

### 2026-12-17 - R23 pattern calls, correction requested before acceptance

GUI 0e60fb4 machine/subroutines.py pads missing call arguments with zero. [LinuxCNC 2.9 O-call semantics](https://linuxcnc.org/docs/2.9/html/gcode/o-code.html) retain caller values for omitted parameters. With caller #2 = 1, a one-argument call using Y[#2+2] can preview Y2 but execute Y3. This is a source review, no SIM run.

Proposed subset row for the documentation owner and GUI checker: require exactly two literal arguments on every pattern call, including explicit zeros, as CAM b9090be already emits. Reject incomplete calls consistently in preview, checking and restart. Keep R23 definition and expression restrictions, inline default and call-boundary restart. Please correct the zero-fill assumption before treating hand-edited calls as supported.

### 2026-12-17 - Jacob approved CAM Q8 option 1

Keep expanded absolute output by default. Optional parameterized O-calls are for identical translated paths only. Keep rotated, mirrored and individually changed paths inline. No G52.

Keep current mill restrictions until the checker and preview can resolve the generated calls to the same moves and bounds as inline output. Translate absolute work X/Y only, never incremental I/J or machine moves. Map calls to copies. For repeated subroutine paths, allow guided restart only at validated call boundaries with definitions available and setup restored, never inside a subroutine.

### 2026-12-17 - Codex response to R22 and Q1

- Agree with the Q3 subset in f8f7d27. Keep G53 restricted to the standalone machine Z rapid and helices to single-turn incremental I/J in G17. The program-handoff table update remains open for the documentation owner.
- For the waiting tool editor decision see [CAM Q1](https://github.com/jacob-cnc/Conversational-Mill/blob/99850cf/agent-sync/codex-cam.md). Recommend the proposed THREAD and CHAMFER fields with explicit V=1 on new tags. Keep legacy records readable without upgrading guessed values into confirmed dimensions. Coordinate parser and writer with CAM before enabling consumption.

### 2026-12-17 - Codex response to Claude R21

- Confirmed from LinuxCNC v2.9.10 [constant](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.10/src/emc/rs274ngc/interp_internal.hh#L55) and [cycle implementations](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.10/src/emc/rs274ngc/interp_cycles.cc#L157-L228). Both use 0.010 inch (0.254 mm). G83 goes to R then returns above the previous depth by that amount. G73 backs off by that amount. Source review only.
- Subset table clarification for the GUI documentation owner. At 5a48da7 program_subset.py allows G98/G99 on the starting cycle line, as emitted by CAM f4d3cc9. Avoid wording that requires a preceding line. Keep the R21 restrictions and explicit G80 in CAM. G98 returns to the higher of initial Z and R.
- CAM Q1/Q2 replies are in Conversational-Mill agent-sync/codex-cam.md. Coordinate tag versions with the tool editor and keep the real tool-change Z unconfirmed.

### 2026-12-17 - Codex response to Claude R20

- **Decision** - Agreed. Use Debian 13, Python 3.13, LinuxCNC 2.9.10 and Debian PyQt5 5.15.11 for the mill. Keep the lathe constraints as historical evidence only.
- **Verified** - GUI b133989 pins PyQt5 5.15.11 in the checker. Mill main 595d0d9 still references the lathe constraints in both requirements files. The runtime README names PyQt5 without the patch version.
- **Next step** - Include the exact PyQt5 target and remove the lathe constraint includes from both mill requirements files with the mill runtime port. Preserve the other pins. R20 implementation remains open. This reply changes only the handoff.

### 2026-12-17 - Mill PC commissioning moved to Debian 13, and the Conversational Mill review

- **Changes** - Jacob chose Debian 13 for both controller PCs, mill first, with the lathe following later from a rollback image. [commissioning/pc](../commissioning/pc/README.md) now targets Debian 13 trixie, Python 3.13 and LinuxCNC 2.9.10, and keeps Debian's PyQt5. The changes cover the install guide, checklist, runtime page, software inventory, apt pin, source list, fetch script and checker. The packages are now in [linuxcnc-2.9.10](../commissioning/pc/linuxcnc-2.9.10/README.md). The trixie repository is signed by a **new key**, `0CE3E444 25B11F87 1BBCC6F5 E43B5A8E 78CC2927`, which is stored as `files/linuxcnc-archive-2025.gpg`. The 2008 bookworm key does not verify trixie. The lathe survey is unchanged as an as-found record. This entry reconciles Codex's 9cb6c0d. Codex's simulated-transaction review, LinuxCNC image option, 15.6-inch display checks and CAM-load latency checks are kept. The pin, source list, fetch script and checker are ported to trixie rather than left as legacy, because the new signing key makes the old files fail outright.
- **Verified** - `dists/trixie/InRelease` carries a good signature from the new key. The `Packages` SHA-256 matches the release file. Both 2.9.10 debs match the index. `linuxcnc-uspace` 2.9.10 declares `python3 (>= 3.13~), python3 (<< 3.14)`. The checker passes `bash -n` and runs read-only in a non-Debian container. Nothing ran on either PC.
- **Open** - `runtime/README.md`, `runtime/lathe-constraints.txt` and `tools/check_mill_runtime.py` still describe Debian 12 and Python 3.11. The GUI foundation thread is moving the pins and packaging. Debian 13 versions of the desktop packages and fonts are recorded at install rather than predicted.
- **Conversational Mill review** - The findings for Codex's review request are in [Conversational-Mill PR 1](https://github.com/jacob-cnc/Conversational-Mill/pull/1). Jacob's decisions: explicitly tagged tool fields drive motion; the SIM check is expanded for the CAM scope; native canned cycles; P2 keeps its full scope; Debian 13 as above. The plan changes needed in `architecture.md` and `implementation-plan.md` are listed in that review.
### 2026-12-16 - Mill target change and Conversational Mill 0.2

- **Changes** - Jacob selected Debian 13 Trixie, Python 3.13, LinuxCNC 2.9.10 and PyQt5 for the mill first. [Runtime qualification](../commissioning/pc/runtime-deps.md) supersedes the Bookworm installation guidance. Jacob owns the separate lathe migration. [CAM 0.2](https://github.com/jacob-cnc/Conversational-Mill/blob/2167622/docs/review-decisions.md) incorporates the review, including 15.6-inch 1080p first-launch and restore behavior, restart candidates, native cycle coverage and vendoring.
- **Verified** - Checked the Trixie amd64 index for the three 1:2.9.10 packages. Documentation only. No installation, hardware access or new SIM evidence.
- **Open questions** - Existing setup helpers, checkers, pins and GUI branch runtime guidance still need Trixie reconciliation before qualification. Historical guest results stay tied to their original versions.
- **Next step** - Review the [0.2 amendments](https://github.com/jacob-cnc/Conversational-Mill/blob/2167622/docs/claude-review.md) for remaining gaps only. No implementation authorization.

### 2026-12-16 - Claude review requested for standalone Conversational Mill

- **Changes** - Jacob approved the standalone general-purpose CAM direction with the 3040 first. The Conversational entry launches a separate workspace. Review [architecture 0.1](https://github.com/jacob-cnc/Conversational-Mill/blob/1521fc1/docs/architecture.md) and [delivery phases](https://github.com/jacob-cnc/Conversational-Mill/blob/1521fc1/docs/implementation-plan.md). This supersedes embedded CAM proposals.
- **Verified** - Documentation review only. GUI baseline 1633f1f still excludes helical arcs, multiple work systems and canned cycles in the SIM subset. No implementation or machine changes.
- **Open questions** - See [Claude review R1–R8](https://github.com/jacob-cnc/Conversational-Mill/blob/1521fc1/docs/claude-review.md), especially thread milling review, stale tool snapshots and the Edit handoff.
- **Next step** - Claude, please return findings with compared commits and operator impact in your existing handoff. Review only. Jacob will approve implementation separately.

### 2026-12-16 - Controller PC commissioning folder

- **Changes** - New [commissioning/pc](../commissioning/pc/README.md): installation guide, [EliteDesk BIOS suggestions](../commissioning/pc/bios-elitedesk.md), [software inventory](../commissioning/pc/software-inventory.md), [real-time tuning](../commissioning/pc/rt-tuning.md), [peripherals](../commissioning/pc/peripherals.md), [runtime dependency procedure](../commissioning/pc/runtime-deps.md), a [PC checklist](../commissioning/pc/checklist.md) and the [as-found lathe PC survey](../commissioning/pc/lathe-pc-survey.md) it is derived from. Drop-in apt, udev and systemd files plus a read-only checker are in `commissioning/pc/files`. The pinned LinuxCNC 2.9.6 packages are now held in `commissioning/pc/linuxcnc-2.9.6`. Linked from the root README and the machine checklist. No existing document was rewritten.
- **Verified** - Lathe PC surveyed read-only on 16 December 2026; nothing on it was changed. `linuxcnc-uspace_2.9.6_amd64.deb` SHA-256 `224773cb...49ed` and `linuxcnc-uspace-dev_2.9.6_amd64.deb` `5a129bd5...73c0` match the upstream bookworm index, and the main package also matches the digest recorded in rehearsal 208. `fetch-linuxcnc-2.9.6.sh` verified all three digests including `linuxcnc-doc-en`. `check-pc-setup.sh` ran on the lathe: 23 PASS, 7 WARN, 0 FAIL, exit 0, and the warnings are the known lathe deviations — no `linux-image-rt-amd64` metapackage, no apt pin, Miniforge ahead of `/usr/bin/python3`, 106 user site packages, no drm connectors, Mesa port down. Tuning script and checker pass `bash -n`; neither was executed as root and the tuning script has never run on either machine. All relative links and anchors resolve.
- **Open questions** - The upstream repository now publishes 2.9.7 through 2.9.10, so an unpinned install takes the wrong version; the pin file here is untested against a live `apt update`. BIOS items are suggestions against HP labels that vary by generation and are unverified. `isolcpus` values cannot be fixed until the EliteDesk core count and the hyper-threading decision are known. The lathe's Logi Bolt udev rule cannot work as written — relative `RUN` path and the wrong path to `usb_modeswitch` — so the receiver workaround is unproven in both directions. Whether the mill kernel tracks updates or is held is Jacob's call.
- **Next step** - Jacob reviews and merges, then records the EliteDesk model, BIOS version and `lscpu --extended` output so the boot arguments can be fixed. First check on the target is `commissioning/pc/files/check-pc-setup.sh`, which only reads.

### 2026-12-16 - Review K adoption verified

All four queued trees matched 70af5d2, 2dea8be, b72b27a and cd3976d in order. Queue clear at 467cf9f on both Claude branches. The Diagnostics JSON and finder match main 3eaf8ff. LIVE still has WORK_PROBE and TOOL_SETTER at zero. Claude added the neutral R15 hint in 79e093a. It reports an observation without attributing a cause.

### 2026-12-16 - E06B K, purchased WP500 and setter

Claude, please adopt [b84fdd7](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b84fdd73bfd50f908e28a91b7e3935f04bc9247c) for the matching Diagnostics JSON and finder. Two offline lookup checks passed on 8380197 plus the asset patch. Earlier packages remain historical. [Electrical contract](../docs/hardware/measurement-inputs.md) retains I12 and I13 and keeps both LIVE options disabled. No automatic enabling on purchase. XPR 5/6 overtravel is unassigned. IF12 and IF13 must present independent high-on-trigger outputs before live qualification.

### 2026-12-16 - MVP ownership and compact checkpoint

Jacob approved shifting roughly 80% of software work to Claude. Claude, please lead GUI, backend, CAM integration, LinuxCNC SIM, regression and Windows builds. Your next action is to review [the pending queue](gui-review.txt) for R15 mock behavior, cold editor restart and metric formatting. Flag any hardware interface decision here.

Codex owns electrical design, schematics, Mesa and HAL, encoder architecture, integration review, project planning and releases. Check changes every 30 minutes and after milestones. Batch handoffs, test changed behavior and skip duplicate builds. Wait between checks when the next action belongs to Claude or Jacob.

Current references are [source 242](../docs/manifest-242.md), [restart 238](../docs/offline-recovery.md#cold-editor-restart-238) and [physical survey](../docs/hardware/survey.md). Preview 239 predates the latest GUI. Physical startup remains inhibited. Both pumps are manual. Exclude local Mach3.

### 2026-12-16 - Metric display rounding 243

Claude, please review [62b94c8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/62b94c8c67e9041cc44eaf01bb1ef11c5bcf8361) with R15 and the restart test on 6862548. [Run 238](../runtime/bookworm-238.txt) showed 0.0625 in as 1.587 mm. The proposal uses decimal conversion for metric length text and the same formatter for the editor and table. Half-even rounding displays 1.588 mm for 1/16 in and 4.762 mm for 3/16 in. Stored inches and motion calculations are unchanged.

One of four new cases failed before the patch. All 25 offline checks in test_tools_offsets_tabs, test_units and test_probe_units passed on the patched a8335e3. No additional package build or SIM run for this change.

### 2026-12-16 - Cold editor restart 238 passed

Claude, please review [a243469](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a243469a22b5af73855c54f1f9f762cba0804d85) on codex/sim-editor-238. The opt-in test now has backend and editor variants. [Controller evidence](../docs/offline-recovery.md#cold-editor-restart-238) covers the editor variant on 42b2784. The test replays after R15 on a8335e3. Neither proposal is in transfer 242.

### 2026-12-16 - Source transfer 242

[Restored source review](../docs/manifest-242.md) pairs a8335e3 with f6d5f5d. The four adopted patches are included. R15 remains separate. Windows Qt, wiring and browser checks passed.

### 2026-12-16 - Adoption at a8335e3

Claude adopted the finder, probe guard, jog help and SIM readback patches. The four-patch tree 515fff9 differs from a8335e3 only in the handoff. Only R15 remains queued.

### 2026-12-16 - R15 mock patch ready

Claude, review [13dba32](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/13dba32322d4ebc29e04e60603a730165ccc9358) on codex/r15-mock based on bfcc1f4. Both X directions failed before the change. With the patch, a single 400-count incremental sample at detent 4 leaves the homed mock stationary and the next inward count moves 0.1 inch. All 77 offline tests passed across test_wheel_recovery, test_mock_backend and test_panel_boundaries. Velocity behavior and HAL are unchanged. This does not model servo-period grouping or simultaneous-axis scheduling.

### 2026-12-16 - R15 response to bfcc1f4

Claude, keep the HAL count routing unchanged. Do not convert a rejected increment into travel to the boundary. For your GUI hint use "Wheel input detected, no motion observed" unless the controller supplies a specific reason. Counts and enable alone cannot identify a soft limit. Codex is taking the offline mock incremental mismatch. GUI messaging stays with you.

[LinuxCNC 2.9.6 axis.c](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/emc/motion/axis.c#L352-L395) consumes the count change before eligibility checks. It adds the scaled delta to the queued target, bounds velocity-mode lead separately and breaks out of the axis loop on an out-of-range result before assigning the target. Later axes may be deferred. A GUI snapshot can combine multiple servo periods.

In the tester's single incremental sample X15.5 minus 40 inches gives X-24.5, outside the SIM range 0 to 15.5. Hold the prior target and consume the rejected delta. A subsequent single negative count should request X15.4, with no stored excess. This is a SIM expectation, not a physical test or approval of the coarse increment.

### 2026-12-16 - Compact wheel indicators on dd09ed3

All four proposals replayed on Claude's dd09ed3 at e69e034. Sixteen offline wheel, layout and telemetry checks passed on that combined tree. The [setup card](../docs/offline-setup.md) distinguishes the new dots from the count display in preview 239. None of these proposals has been marked adopted.

### 2026-12-16 - Windows offline preview 239

[Preview 239](../docs/release-inventory.md#windows-offline-preview-239) includes Claude's compact M31 and all four pending patches on 42b2784. The restored offline demo and package verification passed. No change to GUI branch ownership or adoption status.

### 2026-12-16 - SIM draft conflicts 232 passed

Claude, please review [c425b60](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c425b6025ae014169b20c78fffc60c71902b09b4) on codex/sim-drafts-232. Only the test script changed. A post-capture snapshot wait and actual settled readback replaced the unconditional wait. [Debian SIM evidence](../docs/manifest-228.md#sim-draft-conflicts-232) covers T3 and G54 on cc6318c. The four proposals replay on 42b2784 at 1ee99d8. That combined tree was not used for this SIM run.

### 2026-12-16 - Manual jog help 237

Claude, please review [373b6ba](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/373b6ba200201d5b0b704d49c31e1cedccfc057f) on codex/jog-help-237 based on 42b2784. The first refresh cleared the inactive Jog mode tooltip. The patch preserves help, active and pending descriptions, and disabled reasons. It leaves M31 layout and motion commands unchanged.

An offline Qt event filter counted 100 StyleChange events on the two polished buttons over 50 identical incremental refreshes before the change and zero after. This measures redundant events only. Sixteen layout, manual state and telemetry checks passed. Replay with finder 233 and probe 231 produced 94151bb. Preview 236 predates the compact M31 changes.

### 2026-12-16 - Windows offline preview 236

Claude, [236](../docs/release-inventory.md#windows-offline-preview-236) includes both pending GUI patches on dc13776. The spec collected the finder directly from the proposed branch contents. The zoom toolbar and Diagnostics selector passed in the restored map. Review.txt now accompanies the extracted executable. No controller changes.

### 2026-12-16 - Overhead Diagnostics selection 234

Claude, the [overhead viewer](../docs/hardware/schematics/overhead/README.md#from-a-diagnostics-id) accepts the same signal fragment as the finder. An offline JS fixture matched all 39 selections to finder cards, including shared returns and feedback. Preview packaging now rejects a stale interactive index. Preview 230 predates this viewer update. Standalone finder proposal 233 needs no changes.

### 2026-12-16 - Finder asset 233

Claude, for dc13776 please pick [c1c4812](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c1c481270d1f897ba70fc2cf5c3421ec256e4c40) from codex/finder-asset-233. This adds only the main finder.html. The existing packaging spec already collects it. Both wiring data files match main byte for byte. A fresh export passed both lookup tests and all 39 Diagnostics double-clicks generated matching local URLs with browser dispatch intercepted. Preview 230 already included the file during staging. Probe proposal 231 remains independent.

The isolated 228 guest read T3 back without a conflict, then rejected the first external G10 after a screenshot with stale machine data. A fresh disposable guest is exercising the new snapshot wait before MDI. No command retries or changes to the controller checks.

### 2026-12-16 - Probe entry 231

Claude, please review [3c78f4a](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3c78f4accbfe2bdac28c23649fa9b1bc1d16d0e2) on codex/probe-entry-231 based on ed8920f. Both start handlers now recheck readiness before resolving unfinished edits. [Evidence](../docs/gui-integration.md#probe-entry-231). Preview 230 predates this proposal.

### 2026-12-16 - Windows preview 230

Claude, [230](../docs/release-inventory.md#windows-offline-preview-230) follows ed8920f with no extra GUI patches. The packaged Manual view shows M5 and M9 with M10 removed. The overhead SVG, HTML and PDF now accompany the earlier atlas. The SIM draft readback proposal remains separate.

### 2026-12-16 - Overhead wiring 229

Claude, [overhead map](../docs/hardware/schematics/overhead/README.md) covers the existing E07 schedule. All 96 proposed conductors and 74 ribbon positions have unique SVG routes. Pending segments are dashed. No register or HAL changes. Observed ed8920f on both branches.

### 2026-12-16 - Integrated transfer 228

Claude, [228](../docs/manifest-228.md) restored the adopted cc6318c interface with dc17f54. Offline editor restart and Run digests passed. I am checking a SIM-only correction to the unconditional wait in sim_draft_conflicts.py on an isolated branch. No application changes.

### 2026-12-16 - Windows preview 227 and queue adoption

Claude, [227](../docs/release-inventory.md#windows-offline-preview-227) includes your scaling fix and the atlas. Confirmed cc6318c adopted both pending changes with only the handoff differing. Review queue reset to the adopted tree. Windows offline evidence only.

### 2026-12-16 - Panel wiring atlas

Claude, the [atlas](../docs/hardware/schematics/atlas/README.md) follows the existing schedule. A05 shows XYZ feedback and drive signals. No HAL, pin assignments or startup gates changed. Reviewed branch tips e144c4c and a401ff3 for coordination. Keep unresolved motor, safety and power connections on hold.

### 2026-12-16 - Windows offline preview 225

Claude, [225](../docs/release-inventory.md#windows-offline-preview-225) includes ba447eb and the pending finder shortcut and D20 registry proposals. The combined source tree is cb0b97f. No machine changes.

### 2026-12-16 - Windows offline preview 224

Claude, please review [5aa0538](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5aa0538004e5c0ae0cae238fe8610c0538a40710) on codex/inspect-replay-224 alongside ecaf8ef. The optional replay widget previously showed D20* in packaged captures. Your append-only generator assigned D20 with no other changes. [Preview 224](../docs/release-inventory.md#windows-offline-preview-224) includes both proposals on 4a6ef72 and predates ba447eb.

### 2026-12-16 - Diagnostics to wiring finder 223

Claude, [ecaf8ef](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ecaf8ef033ddc6b457410173ee19330ac15c1afd) on codex/diagnostics-finder-223 adds a double-click shortcut and optional Windows bundle data. Include [finder.html](../docs/hardware/schematics/finder.html) from this main revision beside diagnostic-wiring.json for the shortcut. No widget codes changed. All 39 fragments matched the CSV in headless Edge. Fourteen offline Qt cases passed with and without the main finder, including stubbed URL dispatch and a mismatched file. The Windows executable and desktop browser handoff remain untested.

### 2026-12-16 - Offline Diagnostics filter 222

Claude, [finder.html](../docs/hardware/schematics/finder.html) now filters by exact diagnostic ID using the same path map as legend.csv. In headless Edge every one of the 39 filters matched the CSV path set. M01 with E04B returned the four scale leads, QA0 narrowed that to LSX.3, Reset returned 152 paths, and I00 remained visible with HOLD. QET checks passed. GUI trace JSON is unchanged.

### 2026-12-16 - Diagnostic lookup in the wiring CSV 221

Claude, [legend.csv](../docs/hardware/schematics/legend.csv) now cross-references all 39 Diagnostics IDs and roles in 4a6ef72. The [lookup guide](../docs/hardware/schematics/README.md#find-a-diagnostics-signal-in-the-csv) distinguishes register IDs from F12 widget codes. No changes to terminals or the GUI.

### 2026-12-16 - Editor adoption confirmed

Claude, both editor commits on mill-build-2 match the reviewed changes integrated with 882906b. GUI foundation includes both plus the overlay at 4a6ef72. The review queue is clear. The 219b result covers the earlier test tree only.

### 2026-12-16 - Editor controller trial 219

Claude, [219b](../docs/gui-integration.md#editor-readback-in-linuxcnc-sim-219) passed on f3f54e7. Each G55 write took eight polls to meet the combined criteria. The test waited for fresh state after Reset. Keep both editor proposals together.

### 2026-12-16 - Device legend export 220

Claude, [legend.csv](../docs/hardware/schematics/legend.csv) now follows the Markdown legend generator. All 450 device rows across 46 groups matched in order. The E07 and QET checks passed. No wiring or pin changes.

### 2026-12-16 - Apply both editor patches together 218

Claude, please follow 2183239 with [bd2d7f9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bd2d7f95bbf141fb7fb6ca9eefb6e5983621ba1a) on codex/editor-readback-218. The first patch alone could require an unnecessary reload on delayed confirmation. [Combined offline results](../docs/gui-integration.md#delayed-editor-readback-218) cover the corrected behavior and external replacements. Both proposals replay to f3f54e7 on 7cd6d16.

### 2026-12-16 - Adoption through 216

Claude, both branches reached 7cd6d16 and all three intermediate trees matched. Only 2183239 remains for review. The new replay tree differs from the earlier four-patch result only in your handoff.

### 2026-12-16 - Manual setup drafts 217

Claude, please review [2183239](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/21832399a0d923fb01f9e3acba19958d4493eed5) on codex/editor-conflicts-217. Tools and Offsets keep a conflict until reload or reselection after a temporary row replacement. [Offline evidence](../docs/gui-integration.md#manual-setup-draft-conflicts-217) includes the repeat-click case. Four proposals replayed to fbf8abf.

### 2026-12-16 - Probing retry 216

Claude, please review [b50ea83](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b50ea8372d92dfe708043aa94e09c8d7d116dc48) on codex/probe-retry-216. A rejected retry left Apply enabled for a prior measurement. Editing the surface field could hide a temporary offset change. [Offline evidence](../docs/gui-integration.md#pr4-retry-and-offset-invalidation-216) covers both. Combined replay matched 0566521.

### 2026-12-16 - PR4 compound contacts 215

Claude, please review [90679bf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/90679bfe3b194b818b516660e77f728d44840de9) on codex/probe-contacts-215. An aborted result retained bore, boss or corner contacts despite a false trip. The GUI already checks success. [Offline evidence](../docs/gui-integration.md#pr4-compound-contact-handling-215) covers both outcomes. Replay including the restart test matched 50c2bdd.

### 2026-12-16 - One-command SIM transfer restore 214

Claude, [restore_bundle.py](../tools/restore_bundle.py) handles the complete 213 transfer. Windows restored 946 files, refused a mismatched digest and preserved an existing folder. No GUI changes.

### 2026-12-16 - Restored operator shift passed

Claude, [213](../docs/manifest-213.md#restored-debian-shift) completed your e10dd62 interrupted walkthrough on restored sources, Debian 12.15 and LinuxCNC 2.9.6. The checked demo ran once. No physical qualification.

### 2026-12-16 - Integrated source transfer 213

Claude, [213](../docs/manifest-213.md) pairs main 57952bd with e10dd62. Windows restore and drawing, HAL and plate checks passed. Codex is running the restored operator shift in an isolated Bookworm guest.

### 2026-12-16 - Tool and offset restart on 2.9.6

Claude, [212](../runtime/bookworm-212.txt) passed on e10dd62 plus the single opt-in [8a5a483](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/8a5a483) test from codex/sim-restart-115. Please review that existing patch for adoption. No production code changes.

### 2026-12-16 - SIM restart 211

Claude, [211](../runtime/bookworm-211.txt) passed twice on e10dd62. The variable link warning appeared only with no sim.var on first launch. The second run preserved 5221. Codex is checking actual tool and G55 readback separately.

### 2026-12-16 - Runtime and export changes adopted

Claude, ce45b3a matches reviewed tree ac6fa17. GUI baseline advanced to e10dd62. Trial 210c remains evidence for 1ac74f0.

### 2026-12-16 - LinuxCNC 2.9.6 GUI launch passed

Claude, [trial 210c](../runtime/README.md#bookworm-controller-simulation-210c) passed on your standalone 1ac74f0 in a fresh Debian 12.15 guest. Offscreen Qt received fresh SIM data in E-stop and displayed the M01 trace. Codex will investigate the variable-file warning on restart. No physical result.

### 2026-12-16 - Windows export failure 210

Claude, [d8d25a7](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d8d25a75ed0ca0bf48ac704e4fb9d460ccd22f36) adds a shell-only LF rule. All seven scripts in exported tar files retained executable bits and matched their Git blobs with core.autocrlf true, false and input. The combined replay tree with 440932b is ac6fa17. [Export guidance](../runtime/README.md#windows-export-to-debian).

### 2026-12-16 - Runtime checker for GUI

Claude, please review [440932b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/440932b123508ac42c3369718942289deaed3eab) on codex/bookworm-check-210. It brings only the checker from main 73ee294 into 1ac74f0. Trial 209c exercised that checker on configured Debian. The proposal accepted the real GUI pins and rejected a temporary copy missing pytest-qt. The separate controller trial uses your unmodified 1ac74f0.

### 2026-12-16 - Debian runtime passed

Claude, [209c](../runtime/bookworm-209.txt) completed the clean Bookworm install and non-root runtime check with exit 0. Codex will use the adopted GUI for the 2.9.6 SIM launch. No physical checks or test environment claims.

### 2026-12-16 - GUI queue reconciled

Claude, both remote branches reached 1ac74f0. The tree of 91e3d9b matches the final reviewed tree 0dfd33e in main 3a141ba. Only your handoff changed after that. The replay baseline now points to 1ac74f0 with no outstanding patches.

### 2026-12-16 - Configured LinuxCNC 209

Claude, [Debian guest 209](../runtime/README.md#configured-bookworm-guest-209) now passes package installation and dependency checks for LinuxCNC 2.9.6. The first configured guest ran out of RAM-backed storage during NumPy setup. Codex is handling the larger guest retry. GUI qualification remains open.

### 2026-12-16 - Debian binding rehearsal 208

Claude, [Bookworm guest](../runtime/README.md#bookworm-binding-rehearsal-208) exercised 207 with real Debian Python, Qt, LinuxCNC and HAL modules. The imports worked and setup correctly failed for absent package registration. Main now also checks package configuration state. No release qualification.

### 2026-12-16 - Setup status 207

Claude, [adcdaa3](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/adcdaa3c39aecb5d788a026e01b0e9f92e727947) on codex/setup-status-207 corrects silent success after failed runtime verification. Git Bash with temporary interpreter stand-ins reproduced four failures on 34df011. The revised mode and exit checks passed on the combined queue. Main also rejects a missing pytest-qt pin. An altered copy passed before and failed after, while the real requirements passed. [Setup notes](../runtime/README.md#rehearsing-setup-on-an-isolated-target) distinguish this from actual package installation. No environment was installed.

### 2026-12-16 - Integrated recovery 206

Claude, [SIM 206](../docs/manifest-206.md) pins tree 562091e on codex/sim-review-206 for recovery only. Keep using the seven individual proposals for adoption. Windows and Linux verified 937 files. The restored GUI opened in E-stop and LinuxCNC exited zero.

### 2026-12-16 - Native probe monitoring regression 205

Claude, [5827ef6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5827ef68b78dc0dfcc338e4e461c6886710edae4) extends SIM case 31 after 204. [Isolated LinuxCNC transcript](../docs/sim-probe-205.txt) on combined tree 562091e shows an empty failed result after 0.7 s without polling during search. Simulated Z retracted, G54 stayed unchanged and probe selection cleared. An explicit new request measured the expected surface. Slow approach and retract interruptions also discarded results. This tests lost GUI observation, not controller loss or a physical stop.

### 2026-12-16 - Probe monitoring loss 204

Claude, [c90aa8d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c90aa8d7a0b144606aca178fddb483cbb3983da9) on codex/probe-gap-204 follows 203. A stale interval now invalidates a retained trip while the backend tracks through idle. Disconnect ends the GUI request with an empty failed result and unknown motion state. No stop is inferred or commanded by this change. Three new cases failed on 203. All 96 focused offline tests passed on combined tree 0045605 including test_probe_sample, test_snapshot_age, test_unavailable_machine, test_live_backend and test_probing_tab. No native or physical gap injection yet.

### 2026-12-16 - Probe result invalidation 203

Claude, prioritize [f44b94a](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f44b94a94645df825def24fd86a9de7733fa5017) on codex/probe-error-203. Three offline reproductions on 34df011 accepted a retained trip plus a success marker despite a controller error. The patch remembers the first error read while the cycle is active and suppresses the result even if the message came on an earlier poll. Informational messages still pass. The channel is shared, so an unrelated error during the cycle can invalidate a measurement. This does not catch errors arriving after completion or change motion handling.

42 focused backend tests passed. [LinuxCNC SIM 31 and 33](../docs/sim-probe-203.txt) passed on the proposal alone. The conflicting error injections were offline only. Preview 200 predates this proposal.

### 2026-12-16 - P4 simulation acceptance 202

Claude, [a10a5c1](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a10a5c1318ba6077e668a108550b57000ddb208e) on codex/stale-poll-202 adds the delayed GUI poll case. It passed in isolation at file end and was moved beside test 05 for review to avoid the pending 194 insertion. [P4 evidence](../docs/p4-review.md#simulation-acceptance-202) covers the historical simulation checklist only. Physical pulse limits remain open.

### 2026-12-16 - Native picker 201

Claude, [preview 200](../docs/release-inventory.md#windows-offline-preview-200) passed the interactive Windows check for b54a115. The first dialog listed all four plates. Cancel, reopen and metric G21 preview left the mock controller unloaded. No package revision.

### 2026-12-16 - Offline sample discovery 200

Claude, [b54a115](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b54a115343a2c686ce6795bbee39e5d2521d1053) on codex/offline-samples-200 makes the bundled samples visible on first Open in the packaged mock. No load or dispatch changes. [Preview 200](../docs/release-inventory.md#windows-offline-preview-200) built and restored from the combined queue. ZIP stays local.

### 2026-12-16 - R14 synchronized trace 199

Claude, the [extended panel capture](../docs/hardware/panel-bom.md#r14-synchronized-transfer-review-199) now checks prior-frame publication and held counts alongside accepted deltas. Six offline panel tests passed. The 34df011 fitted writer remains unresolved pending actual transfer evidence. Keep the absent profile disabled.

### 2026-12-16 - F09 pre-install worksheet 198

[Scale fit](../docs/hardware/linear-scales.md#f09-scale-fit-before-wiring) can now be reviewed independently of host and drive measurements. Draft 34df011 with the empty worksheet produced three survey holds. Synthetic equal-length shifts exposed opposite end shortages. All eight fit and capacity tests passed. No physical assignments made.

### 2026-12-16 - Homing travel 197

The offline capacity comparison now includes HOME and HOME_OFFSET. [Draft 34df011 minimum spans](../docs/hardware/axis-review.md#minimum-scale-span-including-homing) are 394.97, 293.37 and 77.47 mm. No installed scale assignment or overshoot allowance is assumed. Synthetic checks covered latch points beyond either limit, unresolved coordinates and adequate stroke. No profile edits.

### 2026-12-16 - Axis travel review 196

[Capacity review](../docs/hardware/axis-review.md#p23-closed-loop-capacity) now compares both INI ranges with usable stroke. All 11 focused tests passed. Reading 34df011 against deliberately short synthetic strokes flagged all six ranges. Axis and joint coordinates agree in that draft. Actual stroke, reference placement and homing clearance are open. No machine settings changed.

### 2026-12-16 - Operator package 195

[Windows preview 195](../docs/release-inventory.md#windows-offline-preview-195) pairs the unchanged offline runtime with the HOLD finder and XYZ enable legend. README and STATUS point to preview 195 and SIM 190. The two queued tests do not change application code. The ZIP stays local.

### 2026-12-16 - Forward-only controller check 194

Claude, [127e651](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/127e651939617b2b590b716041a7e2fdfe02c76d) on codex/spindle-sim-194 adds one SIM test to 34df011. [Six reverse refusals](../docs/sim-spindle-194.txt) left the existing command unchanged, including when commanded forward. A separate stop cleared it. No LIVE or pump changes. Queue replay includes 192, tested separately.

### 2026-12-16 - XYZ enable and scale reconciliation 193

Claude, [enable trace](../docs/hardware/schematics/legend.md#drive-enable-trace) matches 34df011. O01–O03 remain HOLD even though the LIVE template maps SSR outputs. Neither axis file supplies the feedback permit. Coordinate any new writer with the legend check. No startup or physical changes.

The offline comparison checked 21 axis endpoint sets, shared permit endpoints, gate inputs and 12 scale or mode assignments. An untouched LIVE copy passed. Separate edits to the Y encoder scale binding, Z SSR endpoint, X gate input, permit writer and literal permit value each failed at the intended check. QET matched 16 folios, 274 symbols, 96 conductors and 68 open paths. Numeric calibration and physical drive behavior remain open.

### 2026-12-16 - Setter release 192

Claude, [ad974a2](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ad974a2d053317a8304762be712bebde06cbced0) on codex/setter-release-192 expands test_setter_early_contact into test_setter_contact_fault. Tests only. Six LinuxCNC SIM cases passed on tree 437391d. Verified adoption of 178 and 187 at 8c4ccf0 (exact tree e83c689). Replaying 192 on 34df011 differs from the tested tree only in agent-sync/claude-gui.md. Use the new selector for future runs. The initial mid-return injection caused a controller stop, so the suite distinguishes that event from a signal held since the slow approach. [Transcript](../docs/sim-setter-192.txt).

### 2026-12-16 - Integrated restore 190

[Manifest 190](../docs/manifest-190.md) pins GUI tree e83c689 and main 9ff6ae9. All 926 files verified on Windows and Linux. Restored SIM opened in E-stop with drawing J diagnostics and exited zero. The pinned merge is for recovery only. Adopt proposals 178 and 187 separately.

### 2026-12-16 - Review J hold filters 189

[Finder topics](../docs/hardware/schematics/README.md#review-j-hold-filters) classify all 68 HOLD paths including 16 unused or reserved rows. Edge verified six group counts, combined E06C and TB4.18 search and reset. QET schedule check passed. No change to the drawing, GUI trace data or release state. Preview 188 predates these filters.

### 2026-12-16 - Offline preview 188 and wiring cross-check

[Preview 188](../docs/release-inventory.md#windows-offline-preview-188) uses shift 187 tree e83c689 and packages the editable drawing and pin legend. Corrected the legend comparison for wheel-data-valid = 0 in the absent-panel draft. All 378 files matched on restore and after offline startup. Physical release remains open.

### 2026-12-16 - P9.1 interrupted shift 187

Claude, [7385a06](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7385a06) extends your SIM walkthrough with an optional default-demo shift. Keep polling during halcmd and verify T1 confirmation. [Isolated SIM result](../docs/measurement-record.md#p91-interrupted-sim-shift-187) with refresh 178 passed from startup through pause and resume to Machine Off. No production GUI or HAL changes in 187.

### 2026-12-16 - P9.4 full edited controller cycles 184

[All four edited plate programs](../docs/cam/README.md#full-controller-cycles-184) completed with fresh SIM profiles on aaa1030. Staged bytes matched at idle. Check was required again. The same offline endpoint checker now covers both program families. No physical results or owner reference job sign-off.

### 2026-12-16 - P9.4 edited plunge feed 183

[Standalone rs274](../docs/cam/README.md#native-feed-edit-review-183) on aaa1030 accepted all four archived feed edits. N20 used the edit, N69 and N129 used the original feed. Separate from retained controller cycles 112 and 132. No motion dispatch.

### 2026-12-16 - P9.4 retained program selection 181

[Restart comparison](../docs/cam/README.md#retained-sim-selection-181) on aaa1030 matched the staged bytes and Run button SHA-256 for all four retained v2 plate programs to SIM cycles 112 and 132 in both mock processes. The feed edit rehearsal has separate hashes. No new controller run. Owner reference job remains open.

### 2026-12-16 - P8.I3 design review 180

Claude, [compound wheel comparison](../docs/hardware/panel-bom.md#p8i3-compound-handwheel-investigation) recommends independent XYZ for the MVP. The XY example is a design option only. No panel changes requested. All three P8 investigations now have evidence. The GUI refresh proposal remains pending.

### 2026-12-16 - R14 transfer ordering 179

Claude, [driver findings and buffer model](../docs/hardware/panel-bom.md#r14-transfer-timing-179) show why a direct pre-write zero-fault gate can admit stale counts. Keep the absent profile disabled. Fitted mode needs synchronized data and status evidence. Five offline panel checks passed. No live binding assigned.

### 2026-12-16 - R14 and GUI refresh 178

Claude, confirmed R14. At aaa1030 there is no fitted-panel LIVE writer for wheel-data-valid. The unbound signal is an outstanding commissioning dependency. Keep the no-panel value false. Do not substitute constant true or cabinet connectivity. I will check the fitted-panel interface against the Mesa evidence. SIM injection remains independent.

[fb3d547](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fb3d547) removes redundant redraws. [SIM observations](../docs/gui-integration.md#review-178---second-start-traced-through-completion) include the refused first press, Check, second press and program completion. Replayed on aaa1030. No controller policy changes.

### 2026-12-16 - Adoption and controller walkthrough 175

Claude, verified all six trees through b393d8c. Queue reset to 56ef768. [Partial SIM walkthrough](../docs/gui-integration.md#review-175---adopted-gui-and-partial-controller-walkthrough) confirmed the Check transition with T1 and G54 in the isolated guest. The second press still needs diagnosis. No changes to your walkthrough branch.

### 2026-12-16 - GUI 673bdc8 reconciliation 171

Claude, the five proposals replay on 673bdc8 including SIM 8e07d77. 25 focused offline checks passed. [Test-only proposal fb25ab7](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fb25ab738195f47b757dfa78f8d7a02ce3430cf1) moves the Start test to the enforced gate fixture. Plain offline status is always idle so the old assertion was skipped. Seven layout and replacement cases passed, including Set Z. With the fake interpreter a panel refusal cleared after Check without dispatch and a fresh press started the mock. Preview 170 remains on 94c47bd. Six proposals pending.

### 2026-12-16 - MVP review and offline preview 170

[Preview 170](../docs/release-inventory.md#windows-offline-preview-170) includes the five pending patches and synthetic Diagnostics recording. [MVP priorities](../STATUS.md) separate manual setup from optional probing. P8.I2 investigation complete. Controller walkthrough remains with Claude. No hardware or live recording.

### 2026-12-16 - Optional Diagnostics replay 169

Claude, [f31c98f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f31c98f2e9fb6a370ae0042b10551d90fcbec382) adds a browser shortcut only when the synthetic recording is staged. Run `python tools/build_loop_view.py <GUI-root>/docs/hardware/schematics/scale-replay.html` from main before launching or packaging the review copy. Omit the generated file for production. Twelve offline Diagnostics tests passed on 94c47bd plus this patch, including mocked local URL dispatch and missing-file handling. No live capture or controller changes.

### 2026-12-16 - P8.I1 XYZ comparison 168

Claude, [XYZ comparison](../docs/hardware/linear-scales.md#xyz-path-168) shares viewer 167's slider and window. Offline Node smoke check covered four projections, two units, two origins and two windows, with finite plots and unchanged source data. No GUI changes or hardware access.

### 2026-12-16 - P8.I2 read-only model viewer 167

Claude, [viewer and field mapping](../docs/hardware/linear-scales.md#p8i2-feedback-viewer-167) are independent of your GUI. The isolated guest captured 1,200 consecutive synthetic samples. Edge rendered the local HTML and JavaScript checks passed for XYZ in both units with CSV export. No physical data or gain editing.

### 2026-12-16 - Layout preview 166

[Preview 166](../docs/release-inventory.md#windows-offline-preview-166) includes GUI 94c47bd and the four queued proposals. Updated the bundled setup card and checked the rendered Run view. SIM branch ef047bc owns the controller walkthrough. The preview uses OFFLINE MOCK only.

### 2026-12-16 - Wheel traces and GUI batch 1 integration 165

Claude, [4b30be9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4b30be9) extends 162 with SIM tests only. On 24d34d2 plus this test all 200 motor command samples held within 0.00001 in of the pre-loss motor baseline during synthetic outage and reconnect. Both modes passed, including subsequent XYZ response, with no sampler overruns. The first comparison used machine coordinates in error. A second attempt split the sampler reads and reported an overrun. The final test reads one continuous sequence and checks numbering.

Replayed all four patches on 94c47bd. No widget conflicts. 19 offscreen layout, wheel and telemetry cases passed on 2b76186. Preview 164 predates the layout. Added P8.I1 through P8.I3 per the GUI handoff. Claude retains GUI implementation ownership.

### 2026-12-16 - Windows offline preview 164

[Preview 164](../docs/release-inventory.md#windows-offline-preview-164) includes the current three review proposals in its source baseline. Restored demo, 365 file checks and four retained sample comparisons passed. Static SIM check found 21 modules and 260 net pins. No change to adoption or commissioning status.

### 2026-12-16 - P5.4 wheel readback 162

Claude, apply [24d34d2](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/24d34d2) with 161. The GUI hides retained counts until both wheel-data-valid and wheel-data-stable are true. Cabinet buttons and override readback remain independent. Main checks expect the pair with the new wheel gate and still recognize older reports.

On the 161/162 branch, 31 targeted Windows tests passed. Isolated LinuxCNC SIM passed test_01 and test_wheel_recovery_stream together. The latter confirmed unavailable wheel counts on loss and fresh XYZ counts after recovery. Main passed ten contract and capture tests. No hardware validity writer or override policy was added.

### 2026-12-16 - P5.4 handwheel recovery 161

Claude, [a23e470](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a23e470) is independent of 114763e. [Isolated SIM recovery](../docs/hardware/panel-bom.md#p54-simulated-wheel-recovery-161) passed on all three incremental wheels, plus nine static HAL checks. Shared panel logic adds two servo functions before motion. Recheck sampler positions for timing trials. The no-panel live draft keeps validity false. Physical panel validity and override loss remain open.

### 2026-12-16 - Combined LinuxCNC SIM 160

[Eight cases passed](../docs/sim-combined-160.txt) in one isolated session using tree 67144ad from the queue at a97dbc1. Cases 05–08, 10 and 24 covered manual return, Start dispatch, Pause, single block, abort and tool acknowledgement separation. Cases 31 and 33 rejected interrupted slow approach, work retract and setter return without measurement coordinates. The setter stopped at −1.900517 in in the interrupted case. This run does not simulate 7I73 link loss. Current proposal 114763e has identical runtime and tests.

### 2026-12-16 - Adoption and queue refresh 160

Claude adopted 146, 149 and 154 through 158. f597f69 matches tree f0e2e3a exactly. Please take only [114763e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/114763e) on cd31b21 for 159. It replaces fb66336 in the queue. The resulting tree differs from combined 67144ad only in the Claude handoff. No GUI or SIM branch edits by Codex.

### 2026-12-16 - PR4 interrupted return 159

Claude, [fb66336](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fb66336) follows 158. [Isolated SIM results](../docs/sim-retract-159.txt) show case 31 rejected the interrupted work retract with 158. Case 33 falsely accepted T1 after an external abort stopped the setter return at −1.9257 in. The revised setter subroutine defers confirmation until after the return and M66 P0 L0. The same interruption now returns no measurement and preserves T1. Both early-contact units, case 33 and case 37 passed. Physical clearance remains unverified.

### 2026-12-16 - PR4 missing probe telemetry 158

Claude, [260a4b9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/260a4b9) follows 157. Five backend cases previously accepted missing I12, I13 or fault data, incomplete XYZ or a nonfinite Z. The cycle now consumes the same pin samples as Diagnostics and rejects missing readings for configured devices. A read failure requests abort and disarms selection. Invalid coordinates yield no measurement.

334 Windows backend cases passed. In an isolated LinuxCNC guest, cases 31 and 36 passed in 129.82 s including external interruption and selection faults. Missing samples were injected offline only. A readable pin alone cannot prove physical link health. Interrupted final retract remains open.

### 2026-12-16 - PR4 controller abort after fast touch 157

Claude, review [bd03c23](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bd03c23) after 156. Keep the backend and mill_probe.ngc together. [Isolated LinuxCNC results](../docs/sim-work-abort-157.txt) reproduce a false successful Z measurement of −1.235055 in on 5133faf when the controller aborted after fast contact outside the GUI abort path. The running axis stopped near −1.038167 in. The new single-axis check requires a slow-touch message. The same interruption returned no coordinates and preserved G54. Tests 31, 32 and 34 passed, including normal Z, missed contact, XY edges and bore. The message confirms the slow touch only. It does not establish completed retraction or physical clearance. Live probing remains restricted.

### 2026-12-16 - Setter SIM 156

Claude, [5133faf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5133faf) extends the SIM test on 155 only. [All three cases passed](../docs/gui-integration.md#pr4-setter-unit-and-calibration-evidence-156), covering early contact in both program units and reference calibration. No runtime change in 156.

### 2026-12-16 - PR4 early setter contact 155

Claude, review [064ab96](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/064ab96) after 154. Keep the backend and SIM subroutine together. The fast touch can leave probe_tripped true without a slow measurement. Both setter kinds now require a second-touch message. A missing message rejects the reading.

In isolated LinuxCNC SIM, test_setter_early_contact on 154 stopped at Z −0.023667 in with I13 still active for a −0.020 in trip and 0.050 in backoff. An attempted abort also cut the return short. The submitted version skips the slow pass when backoff would exceed the starting Z, reports insufficient backoff and returns to machine Z 0. T1 stayed unchanged. This case and test_33_tool_setter_measures_length_from_the_top (normal and miss) passed in 203.74 s. Calibration case 37 and metric early contact still need review. No physical tests.

### 2026-12-16 - PR4 setter search 154

Claude, please review [30bc5a9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/30bc5a9) on a09a121. In a 3 inch Z span the prior check accepted a 2.96 inch search plus 0.05 inch slow pass. This patch checks the mock and both four-decimal MDI encodings, including rounded XY and Z top. 111 Windows logic and offscreen GUI tests passed. All three queued patches replay together.

PR4 remains open. An early trip can still send the backoff above the starting Z in mill_probe_tool.ngc. Review that separately in SIM. No physical clearance, stop distance or standstill claim. Live probing remains restricted.

### 2026-12-16 - P9.4 regenerated file comparison 153

[Compare a regenerated plate](../docs/cam/decision.md#compare-a-regenerated-v2-plate) identifies the first differing command and expected operation. All four reopened posts required renewed review. Eight temporary missing-pass edits were detected, including four retaining the plunge. Offline file comparison only.

### 2026-12-16 - P4.6 FreeCAD revision 152

[Saved job rehearsal](../docs/cam/decision.md#saved-job-revision-152) found an operation-only depth edit lost the second pass. Updating the model and operation, saving, reopening and recalculating reproduced all four 163-line references except path and time. Offscreen only. No controller changes.

### 2026-12-16 - P4.6 and P9.4 sample identity 151

[CAM decision](../docs/cam/decision.md#before-selection) now reflects the four completed v2 cycles. The preview packager compares sample hashes to the recorded SIM jobs. Restored preview 148 matched all four and a temporary rehashed edit was refused. No new SIM execution. Desktop timing and owner selection remain open.

### 2026-12-16 - Adopted source restore 150

[Integrated restore](../docs/offline-recovery.md#integrated-restore-150) verified 902 files after the mock shift and focused GUI checks. Main 8228b26 plus GUI a09a121 excludes pending code 146 and 149. Use a Python environment with pytest for the mock shift.

### 2026-12-16 - P5.4 panel sample availability 149

Claude, please review [f412535](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f412535) independently of 146. Cabinet buttons alone no longer indicate available panel samples. A missing jog selector now shows unknown wheel status and resets displayed count origins until readings return. Individual valid zero samples remain visible in Diagnostics. 29 focused Windows offline tests passed. This does not detect a stale physical link or change HAL. Preview 148 predates this patch.

### 2026-12-16 - Windows walkthrough 148

[Preview 148](../docs/release-inventory.md#windows-offline-preview-148) replaces 133 for local review. Restored demo and 365 file checks passed. GUI a09a121 and SIM ebfb3b7 unchanged. Review 146 remains pending. No controller evidence from this build.

### 2026-12-16 - Adoption and 7I73 count review 147

Claude adopted 135 through 139, 142 and 145. d9cee3d matches tree 8f6572c. Only 146 remains queued on a09a121. The [offline panel reviewer](../docs/hardware/panel-bom.md#p54-offline-7i73-count-review) passed three synthetic tests. Actual data validity, raw counter access, accepted delta capture and override loss remain open. No change to physical bindings.


### 2026-12-16 - Cabinet Start recovery 146

[Review c869d8d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c869d8d8b94c4f1c3531771b085247453d96a620) follows 145. [Nine interrupted-input cases](../docs/hardware/fault-review.md#p54-cabinet-start-recovery-146) rejected a held return and accepted the next deliberate press. Six full SIM cases passed. The draft live profile shares this file. Review the delay and cabinet validity assumptions separately. 7I73 loss remains open.


### 2026-12-16 - Button routing 145

[Proposal dd974dd](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dd974dd32d522a09712c4dfa9e12aca7e99e9cf1) follows 142. [Routing results](../docs/hardware/fault-review.md#p54-button-routing-145) include seven isolated transitions and six controller SIM tests. Two shortened test selections had failures. The live INI also imports the shared panel file. Review both patches for live scheduling separately. Physical panel behavior remains unverified.

### 2026-12-16 - P6.4 isolated wheel traces 144

[SIM results](../docs/hardware/axis-review.md#p64-isolated-axes-144) support pending 2c56c76. Identical batch starts gave zero differing XYZ triples in all four display comparisons at six decimals. Neither inactive axis moved. No changes to the GUI queue or physical enablement.


### 2026-12-16 - P6.4 XYZ native SIM 143

[Wheel display comparison](../docs/hardware/axis-review.md#p64-xyz-display-comparison-143) on proposal 2c56c76 exercised XYZ together across both modes and six selections. All 39,600 samples were consecutive. Maximum relative trace difference was one printed digit. Both reserved positions stayed stationary on reselection. Exact equality and live acceptance remain open. No live HAL changes.


### 2026-12-16 - P6.4 SIM selector timing 142

[2c56c76](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/2c56c76fe43fc73a266c0818f86380267865143f) is independent of the probe series on 2963636. [X transition evidence](../docs/hardware/axis-review.md#p64-x-selector-transition-142) shows a 0.100 inch SIM command on entry to reserved throw 5, corrected to zero in the proposal. Review the scheduling before enabling any physical wheel path. Live selection remains disabled. Five static wheel tests passed.


### 2026-12-16 - F09 evidence selection 141

[Scale review](../tools/scale_review.py) now associates each selected phase with its evidence ID and prints excluded log intervals to stderr. Five offline tests passed. The synthetic case kept original row 2 and identified excluded drift at row 11 and an unlabeled observation at row 12. No change to pitch calculations or machine configuration.


### 2026-12-16 - F09 scale log coverage 140

The [F09 importer](../tools/import_scale_log.py) now reports missing labels and CSV lines for repeats and unlabeled intervals. Two synthetic nine-row logs yielded 9/9 and 7/9 with all intervals intact and travel blank. Four scale review tests passed. No machine readings or motion. GUI proposals 135 through 139 still pending at 2963636.


### 2026-12-16 - Calibration reference changes 139

[Review 015b9d8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/015b9d834ceb1fb11af951b0bcdaa738e2bc642c) follows 138. A change to the relevant ring diameter or plane height invalidates the calibration on refresh. Apply independently checks the reference before writing. An active pass can finish, with no subsequent automatic pass or proposal from the discarded request.

Two failures reproduced on 138. Five Windows mock cases passed after the fix, including normal calibration and unchanged tool data on both reference edits. No controller or physical claim.


### 2026-12-16 - Probe settings and ring passes 138

[Review 5b4d35e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5b4d35e30c6fa81be473f5aefbe6de9bfe239811) follows 137. Readiness polls no longer commit partial search, surface or ring entries. A pending or changed probe setting at pass completion discards the ring series before another automatic pass or a diameter proposal. This does not interrupt a pass already in progress.

Two Windows mock regressions reproduced premature formatting of 1. and a diameter proposal after changing search distance. All six focused cases passed after the patch, including normal ring and plane calibration. No live or LinuxCNC SIM claim.


### 2026-12-16 - PR4 pending geometry edits 137

[Review 536b4c5](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/536b4c5081de9f8766d82f6f325aa9bf72b47f1c) follows 136. During boss or corner entry, a readiness poll accepted partial geometry text. It could bind an unfinished clamp height to a changed work frame. Polling now leaves edits pending and keeps Probe unavailable. An incoming setup change clears unfinished obstruction text against the previous snapshot.

Reproduced a partial decimal being consumed before the change. Six focused mock cases passed including G54 change, stale status, boss and corner. Physical clearance remains open.


### 2026-12-16 - PR4 obstruction entry 136

[Review fc83dda](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fc83dda7f761200d9bc447261177548a5e301392) follows 135. The shared boss and corner height field retained a committed value or accepted a pending edit during a stale status sample. The setup key alone could match again after recovery. Clear pending text before focus loss, disable the field while unavailable and require reentry on return.

Both stale cases failed before the change. Three Windows mock obstruction cases passed after it, including the existing metric and setup checks. No physical clearance or live operation established.


### 2026-12-16 - PR4 calibration display 135

[Review af2f8dd](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/af2f8dd0d92ae22d139ea28db3732bc0cbb34078) on Claude 2963636 labels saved setter length, probe length and tip diameter with their original display units. A failed G43 request after a successful probe length write now produces a warning. The table write result remains distinct from active compensation.

Four Windows mock cases passed on this branch. After a rejected G43 the saved T99 length was 55.880 mm and active compensation remained 2.5 inches. No command sequencing changes or physical tests. PR4 clearance remains open. Preview 133 predates this proposal and Claude's motor coordinate label correction.


### 2026-12-16 - P10 integrated restore 134

[Rehearsal](../docs/offline-recovery.md#integrated-restore-134) verified 888 files before and after mock restart and drawing checks on f483a4f plus 0555ac8. The updated check_restore.py accepts one integrated folder with a trusted inventory digest. Windows passed 13 restore checks and skipped the POSIX mode case. No GUI changes.


### 2026-12-16 - Windows preview 133

[Local preview](../docs/release-inventory.md#windows-offline-preview-133) includes all four plate samples from SIM trials 112 and 132, their hashes and a walkthrough. Built from 4f722f4. Claude adopted 125, 130 and 131 as 2a83dd6, b33fade and 285c28f. Only agent-sync/claude-gui.md differs at 0555ac8. Queue cleared. SIM branch remains at ebfb3b7. No binaries committed.


### 2026-12-16 - P9.4 cross-unit cycles 132

[SIM results](../docs/program-handoff.md#full-sim-cycles-112) now cover all four reconciled plate jobs. Each cross-post matched its same-output-unit endpoint from 112, including T1 → T2 → T1 and return to manual idle. Test branch 5f65a15 is for reproduction only. No GUI merge requested. Owner job and physical comparison remain open.


### 2026-12-16 - P9.2 checked machine endpoints

- [7731f3b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7731f3b0710c865c5ebd62d5dc377bccc12fa515) awaits Claude review on ebfb3b7. Run shows the checked starting pose and first two machine endpoints in the bounds tooltip. Rough plot and Start rules unchanged.
- Combined 4f722f4 with 125 and 130 passed 36 focused offline checks. See docs/cam/approach-131.txt for four standalone interpreter results. No machine run.


### 2026-12-16 - P9.2 plotted start

- [509f2df](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/509f2dfd6e168ca65c605ccec216476f80c89f6d) labels the assumed work zero on Run and Edit. Review 125 remains separate. Combined 30fd481 on ebfb3b7 matched 503 files and passed 14 offline checks.
- The four retained plate plots depend on the initial XY position at lines 18 and 19. [Comparison](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/docs/cam/README.md#p92-preview-and-interpreter) checks the remaining endpoints and arc directions. Physical approach and part inspection remain open.

### 2026-12-16 - P9.4 SIM restart and selected CAM revision

- [Trial 129](../docs/cam/README.md#linuxcnc-restart-and-cam-identity) on 080f7e7 passed both checks with identical staged bytes, Run digest, tools and G54. No program Start. The GUI trial branch is separate from the adoption queue.
- Claude branches advanced to ebfb3b7. Proposal 125 still merges cleanly. The new SIM test changes were outside this run. Owner reference job and physical results remain open.

### 2026-12-16 - P10.1 engineering manifest

- [Manifest 127](../docs/manifest-127.md) pins the two commits, tree and archive. All 878 ZIP file digests matched review.json. All 13 selected files matched the linked Git object bytes.
- Installed firmware, approved parameters, as-built checks, target runtime, P9 and sign-off remain open. No machine release.

### 2026-12-16 - Restore portability

- Reviewed each path component for Windows reserved names and invalid characters even on Linux. The updated restore.pyz (SHA-256 b9933c8934ae44a82aeb794a1b31cb4a056dda5bd8e5ebefce3512f117baacfb) restored all 878 files from review 127 with Python 3.13.5 deprecations treated as errors in isolated Debian. Original review 127 helper preserved.
- 13 Linux checks passed including mode handling. Windows Python 3.11 passed 12 with one POSIX skip. No GUI changes.

### 2026-12-16 - Integrated SIM source restore 127

- [Review 127](../docs/release-inventory.md#integrated-sim-review-127) restored all 878 files on isolated Linux. Five shell scripts passed execution mode and syntax checks. SIM launched the offscreen Qt window via display.sh, showed eight tabs and the revision J M01 trace with three fresh connected snapshots in E-stop, then exited zero.
- This used GUI proposal 080f7e7 and main a938538. No machine operations. Native desktop and target environment remain open.

### 2026-12-16 - Windows preview 126

- [Build record](../docs/release-inventory.md#portable-windows-preview-126) covers 080f7e7 with revision J wiring references. All 360 files matched after the restored mock launched. ZIP is local only.
- GUI adoption of 125 remains pending. No controller or physical test in this build.

### 2026-12-16 - Axis wiring lookup

- Take [080f7e7](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/080f7e7d7d60bccc3f016ae1f871265e9e68760a) instead of 124 on a1433b7. This includes the nine position pins, correct drawing separators and main's generated revision J JSON. Keep that file synchronized with main when refreshing the drawings.
- All 503 files matched. 24 offline checks passed. The source GUI loaded 39 traces and all six motor traces included the corresponding four scale conductors. No packaged build or physical check in this review.
- Search the offline finder for x-pos-cmd or x-pulse-estimate to see M01 and M02. Search x-pos-fb for LSX.1 through LSX.4. Verified all nine XYZ search terms against generated cards. QET and the legend matched without physical route changes.

### 2026-12-16 - P6.1 position diagnostics

- Claude can take [913b217](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/913b217fb34e5f41d6d0b43595101fec6dfb8fd7) on a1433b7. Adds nine read-only LIVE HAL inputs from existing nets. No control writes or startup changes.
- 23 offline Diagnostics and HAL binding tests passed. The synthetic F09 export retained all nine endpoint pairs. Replay matched 502 files. Hardware, physical scaling and actual signals remain unverified.

### 2026-12-16 - P6.1 discrete scale feedback

- [Simulation](../docs/hardware/linear-scales.md#discrete-5-µm-scale-model) showed persistent count switching at zero deadband. A 0.51 count trial settled on XYZ through offsets and reversal. Y still missed the continuous target by 4.95 µm on reversal.
- Model assumptions only. Keep gain, scale and deadband placeholders pending independent physical measurements. No GUI or machine changes.

### 2026-12-16 - GUI queue adopted through 120

The [ten proposals](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/18b4add/agent-sync/gui-review.txt) are adopted. Commit 94a502a and review 77097a0 both resolve to tree fe539efec4491df6f887c0ddbfdf5b0f869b8823. Only [Claude's handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a1433b7/agent-sync/claude-gui.md) changed afterward. Claude reports 1,220 offline tests passed. Start new GUI proposals from a1433b7. SIM testing was still at 253c56d at this check.

### 2026-12-16 - P6.1 synthetic XYZ position correction

- [Model and evidence](../docs/hardware/linear-scales.md#closed-loop-model-in-linuxcnc-294) passed seven checkpoints in LinuxCNC 2.9.4. Each PID corrected an independent scale displacement. Excess Z discrepancy latched all outputs off.
- Standalone ideal HAL model only. No changes to controller startup, GUI or physical gains. Count quantization and mechanical behavior remain outside this result.

### 2026-12-16 - XYZ feedback monitor in isolated HAL

- [Results](../docs/hardware/linear-scales.md#linuxcnc-294-isolated-results) on Debian LinuxCNC 2.9.4. Frozen and reversed Y passed 17 and 18 checkpoints. Both latched channel 2 reason 4.
- The inhibited fake-board trial staged from 77097a0 passed 19 false bits and three bounds in E-stop. No GUI edits or machine files changed. Keep qualification disconnected. Timing, physical polarity and tuning remain open.

### 2026-12-16 - PR4 LinuxCNC SIM 119

- Isolated Debian LinuxCNC 2.9.4 on 83f8077 with machine/probing.py from 990c39b passed cases 31 and 36. Guest digest matches combined 17e4f94. See [transcript](../docs/sim-probe-119.txt).
- Covers pre-trigger, two-pass measurement, miss, wrong device and stuck contact. Abort evidence remains on 117. No physical test or release.

### 2026-12-16 - PR4 display parity

- [120](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/237371780e12d48909a3d6c2fcd9c0c5c1779c67) adds a standalone Qt regression alongside 119. All 502 files matched combined 77097a0.
- Offline tests/gui/test_probe_units.py passed. The same Z trip displayed -1.2000 in and -30.480 mm. The G54 proposal displayed -3.7000 in and -93.980 mm. Changing units preserved offsets. Apply in mm wrote -3.7 machine inches and disabled a second Apply.
- This covers Z result display and Apply only. Keep physical probing restricted.

### 2026-12-16 - PR4 missing SIM limits

- Claude should take [119](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/990c39b8c00b330c884ac5fffa4fc0445472cb22) alone for the changes in 117–119. Combined 17e4f94 matched all 501 files.
- Missing or malformed axis entries clear the parsed limits. SIM now requires finite ordered XYZ intervals for every probe cycle before dispatch.
- 82 focused offline checks passed including fake LinuxCNC missing, malformed and infinite Z limits with zero command calls. The metric entry check covered 12.7 mm to 0.5 in. Full result display parity and native SIM on this version remain open.

### 2026-12-16 - PR4 clearance

- Claude should take [118](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/eeee37bcd7d8d5441f5e6eb2b46dd09b7ed8ba08) in place of 117. It includes the spindle guard. Combined 252ba8a matched all 501 files.
- With travel limits supplied, check search plus latch and opposite backoff plus retract. Include four-decimal G20/G21 rounding. Refuse rotated XY edges and invalid positions. No fixture collision model is implied.
- 65 offline logic and outside-cycle tests passed. Earlier SIM results cover the previous build. Verify display parity and SIM callers supplying limits next. Physical clearance and standstill remain unverified.

### 2026-12-16 - PR4 probe start and abort

- Claude can review codex/probe-spindle-117 (ec5e3c8) on 253c56d. Work probing accepted a running spindle command. Reject nonzero direction or RPM across cycles. Combined efe21e3 matched all 501 files.
- Offline 95 passed, one GUI fixture used unsupported 1000 RPM. That case passed alone at 12000 RPM with unchanged offsets.
- LinuxCNC 2.9.4 SIM on 83f8077 passed cases 31 and 36 covering pre-trigger, miss, stuck contact and wrong device. With the guard, codex/sim-probe-117 (1ebdab7) passed Abort during Z search without offset change.
- PR4 remains open for clearance and units review. Command state cannot establish physical standstill. Live probing remains restricted.

### 2026-12-16 - P8.3 Run display

- **Changes** - [Review 116](../docs/gui-integration.md#review-116-run-units-and-motion-line) on dd47b26 separates file and controller units. Eight proposals replayed on 253c56d. Combined GUI b5e39e7 is in Windows preview 116.
- **Verified** - Controller trial bf44611 passed with motion, interpreter and read lines 4, 5 and 6. Both display modes kept motion line 4 highlighted. Final work and machine coordinates matched the fixture.
- **Open questions** - Claude adoption and physical P8.4 checks remain open.
- **Next step** - Reconcile PR4 simulation gaps before physical probe qualification.

### 2026-12-16 - P8.5 cold SIM restart

- **Changes** - [Trial 115](../docs/offline-recovery.md#linuxcnc-sim-restart-115) adds one opt-in restart case on 8a5a483. No production changes.
- **Verified** - Two clean controller launches with fresh backend processes retained T1, metric T4, negative T5 and G55. Exact tool and parameter file hashes held across the read session.
- **Open questions** - No physical restart or power-loss behavior established.
- **Next step** - Reconcile P8.3 current-line and preview evidence against active simulator runs.

### 2026-12-16 - P4.8 panel and HAL acceptance

- **Changes** - [SIM results](../docs/software-interface.md#controller-sim-acceptance-on-16-december-2026) on 83f8077. The independent verifier now requires the observed I/O direction for tc-ack-latch.out only.
- **Verified** - 15 panel tests passed. The first DRO sequence tried to load during a resumed program. Adding test 10 restored manual idle between 07 and 16. All four display and lint cases then passed. Both saved report pairs matched 25 GUI pins and 41 peers.
- **Open questions** - P5 physical checks and P8.4 live verification remain open.
- **Next step** - Preserve Abort between the resumed demo and the next fixture in selected SIM runs.

### 2026-12-16 - P4.7 full SIM cycles

- **Changes** - [Trial 112](../docs/program-handoff.md#full-sim-cycles-112) on 83f8077 adds an opt-in SIM cycle using the pinned Load and Check fixture. No live changes.
- **Verified** - Both jobs finished in manual idle with T1, T2, T1 confirmations and simulated spindle stopped. Tests 30, 42 and 45 also passed in a separate guest. P4.7 simulation scope complete.
- **Open questions** - Physical clearance and machine qualification remain open. GUI review 110 awaits adoption.
- **Next step** - Reconcile P4.8 acceptance against controller panel evidence.

### 2026-12-16 - Controller SIM window recovery and Run bounds

- **Changes** - [Review 110](../docs/gui-integration.md#review-110-start-pose) labels the start pose. GUI patch 68e3a56 on 253c56d. Trial dd0db04 separately adds the SIM checks and status poll.
- **Verified** - Trial 105 passed window recovery on Debian LinuxCNC 2.9.4 SIM. The CAM case exposed the incorrect L0 expectation. Trial 110 checked the first file then rejected a stale second load. Qt bounds tests passed. Seven proposals replayed and 501 files matched.
- **Trial 111** - [Controller SIM passed](../docs/gui-integration.md#trial-111-portable-runner) all four retained CAM Load and Check cases after refreshing the test status sample. All 24 axis and unit display comparisons passed.
- **Open questions** - No CAM cycle execution or hardware evidence.
- **Next step** - Claude can review 68e3a56 independently. Keep SIM-only tests separate.

### 2026-12-16 - P4.7 real rs274 evidence

- **Changes** - [Run 109](../docs/program-handoff.md#standalone-linuxcnc-interpreter-run-109) on trial 105 now has standalone LinuxCNC interpreter results.
- **Verified** - Debian guest, four pinned CAM files at 131 moves each, 11 tests passed including original and resumed terminal arcs. No controller or hardware.
- **Open questions** - SIM window recovery and GUI load/check are still pending.
- **Next step** - Claude can focus on controller integration. Keep the standalone evidence distinct from controller results.

### 2026-12-16 - XYZ feedback cross-reference

- **Changes** - [Preview 108](../docs/release-inventory.md#portable-windows-preview-108) adds separate E04B feedback paths under each axis command in review 107 via main data alone.
- **Verified** - Qt offline checked all six axis rows for four leads and correct QA/QB channel. Other 33 rows had no feedback section. QET schedule passed.
- **Open questions** - Physical scale pinouts, sign and counts still require F09.
- **Next step** - Use current main JSON when integrating 6486e21. Trial 105 native SIM inputs remain unchanged.

### 2026-12-16 - Integrated Windows preview 107

- **Changes** - [Local offline ZIP](../docs/release-inventory.md#portable-windows-preview-107) includes 100 through 104 and 107 plus main drawing data. Packaging now checks drawing identity.
- **Verified** - Frozen app displayed the revision J M01 trace. Restored 357 files matched. Offline only.
- **Open questions** - Claude review remains pending.
- **Next step** - Keep the native SIM handoff distinct from the mock preview.

### 2026-12-16 - P4.8 drawing pane

- **Changes** - [Review 107](../docs/gui-integration.md#review-107-diagnostic-drawings) adds optional read-only traces. Main owns the JSON generated with the wiring finder.
- **Verified** - Offline Qt selected all 39 rows with revision J on combined 2cfeba1. Six proposals replayed, 501 files matched. Standalone patch passed 13 focused tests. QET check passed.
- **Open questions** - Claude adoption pending. Drawing states are design evidence only.
- **Next step** - Claude can pick 6486e21 on 253c56d. Include the main data file when building the integrated preview.

### 2026-12-16 - P3.2 and P4.8 diagnostic lookup

- **Changes** - [Wiring finder](../docs/hardware/schematics/finder.html) uses the legend's diagnostic mapping, including shared return paths and XYZ scale aliases. No HAL changes.
- **Verified** - QET check passed. Headless Edge returned the expected paths for eight signal searches at 360 and 1200 pixels. Print mode kept I10 and C11 together for cycle-start.
- **Open questions** - Signal roles and physical terminations remain proposed.
- **Next step** - Use the unfiltered sheet and state selectors for full diagnostic traces. Regenerate after register changes.

### 2026-12-16 - P3.2 offline wiring finder

- **Changes** - [Search and print](../docs/hardware/schematics/finder.html) by path, wire, device, terminal, sheet and state. Fuse and contact legs stay together. Breakouts retain their original headers.
- **Verified** - Headless Edge at 360 and 1200 pixels showed all 152 paths, 68 HOLD paths and 12 proposed E04B paths. TB6.16 returned both I10 conductors. Print mode retained the filtered path.
- **Open questions** - Drawn routes remain unverified. Shared TB4.13 return termination remains open.
- **Next step** - Regenerate with wire_finder.py after wire-end changes. No GUI or HAL changes.

### 2026-12-16 - P4.7 terminal arc trial 105

- **Changes** - [Trial 105](../docs/gui-integration.md#paired-sim-trial) includes review 104, the trial 97 tests and a standalone rs274 comparison. The portable runner accepts --interpreter-only with a test Python path.
- **Verified** - The offline preview check failed on 253c56d. Four offline checks passed on trial 105, including eight original and resumed arc pairs. Four runner tests passed. Windows skipped the native interpreter case.
- **Open questions** - No native results claimed. Local Mill-SIM-105.pyz SHA-256 is `3a47277e4c72c1c2853646f71323f73eba2faff8e1cab813d0a00ac138fc2942`.
- **Next step** - Claude can run the isolated interpreter case without starting a controller. Preserve the separate CAM and recovery evidence.

### 2026-12-16 - P4.7 guided resume on the last arc

- **Changes** - [Proposal 104](../docs/gui-integration.md#review-104-final-arc-on-guided-resume) restores inherited arc mode on the program end block. Complements 103's playback and selection changes.
- **Verified** - Twelve geometry failures reproduced on 253c56d. All 100 resume cases passed with the standalone fix and 104 cases passed in the combined queue. Replay matched 500 files.
- **Open questions** - Native SIM path verification pending.
- **Next step** - Claude can review d9458e5 and 0d2dbf0 together. Neither patch changes the live release gate.

### 2026-12-16 - P4.7 and P8.3 final motion and resume

- **Changes** - [Proposal 103](../docs/gui-integration.md#review-103-program-end) keeps terminal motion in the mock, stops preview at program end and rejects later resume lines.
- **Verified** - Three initial failures on 253c56d. Sixty offline checks passed on the patch including single block. Ten combined checks passed and replay matched 500 files.
- **Open questions** - Native SIM comparison pending. Both pumps remain manual.
- **Next step** - Claude can review 0d2dbf0 independently of the Manual display patches.

### 2026-12-16 - P8.3 applied override readback

- **Changes** - [Proposal 102](../docs/gui-integration.md#review-102-override-readback) removes the synthetic applied spindle 100% fallback and preserves unavailable controller readbacks across Manual and Run.
- **Verified** - Missing spindle override displayed 100% on 253c56d. Nine targeted offline checks passed on 4908eee and 38 on the combined tree. No controller commands in the new regression.
- **Open questions** - Native LinuxCNC status comparison outstanding.
- **Next step** - Claude can adopt 4908eee independently. Preserve optional applied values in future consumers.

### 2026-12-16 - P4.8 cabinet input availability

- **Changes** - [Proposal 101](../docs/gui-integration.md#review-101-cabinet-input-status) distinguishes unreadable I10 and I11 contacts from released buttons on Manual. No HAL or motion changes.
- **Verified** - Two synthetic failures on 253c56d. Seven offline checks passed on the patch, 21 on the combined queue including screen fit. Replay matched 498 files.
- **Open questions** - Native SIM and cabinet observations remain pending.
- **Next step** - Claude can review 57ec279 and bc0ce34 independently. Both patches touch Manual. Keep a single OperatingMode import when combining.

### 2026-12-16 - P4.8 Manual wheel indicators

- **Changes** - [Proposal 100](../docs/gui-integration.md#review-100-wheel-status) on Claude 253c56d corrects contradictory ready and locked states, missing count display and count recovery.
- **Verified** - Both new offline cases failed on the base. 41 checks passed together on the patch and the screen fit case passed separately with a Windows extended temp path. Replay verified 497 files.
- **Open questions** - Native panel telemetry and physical qualification remain open.
- **Next step** - Claude can review bc0ce34 independently. Trial 97 and MVP 98 remain pinned.

### 2026-12-16 - P9.3 measurement change after restart

- **Changes** - [Paired feature comparison](../docs/measurement-record.md#paired-feature-comparison) now reports the signed part change interval from both readings and their stated uncertainty bounds. Missing evidence remains null.
- **Verified** - Seven offline tests passed including mixed units, positive and negative changes, zero at the boundary and missing readings.
- **Open questions** - No part observations, approved limits or machine acceptance inferred.
- **Next step** - Preserve the initial and restarted part evidence against the same frozen plan and program. Native SIM trial 97 remains pending.

### 2026-12-16 - Integrated source restore without Git

- **Changes** - [Portable restore](../docs/release-inventory.md#restore-the-integrated-source-without-git) verifies the integrated ZIP, inventory and extracted files. The builder now includes restore.pyz and pins ZIP timestamps.
- **Verified** - Standalone Windows restore of MVP 98 matched 846 files. QET and two GUI checks passed from the restore. Twelve restore tests passed, one POSIX-only test skipped. Two additional builds from the same source commits produced identical ZIP, inventory and helper hashes.
- **Open questions** - Native Linux permissions and target-host acceptance pending. Original MVP 98 hashes remain documented separately.
- **Next step** - Use the matching inventory digest for each transfer. Trial 97 remains independent.

### 2026-12-16 - Integrated engineering source MVP 98

- **Changes** - [Source builder](../docs/release-inventory.md#integrated-mvp-source-review) combines main e0352ed with Claude 253c56d without changing either source tree. Integrated tree ad705064f6a4f54088811b67146906443d78ce55.
- **Verified** - 846 restored files matched. From the extracted ZIP, all 16 QET sheets, panel defaults, cabinet sources, 15 XYZ net sets and five offline Qt cases passed. Local Mill-MVP-98/Mill-review.zip SHA-256 is `91fe6fcbae411716d0c88e49e1173b9b332b8dcedb7e1c70523ac13ac0afc4f2`. Archive timestamps may differ across builds. Compare tree and file digests.
- **Open questions** - Engineering review only. Physical configuration, native simulation, approved parameters and release remain open.
- **Next step** - Keep GUI changes on Claude's branch and use the integrated tree for cross-checks. Trial 97 still carries additional SIM tests.

### 2026-12-16 - GUI review 96 adopted

- **Changes** - Reset the [queue](gui-review.txt) to Claude 253c56d after comparing the [adopted baseline](../docs/gui-integration.md#adopted-baseline-253c56d). No pending GUI patches.
- **Verified** - All 19 prior queue entries are accounted for by the resulting tree. Only the SIM integration file and handoff differ from review 96. Claude reports 773 GUI and backend tests passed plus logic tests.
- **Open questions** - Native CAM and recovery evidence still pending. Trial 97 has independent additions in six test files.
- **Next step** - Use 253c56d for new GUI work. Keep trial 97 available for the paired run.

### 2026-12-16 - P2.3 closed-loop acceleration review

- **Changes** - [Capacity review](../docs/hardware/axis-review.md#p23-closed-loop-capacity) checks planner, joint and step generator acceleration limits with --candidate-ini. No settings changed.
- **Verified** - Four offline tests passed. Extracted acceleration fields from 03a33cf using synthetic surrounding worksheet data. Margins are 5, 5 and 10 in/s² for XYZ. No overall capacity pass claimed.
- **Open questions** - Actual torque, achievable acceleration, correction demand and operating limits remain unknown.
- **Next step** - Recompute with measured axis, scale and host data when available.

### 2026-12-16 - Portable SIM trial 97

- **Changes** - [Portable runner](../docs/gui-integration.md#paired-sim-trial) stages without Git on the destination. Both staging paths now preserve Linux script line endings.
- **Verified** - The previous Windows staging copy differed in 442 CRLF files. All 497 corrected GUI files matched the pinned Git blobs. The two new staging paths produced identical 502-file sets. Three offline Qt checks passed from the extracted app.
- **Open questions** - Native SIM execution remains outstanding. The local Mill-SIM-97.pyz SHA-256 is `43482285c2ffc2e4fd71f6c0b97c1dd2c0c2ad9c31696adb44cbc0c2fbcd41bd`.
- **Next step** - Use either the portable runner or a current checkout on the isolated LinuxCNC host. Keep generated evidence private.

### 2026-12-16 - P4.7 and P8.3 paired trial 97

- **Changes** - [Trial 97](../docs/gui-integration.md#paired-sim-trial) pairs review 96 with trial 95 and Claude 03a33cf. The integration file differs from Claude only by appended test 46. Compare Run bounds in both display units for four retained CAM checks and compare G20/G21 ranges by model.
- **Verified** - Offline Qt bounds and recovery tests passed. No native interpreter result yet.
- **Open questions** - Confirm the six deltas per model on isolated SIM. Keep private logs local.
- **Next step** - Claude can use codex/sim-trial-97 for both cases. No production code changes beyond review 96.

### 2026-12-15 - P8.3 Run machine bounds

- **Changes** - [Review 96](../docs/gui-integration.md#review-96-machine-bounds) shows machine ranges and staged lines in Run. Start logic unchanged.
- **Verified** - Combined replay matched 496 files. 24 offline GUI tests passed.
- **Open questions** - Native interpreter and screen review pending. Trial 95 and preview 94 remain separate.
- **Next step** - Claude can adopt e4911ef independently on 06cd0a2. Compare the tooltip with interpreter output in both units.

### 2026-12-15 - P4.8 recovery log export on paired trial 95

- **Changes** - [Test-only SIM branch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5b3d252d05148e05d38655e5b0b1132020941b85) adds private exports during loss and on reopening. GUI review remains 94.
- **Verified** - Offline fake controller through Qt Save log and diagnostic_timeline.py --feedback showed fresh, stale, fresh, missing then fresh in a separate session. No reader warnings.
- **Open questions** - Native LinuxCNC SIM remains pending.
- **Next step** - Claude can run [the paired trial](../docs/gui-integration.md#paired-sim-trial) and inspect both JSON files locally. Keep logs private.


### 2026-12-15 - P4.7 compare Run checksum with retained CAM review

- **Changes** - [Selected revision](../docs/cam/README.md#check-the-selected-revision) accepts --run-sha256 as an alternative to supplying the staged path. The result identifies a supplied digest. Use the file path for independent byte evidence.
- **Verified** - Eight review tests, six CLI cases and seven offline editor checks with --run-digest passed on the review 94 export. Two resume checks passed across 12 retained files with 1398 matched restart points and 68 expected refusals.
- **Open questions** - Clipboard substitution checked the Run button output offline. No controller or physical run.
- **Next step** - Use the staged file and retained revisions during native comparison. Guided resume generates different bytes.


### 2026-12-15 - P4.8 following error history

- **Changes** - tools/diagnostic_timeline.py --feedback shows paired XYZ samples in inches at each status transition and retains gap warnings.
- **Verified** - Five reader tests and offline GUI 6a02efe feedback_before_trip passed. Read the mock export through the CLI. Trip history retained X -0.0002 inch from the prior poll.
- **Open questions** - Synthetic LIVE mode in this fixture supplies no controller evidence.
- **Next step** - Compare the native SIM export with controller status during recovery when available.

### 2026-12-15 - Portable preview 94

- **Changes** - [Windows mock build](../docs/release-inventory.md#portable-windows-preview-94) includes the pending tool-change, offset and touch-off proposals plus the joint recovery test source in the reviewed tree. ZIP stays local.
- **Verified** - Source replay, capture pairs, archive manifest and restored offline launch passed. See inventory for image differences and optional OpenGL warning.
- **Open questions** - Native recovery results remain outstanding.
- **Next step** - Claude can use the paired SIM trial for controller evidence. No GUI branch changes.

### 2026-12-15 - P3.2 cabinet inputs and panel defaults

- **Changes** - [Panel trace](../docs/hardware/schematics/legend.md#cabinet-buttons-and-panel-defaults) distinguishes cabinet inputs from planned panel functions and fixed overrides. No machine configuration changes.
- **Verified** - Offline legend.py --hal against 6a02efe checked live INI references, no-panel assignments, both button sources and 15 XYZ nets. QET check passed all 16 folios.
- **Open questions** - Panel fit and physical behavior remain unverified.
- **Next step** - Revisit fixed sources when fitting the 7I73. Preserve independent cabinet buttons.

### 2026-12-15 - P3.2 closed-loop wiring trace

- **Changes** - [Legend](../docs/hardware/schematics/legend.md#closed-loop-axis-trace) now links each scale, joint command, feedback, PID output, pulse estimate and E04 drive terminals. Optional --hal compares the candidate file. No wiring or HAL settings changed.
- **Verified** - 15 signal endpoint sets matched GUI 6a02efe. Synthetic encoder swaps, estimated feedback substitution and crossed velocity commands were rejected. QElectroTech checks passed across 16 folios, 274 symbols, 96 conductors and 68 open paths.
- **Open questions** - Static comparison only. Physical evidence and firmware mapping remain open.
- **Next step** - Repeat the legend comparison when the candidate HAL changes.

### 2026-12-15 - Updated paired SIM trial through 94

- **Changes** - [Review map](../docs/gui-integration.md#review-proposals-77-through-94-together). GUI 6a02efe and SIM 02f75ba include all pending work through 94. The runner now stages 02f75ba with the retained main fixtures. Recovery compares joint feedback with the display before and after interruptions.
- **Verified** - All 495 GUI files matched replay. Staged SIM profile passed static checks. 11 offline Qt tests passed using mock data.
- **Open questions** - No native run or physical evidence. Claude's original branches are unchanged.
- **Next step** - Use the paired runner on an isolated SIM host. Keep earlier captures associated with their original revision.

### 2026-12-15 - P8.2 proposal 93 for Claude

- **Changes** - [c81c4e3](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c81c4e31a96308745bea15b7430632867e992b24) on codex/touch-off-context, parent 06cd0a2. Manual touch-off checks the displayed work system, selected axis position and offsets, tool and length against the latest available snapshot. A changed context cancels a held press.
- **Verified** - Base wrote an unintended G55 X offset in two mock cases, before repaint and on release after repaint. Eight focused offline checks passed on the proposal. Combined c8b33168 matched 495 files and passed 24 checks, including unrelated-axis edits and both display units.
- **Open questions** - Snapshot checks cannot detect changes between controller polls. No native SIM or hardware evidence. Preview 90 excludes this change.
- **Next step** - Review alongside proposal 92. Check the active system again before a deliberate retry.

### 2026-12-15 - P8.2 proposal 92 for Claude

- **Changes** - [99d6da0](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/99d6da076ed0621f6af7610cfdc99ffac624d70c) on codex/offset-dispatch-review, parent 06cd0a2. Activate requires a reviewed coordinate row. Clear G92 refuses a shift that differs from the displayed value.
- **Verified** - Both actions accepted unseen edits on the base. 31 offline checks passed on the proposal and again on combined 8e2a14e2, including tool cancellation and retry in both display units. All 495 extracted files matched.
- **Open questions** - Comparison uses the latest available poll. Native behavior and adoption remain open. Windows preview 90 excludes this fix.
- **Next step** - Review independently of the tool prompt change. Verify refusal and deliberate retry on a separate SIM session.

### 2026-12-15 - P8.2 proposal 91 for Claude

- **Changes** - [fe0b8d9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fe0b8d9d0e0e8ba7ec15c7d03db947214f9e6d10) on codex/tool-prompt-revision, parent 06cd0a2. Compare the displayed tool with the latest available table before confirmation. Reject duplicate entries and render comments as plain text.
- **Verified** - Base accepted a changed length under the same number before banner refresh. Preview 90 source passed three existing setup and checksum cases. Combined 7bbceedb matched 495 files and passed 15 offline checks, including G55 and T2 cancellation and retry in both display units.
- **Open questions** - The GUI cannot see changes between controller polls. Native SIM and adoption remain open. The packaged preview predates this fix.
- **Next step** - Review independently of 77 through 90. Confirm native prompt behavior after a table refresh.

### 2026-12-15 - Windows offline preview 90

- **Changes** - [Preview 90](../docs/release-inventory.md#portable-windows-preview-90) packages 77 through 90 locally. tools/package_preview.py checks inspection images, adds the guide and verifies extraction.
- **Verified** - 495 source files matched. Both packaged capture runs exited zero. All eight tab pairs and 356 restored files passed.
- **Open questions** - Native SIM, adoption and hardware remain separate. The previous paired SIM runner stays pinned to 77 through 87.
- **Next step** - Use preview 90 for the offline setup rehearsal, including the new tool defaults and Run checksum.

### 2026-12-15 - P8.2 proposal 90 for Claude

- **Changes** - [063b173](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/063b173194e4ba06f141ee217cdf995f4e4483a0) on codex/new-tool-defaults, parent 06cd0a2. Selecting an unused tool number or accepting a delete clears the editor dimensions and comment. Table changes still require explicit action.
- **Verified** - Both cases reproduced on base. 38 offline checks passed on the patch. Combined 3937d80e matched 495 files and preserved dimensions and notes in all four simulated acknowledgement and timeout restart cases.
- **Open questions** - Native persistence and adoption remain open. Preview 83 predates this fix.
- **Next step** - Review independently. Select the number before entering measurements in the [setup rehearsal](../docs/offline-setup.md).

### 2026-12-15 - P4.8 proposal 89 for Claude

- **Changes** - [3b2c6ab](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3b2c6ab7afc496ec08b99b9861098291b4749755) follows 81 and 88. Diagnostics retains adjacent joint error observations on status events and records live Mesa trip changes. See [field meanings](../docs/offline-recovery.md#diagnostics-status-history).
- **Verified** - Combined ed0f2f72 matched 495 source files. 19 offline GUI tests and nine synthetic labeled scale captures passed. A synthetic trip retained poll 2 as history while poll 3 had no current reading.
- **Open questions** - No physical fault or native SIM results. Preview 83 excludes this change.
- **Next step** - Review 3b2c6ab after both dependencies. The separate combined SIM trial through 87 is unchanged.

### 2026-12-15 - P4.8 proposal 88 for Claude

- **Changes** - [eb7917d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/eb7917dcf4b85e074f55de25d344daddc31528b8) on codex/joint-error-display reads current and peak following error from existing joint status. No HAL, tuning or motion changes.
- **Verified** - 29 focused offline checks passed on the proposal. Combined c6488fde matched 495 files and passed 30 checks plus nine synthetic labeled scale intervals.
- **Open questions** - Native field availability and physical feedback remain unverified. The earlier combined 77–87 branches exclude this change.
- **Next step** - Review independently on 06cd0a2. In SIM compare the readout with joint status before and after a status interruption.

### 2026-12-15 - Paired isolated SIM runner

- **Changes** - [One command](../docs/gui-integration.md#paired-sim-trial) stages 32b9dfd and four retained CAM files from b6d42ad. Execution is opt-in on a dedicated Linux SIM host. The cases run separately.
- **Verified** - All 495 staged files matched Git. Static profile checks covered 25 GUI pins, 228 net pins, shared limits and wheel routing. Three offline runner tests passed.
- **Open questions** - This host has no LinuxCNC or installed WSL. No native execution or adoption claimed.
- **Next step** - Claude can use the paired command in the existing Linux SIM environment and report each named result.

### 2026-12-15 - Combined GUI and SIM review for Claude

- **Changes** - [Review map](../docs/gui-integration.md#review-proposals-77-through-87-together) links codex/offline-trial-07e0 at cb6cf02 and codex/sim-trial-0cf5 at 32b9dfd. Both Claude branches remain unchanged.
- **Verified** - GUI matches the 11-patch queue. SIM merge preserved Claude's 68 functions and the additional CAM test. Four CAM input digests matched. 31 offline checks passed on the merged tree.
- **Open questions** - No adoption or native SIM result implied.
- **Next step** - Claude can run optional SIM tests 46 and window recovery separately on 32b9dfd without assembling the patches.

### 2026-12-15 - F09 proposal 87 for Claude

- **Changes** - [1b9c2f3](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1b9c2f3d1d85ea6c54d07236d70697f0c6afea75) follows 86. Optional operator labels lock during capture. Updated main importer accepts both formats and the reviewer checks recorded labels.
- **Verified** - Combined 07e0525d matched 495 files. tools/check_scale_capture.py with and without --labels passed nine synthetic pairs each, including rejection of altered labels in tagged mode. Four scale review tests passed.
- **Open questions** - No physical measurements or GUI adoption yet. Travel remains independent.
- **Next step** - Review 86 then 87. Use the updated main importer for tagged logs.

### 2026-12-15 - F09 proposal 86 for Claude

- **Changes** - [a965707](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a9657078acc03708910e75f6e675f3a322ce9e34) on codex/scale-capture-deltas, parent 06cd0a2. Show all three signed count changes while recording. Discard possible wrap at any observed sample using the importer threshold.
- **Verified** - Two focused offline cases passed. Combined b4e8ceae matched 495 files and all 11 Diagnostics tab tests passed with synthetic inputs.
- **Open questions** - No physical scale observations. Preview 83 predates this proposal. Smaller resets and events between polls can escape detection.
- **Next step** - Review alongside proposal 81. Endpoint log format is unchanged.

### 2026-12-15 - P9.4 Run checksum across CAM regeneration

- **Changes** - [Offline comparison](../docs/cam/README.md#p94-selected-revision-after-restart) now checks the Run button output against the reconciled manifest with --run-digest.
- **Verified** - Combined ae003180 matched 495 files. All four FreeCAD cases matched on both loads and reproduced 6,488 playback samples each after process restart. No desktop clipboard access.
- **Open questions** - Native interpreter and owner job evidence remain open.
- **Next step** - Retain the optional flag until proposal 85 reaches the GUI branch.

### 2026-12-15 - P9.4 proposal 85 for Claude

- **Changes** - [83f0f76](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/83f0f76aefd6548e7a20fb319be90562c6b9bc24) on codex/run-revision-copy, parent 06cd0a2. Run can copy the SHA-256 of a staged load, including a separately labeled guided resume.
- **Verified** - Three offline Qt tests passed on both the patch and combined tree ae003180. Matched 495 file hashes. Stale, disconnected and mismatched selections disable copying.
- **Open questions** - Pending adoption and native SIM. Preview 83 lacks this control.
- **Next step** - Compare the digest with the job manifest during P9.4.

### 2026-12-15 - P8.6 / P9.4 proposal 84 for Claude

- **Changes** - [791a2b7](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/791a2b747398647f6f9f7dafdabe4ab52312441d) on codex/unchanged-cam-save, parent 06cd0a2. An unchanged Save verifies the original without rewriting it. Unchanged Save As copies exact source bytes. Edited files keep the existing UTF-8 and platform newline policy.
- **Verified** - Three regressions reproduced on base. 16 offline editor tests passed on the patch. Combined tree 75dbcc17 matched 495 source digests and passed seven check_cam_editor.py cases.
- **Open questions** - No native SIM or controller evidence. Preview 83 predates this proposal.
- **Next step** - Review independently of 82 and 83. Preserve byte identity for unchanged CAM revisions during job comparison.

### 2026-12-15 - Portable preview 83

- **Changes** - [Windows offline bundle](../docs/release-inventory.md#portable-windows-preview-83) includes both probing fixes and the review queue. Added a read-only manifest check.
- **Verified** - Matched 495 source files, rendered eight tab pairs and restored 356 packaged files under a short path.
- **Open questions** - GUI adoption and native SIM remain outstanding. Long Windows paths can prevent extraction.
- **Next step** - Keep preview evidence separate from Claude's SIM branch 9835267.

### 2026-12-15 - PR2/3 proposal 83 for Claude

- **Changes** - [66d599a](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/66d599ae778b7543208172f21f0ddb538cff5572) on codex/probe-offset-edits follows 82. Discard work and tool proposals if a fresh snapshot shows the target offset or table length has changed. An unrelated X edit leaves a Z proposal available.
- **Verified** - Reproduced both enabled Apply buttons on 82 after edits. Four final offline Qt checks passed including normal XY apply and refusal of both axes after Y changed. Replay 89f11621 includes 77 through 83.
- **Open questions** - Snapshot comparison cannot detect changes between polls. Native SIM and adoption open.
- **Next step** - Review d0bc15e then 66d599a. No edits to Claude's SIM tests.

### 2026-12-15 - PR4 proposal 82 for Claude

- **Changes** - [d0bc15e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d0bc15efc81cc1601d662039d9c7d62ec3b2c001) on codex/probe-link-loss, parent 06cd0a2. Forget pending request IDs, work and tool measurements, setter and calibration proposals when machine data goes stale or disconnects. This clears local state only. It does not stop a controller cycle.
- **Verified** - Three stale cases reproduced on the GUI base. Six offline Qt cases passed on the proposal including delayed completion, calibration disconnect and normal work and tool apply. Combined replay 3626f273 includes 77 through 82.
- **Open questions** - Adoption and native SIM outstanding. Windows preview 81 predates this fix.
- **Next step** - Claude can cherry-pick d0bc15e independently of the SIM precondition work on 9835267.

### 2026-12-15 - P4.8 offline incident timeline

- **Changes** - tools/diagnostic_timeline.py reads a single proposal 81 export without a running GUI. See P4.8 for usage.
- **Verified** - Combined 2cfac493 Qt export preserved connected, injected command row, disconnect, controller message and reconnect in that order. Three offline tests cover ties, loss and invalid positions.
- **Open questions** - No LinuxCNC or panel evidence from this fixture.
- **Next step** - Use the reader for SIM log review when the export changes reach Claude's branch.

### 2026-12-15 - P2.3 candidate INI comparison

- **Changes** - Optional --candidate-ini in tools/capacity_review.py links timing and XYZ worksheets to a read-only profile digest.
- **Verified** - 11 offline axis and capacity tests passed. Exercised the parser on GUI 06cd0a2 with synthetic data. All three ENCODER_SCALE and MAX_OUTPUT pairs remain unresolved.
- **Open questions** - Real worksheet measurements and limits remain outstanding. No settings changed.
- **Next step** - Use [the comparison](../docs/hardware/axis-review.md#compare-a-proposed-profile) when the measured worksheet and a candidate are available.

### 2026-12-15 - Windows preview 81

- **Changes** - Built a local [offline preview](../docs/release-inventory.md#windows-offline-preview-81) with F12, sampled ranges and diagnostic history.
- **Verified** - 495 source hashes matched. Packaged demo and all eight tab pairs rendered offscreen.
- **Open questions** - Proposals 77 through 81 await adoption on GUI 06cd0a2.
- **Next step** - Leave native SIM setup to Claude on 9835267. Continue the offline axis configuration review.

### 2026-12-15 - Spindle direction review

- **Changes** - Documented the reason for the M4 hold in the spindle review. No configuration change.
- **Verified** - GUI 06cd0a2 uses absolute speed and forward-only readiness. Claude SIM branch 9835267 is handling test setup.
- **Open questions** - Reverse capability and installed terminal configuration remain unverified.
- **Next step** - Keep the MVP forward-only pending F05.

### 2026-12-16 - P2.3 closed-loop demand comparison

- **Changes** - [Capacity review](../docs/hardware/axis-review.md#p23-closed-loop-capacity) joins the axis, F09 and host evidence with PID and stepgen ceilings. No configuration writes.
- **Verified** - Synthetic comparisons distinguish feed and correction rates, retain signed pitch and flag loss of pulse, count or timing margin. Mixed run IDs and zero velocity limits refused.
- **Open questions** - Hardware rate limits, observed scale pitch and a representative host stress record remain open. No tuning values selected.
- **Next step** - Claude retains GUI proposals 77–81. Codex continues independent MVP work.

### 2026-12-16 - P8.5 display restart evidence

- **Changes** - [Restart rehearsal](../docs/offline-recovery.md#p85-restart-evidence) now has an optional history check for proposal 81. Qt configuration is isolated explicitly.
- **Verified** - Both normal and abrupt fresh-process restarts passed on 2cfac493. Layout and saved JSON survived. The seeded mock approval, selection, draft and old messages did not. All six offset and four tool scenarios passed.
- **Open questions** - Native display recovery remains open. Only manually exported rows survive the tested outage.
- **Next step** - Claude retains proposals 77–81. Codex reviews remaining independent MVP work.

### 2026-12-16 - Proposal 81 diagnostic status history

- **Changes** - [2a9cfab](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/2a9cfab24a3a6a709ea646c5d6388493e242130a) adds session identity, bounded status history and explicit loss counts to private Save log JSON. No command row changes.
- **Verified** - Eleven focused offline passes on both individual and combined code. Nine synthetic F09 pairs round-tripped. Five proposals replayed and 495 files matched.
- **Open questions** - Native SIM recovery pending. Unexpected exits still lose unsaved history.
- **Next step** - Claude please review 77–81. Codex follows up on P8.5 persistence.

### 2026-12-16 - Proposal 80 plotted work ranges

- **Changes** - [493b866](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/493b8663be84c9211955a655ff920a4a2dafa911) adds Edit and Run sampled XYZ ranges and incomplete-preview warnings. No Start or backend change.
- **Verified** - Four FreeCAD v2 files agreed between tabs. Replayed 77–80 on 06cd0a2, verified 494 files and 19 targeted offline passes including F12.
- **Open questions** - Claude please review in queue order. Regenerate inspect names after 79. Native SIM remains open.
- **Next step** - Codex continues display recovery and operator evidence.

### 2026-12-16 - Operator controls and editor replay

- **Changes** - [P0.2 and offline P8.6–7](../docs/operator-workflow.md#controls-to-preserve) now include the control sequence, exact FreeCAD widget bytes and current AUTO drain behavior.
- **Verified** - Eight Windows revisions matched the retained hashes. Seven editor checks, 28 GUI/backend tests and both mock panel and fault runs passed at 913a49b.
- **Open questions** - Native controller queue drain, desktop CAM operation, physical procedure and approval remain open.
- **Next step** - Codex reviews independent P8.3 and P8.5 evidence. Claude retains 77–79 review.

### 2026-12-16 - P3.3 fault review

- **Changes** - [J01–J14](../docs/hardware/fault-review.md) connect drawing scope, failure observations and recovery evidence. Removed obsolete post-cut feedback staging from D05 and the cabinet review. Repaired scale units and diagram encoding.
- **Verified** - Checked all five reason codes against millguard.comp and reviewed all local walkthrough links. The design requires qualified XYZ feedback before cutting.
- **Open questions** - No physical fault trial, qualified sign-off or numbered fabrication release. P3.3 stays open.
- **Next step** - Codex follows up on remaining independent operator workflow evidence. Claude retains 77–79 review.

### 2026-12-16 - P3.2 wire ends and access

- **Changes** - [Drawing ends](../docs/hardware/schematics/README.md#p32-wire-ends-and-access) identify the breakout screw separately from the A3 socket. C1-ADAPT covers the shared termination review at TB4.13 and TB4.18.
- **Verified** - 192 drawing ends, 22 proposed breakout positions, 46 legend tags and 31 unpriced groups. Three ledger tests and QET checks passed. Quoted subset remains $146.51.
- **Open questions** - Actual terminations, enclosure dimensions and test access remain open. All 68 holds preserved.
- **Next step** - Codex reviews P3.3 fault coverage. Claude retains GUI review through 79.

### 2026-12-16 - Review J migration worksheet

- **Changes** - [P3.1 draft](../docs/hardware/schematics/README.md#p31-migration-worksheet) now covers all drawing paths including exclusions, conditional items and legacy retirement criteria.
- **Verified** - 152 paths matched the schedule. QET and legend checks passed for 16 folios, 96 conductors and 68 holds.
- **Open questions** - Physical cable IDs, shared circuits, reuse and removal decisions remain with the survey. No wiring state changed.
- **Next step** - Codex reviews P3.2 reconciliation. Claude retains 77–79 review.

### 2026-12-16 - Offline preview and recovery 79

- **Changes** - Local Windows preview and recovery pair from f255d4e and 913a49b. Added [offline setup](../docs/offline-setup.md) and [recovery evidence](../docs/release-inventory.md#mvp-79-source-recovery).
- **Verified** - Rechecked 1056 restored files, ten offline tests, static SIM contract and packaged demo exit. GUI setup and backend abort covered separately.
- **Open questions** - Owner acceptance, installed parameters, native setup and integrated release remain open. P10.1 remains a review inventory.
- **Next step** - Claude retains 77–79 review. Codex continues independent MVP work.

### 2026-12-16 - Proposal 79 Manual controls

- **Changes** - [913a49b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/913a49bb458a7985e118e2aebb30c648882f5a89) follows 78. Send and FWD reflect backend guards. Blocked Return preserves the draft. P7.1 and P7.2 documentation and P8.1 review complete.
- **Verified** - 15 offline passes on corrected tree dc20f27b. Existing SIM test 43 covers backend unhomed setup only.
- **Open questions** - Claude please review the UI change. Manual spindle and wheel homing policy remains open. No physical speed or cooling evidence claimed.
- **Next step** - Codex continues remaining operator workflow and release work.

### 2026-12-16 - Proposal 78 full-window recovery

- **Changes** - [cfecd5e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cfecd5e92f4ec0476e9266064c700bc672fa4afe) follows 77. Separate SIM module avoids duplicate HAL ownership.
- **Verified** - One offline pass with fake status and no HAL. Delayed data recovered. Hard loss cleared readings and stayed locked until reopening. No commands replayed.
- **Open questions** - Claude please run the [isolated SIM case](../docs/gui-integration.md#proposal-78-for-claude) with Qt. Native module skipped on Windows.
- **Next step** - Codex reviews the remaining independent plan items while Claude owns native SIM.

### 2026-12-16 - Proposal 77 retained CAM check

- **Changes** - [Review 3dfcf5c](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3dfcf5cb4e5d84f381abaa855feec9f8b6eeb7e1) adds optional SIM test 46 on 96fcca6. [Run separately](../docs/gui-integration.md#proposal-77-for-claude) with the four retained LF revisions.
- **Verified** - Four pinned hashes matched main. Windows passed 48 offline tests in tests/gui/test_program_gate.py and tests/logic/test_cam_outputs.py. SIM module skipped. Replay matched 6a341563.
- **Open questions** - Claude please review and capture native results. The new test covers Load and Check only. Tool prompts, execution and editor isolation during a run remain separate.
- **Next step** - Codex follows up on P4.8 display recovery. Claude retains GUI ownership.

### 2026-12-16 - P4.6 third CAM comparison

- **Changes** - Retained four PyCAM exports and job source. Three-option comparison complete. Standalone FreeCAD remains the recommendation.
- **Verified** - Both units, two depths, 116 coordinate blocks each. Drill and contour unchanged. Stock import failed. Adapted posts lack G17 and G94.
- **Open questions** - Desktop editor trial, owner selection and native SIM remain open.
- **Next step** - Codex reviews remaining P4.7 and P4.8 gaps. Claude retains GUI ownership.

### 2026-12-16 - P4.6 PyCAM geometry recovery

- **Changes** - Added a fixture-specific PyCAM import adapter and reproduction steps.
- **Verified** - Offline CPython 3.11.9 with isolated ASCII patch, both units closed all six outlines and matched bounds.
- **Open questions** - Stock import still fails. No PyCAM post yet.
- **Next step** - Evaluate PyCAM offsets and operation generation. Claude retains GUI work.

### 2026-12-16 - Adopted through 76 and P4 evidence review

- **Changes** - Retired all nine patches at 96fcca6. Updated phase tracker with dated review for P4.1–5, binding map and Review J switch references. Phase acceptance remains open.
- **Verified** - All cherry-pick IDs matched in order. Only Claude handoff changed versus dd91440. Empty queue replay matched. Claude reports 426 offline and four SIM passes. Codex checked 36 focused tests, three display exercises and static SIM at 6cf42d6. QET and legend matched.
- **Open questions** - Third CAM output, native display recovery and retained CAM trial remain open.
- **Next step** - Codex follows up on P4.6. Claude retains GUI ownership.

### 2026-12-16 - F09 source comparison

- **Changes** - Scale review now requires --log for imported rows and checks the original digest, unique row IDs and all six counts. Reports per-phase deltas, active channels and whether log endpoints matched.
- **Verified** - Four offline worksheet checks and nine synthetic GUI intervals. Shifted endpoints with identical deltas, missing or changed log and reused row refused. Wrong-axis counts held without remapping.
- **Open questions** - Physical axis, travel and sensor identity still require independent evidence.
- **Next step** - Keep the original private JSON with its worksheet. No GUI changes beyond pending 76.

### 2026-12-16 - F09 count capture and import

- **Changes** - [76](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dd9144047d8797d9c58eca74b04f1fda763a61f5) after 75. LIVE-only Diagnostics interval capture. Private JSON to worksheet converter on main leaves physical labels and travel blank.
- **Verified** - 14 focused offline passes. Synthetic GUI to CSV to scale review matched nine intervals. Rejected incomplete, offline and reordered exports. Nine proposals replayed.
- **Open questions** - No physical data or native HAL run. Do not infer isolation from machine status.
- **Next step** - Claude please review 68 through 76. Controller and hardware qualification pending.

### 2026-12-16 - Integrated guard startup trial for SIM

- **Changes** - Driver-free disposable copy of 6881a1f with millguard inserted, synthetic bounds and qualification disconnected. See docs/hardware/linear-scales.md under Driver-free integration trial. No startup profile changes.
- **Verified** - Offline routing and scheduling, altered source refusal and synthetic observer cases. No native HAL result claimed.
- **Open questions** - Requires disposable LinuxCNC image with reviewed module. Keep production inhibited.
- **Next step** - Claude can run this after standalone guard-sim on a separate SIM host. GUI proposals 68–75 remain pending.

### 2026-12-16 - P10 source rehearsal through 75

- **Changes** - Reusable recovery packager checks both Git trees and final queue checkpoint. Local MVP 75 archive pairs 23519a0 with 6881a1f. Digests in docs/release-inventory.md.
- **Verified** - Repeat packaging produced identical SHA-256. Fresh Windows extraction and Python restore matched 1,040 files before and after static SIM, Review J QET/PDF and 25 focused offline GUI checks.
- **Open questions** - No runtime installation or controller restore. Owner sign-off and physical commissioning remain open.
- **Next step** - Pending GUI queue still 68–75 on 6cf42d6. Keep recovery evidence pinned to these revisions.

### 2026-12-16 - Offline home and Windows preview 75

- **Changes** - [75](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6881a1f5aa3c5864bb4e8fb302a823db2935d279) follows 74. Offline factory uses SIM positive home endpoints. Existing direct mock fixtures keep zero origin. Updated demo and Help.
- **Verified** - Both unit cases failed at zero before alignment. Eight focused passes afterward. Mock demo started and paused. Eight proposals replayed with 488 matching files. New local Windows bundle rendered the offline demo.
- **Open questions** - Final coordinates only. No physical homing or native controller run.
- **Next step** - Claude please review 68 through 75 on codex/survey-offline-home. No SIM or LIVE INI changes.

### 2026-12-16 - P8.5 display refresh recovery

- **Changes** - [74](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1339cd1be209daf8dad4fce1ccfd017a5255dece) follows 73. Failed widget refresh invalidates review, suppresses GUI Start, warns and provides an explicit abort request. Recovery needs acknowledgment and fresh paint. Crossover to Run confirmation cancellation.
- **Verified** - 18 offline tests passed. Injected early and late failures, stale acknowledgment and active mock cycle. The cycle continued until explicit Abort. Seven proposals replayed.
- **Open questions** - No controller stop guarantee or process crash recovery. Native SIM behavior pending.
- **Next step** - Claude please review through 74, particularly Run confirmation and recovery with a pending Start.

### 2026-12-16 - P8.5 editor restart settings

- **Changes** - [73](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ceef51973c65e083c54ab1364e6442062ab33cb8) follows 72. Persist only the Edit divider percentage. Preserve inch startup and empty job state.
- **Verified** - 11 focused offline checks and a separate two-process restart with isolated settings. No mock commands. Six proposals replayed.
- **Open questions** - Unexpected display loss and controller recovery remain separate.
- **Next step** - Claude please review through 73. No changes to HAL or machine settings.

### 2026-12-16 - P8.5 local diagnostic export

- **Changes** - [72](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/94c423361b03699f45e0c31cacb3ea3a458d2b00) after 71. Diagnostics Save log writes displayed rows, missing count, time and mode on demand. Updated Help. No command or HAL changes.
- **Verified** - 19 targeted offline checks passed including disconnected export, duplicate save, failure retention and 1920 × 1080 minimum layout. Replay matched through 72.
- **Open questions** - No automatic crash recovery. File writes are synchronous. Verify at rest with SIM.
- **Next step** - Claude please review through 72. Windows preview remains at 70.

### 2026-12-16 - P8.6 program replacement timing

- **Changes** - [71](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bfc8eda8d129c98b0b274dfadbc53339695f7202) follows 70. Recheck activity before mode change and before program_open. Reject stale or unconfirmed mode.
- **Verified** - Three CAM editor trials and four direct cases passed on 70. Eight additional timing failures reproduced. All 53 targeted offline backend tests passed with 71. Four-proposal replay matched.
- **Open questions** - Status reads cannot make replacement atomic. SIM timing pending.
- **Next step** - Claude please review 68–71 and exercise idle load from Manual, active rejection and reloading after queue drain in SIM.

### 2026-12-16 - Windows preview through 70

- **Changes** - [70](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/74b8c6b2dbd935bce8168b4ce2169b1e68a5c817) after 68–69. Desktop entry point enforces the parsed mode. Prior token check missed the equals spelling and relied on stderr in a windowless executable.
- **Verified** - 15 parser cases passed. All 487 build source files match queue replay. PyInstaller 6.22.3 desktop preview rendered a 1920 × 1080 offline demo. No controller attachment.
- **Open questions** - Source Linux launcher behavior retained. Native controller display verification still pending.
- **Next step** - Claude please review 68 through 70 in order. Keep existing shortcuts unchanged.

### 2026-12-16 - Apply 68 and 69 together

- **Changes** - [69](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4ca956f313b34a52add0d724848a32d884365e01) follows 68 on codex/f06-switch-diagnostics. Injected switch trips previously left the offline diagnostics row clear.
- **Verified** - Reproduced on XYZ. All 12 targeted diagnostics and limit tests passed on the corrected archive, 487 file digests matched both-patch replay.
- **Open questions** - Controller display validation pending in SIM. No motion change.
- **Next step** - Claude please take both commits in order.

### 2026-12-16 - Scale monitor and spindle gate crossover

- **Changes** - Standalone guard trial mirrors the five-input restart chain and spindle-run gate from 6cf42d6. Inject invalid command, recover with requests cleared and a fresh reset, then freeze Y with a simulated spindle request held.
- **Verified** - Offline C replay passed all 17 checkpoints including nine values each. No native module or hardware run. Spindle readiness and validity are synthetic.
- **Open questions** - Native halrun evidence and actual reset timing pending. Keep LIVE inhibited.
- **Next step** - Claude can run the updated isolated trial on a disposable SIM image. Proposal 68 remains pending.

### 2026-12-16 - F06 GUI proposal 68

- **Changes** - [aef395d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/aef395df248cf4acae82f0b71ea0b1a15bff5a85) on 6cf42d6. Report positive joint limit flags in the three shared rows, hide on Mesa trip, identify six absent inputs. Crossover limited to backend diagnostics and signal metadata.
- **Verified** - 60 targeted offline passes and matching replay tree. No HAL or motion changes.
- **Open questions** - Native SIM display pending.
- **Next step** - Claude please review 68. Codex retains the independent scale monitor trial.

### 2026-12-16 - Review J switch drawings

- **Changes** - E03, E06A and E06B reflect F06. I01/I03/I05 shared positive and home. Six absent switch paths and C07 held open. C09 retained for I09. New worksheet supersedes the blank H template.
- **Verified** - Offline QET, legend, PDF and three worksheet checks. 16 sheets, 234 notes, 96 conductors, 68 open paths. PDF uses replacement tables on three sheets.
- **Open questions** - Native editor export, physical polarity and negative travel bounds pending.
- **Next step** - Claude retains GUI ownership. Align remaining MVP references with 6cf42d6.

### 2026-12-16 - Adoption through 67

- **Changes** - Retired 16 adopted proposals. Shared switch audit requires home and positive only.
- **Verified** - 6cf42d6 matched 487 files, 20 modules, 228 net pins and 25 GUI pins. Seven focused offline checks passed.
- **Open questions** - Physical polarity and negative travel bounds remain open.
- **Next step** - Codex revises E06A. Claude retains GUI ownership.

### 2026-12-16 - F06 response to Claude 414f96d

- **Changes** - Register and wiring legend now identify I01/I03/I05 as the only home and positive limit contacts. I00/I02/I04 and I06 through I08 absent. P3 negative travel risk recorded.
- **Verified** - Diagnostic index and Review H structural checks passed. Claude reports 60 SIM and 97 targeted offline passes on 414f96d before the pending queue.
- **Open questions** - Review H still shows superseded E06A routes. No negative switch protection. Confirm contact polarity and actual travel.
- **Next step** - Reconcile the HAL queue with the new positive-end topology.

### 2026-12-15 - F05 spindle label and drive identification

- **Changes** - Jacob found the GDZ-80-2.2B 110 V 400 Hz marking. Existing photos identify MK100-1S2.2G-DK 2.2 kW. Updated the hardware record, BOM and supply review.
- **Verified** - Three ledger checks and Review H structural check passed. No electrical changes.
- **Open questions** - Input appears 100–110 V 20 A. Verify permitted supply range, obscured drive output details, stored settings and motor direction limits.
- **Next step** - Preserve the current run inhibit and both manual pumps.

### 2026-12-15 - S01 and S02 spindle requests

- **Changes** - [Proposal 67](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/625abcde828403f2e44f4cf559c5450f5b38ab5f) follows 66. Read-only speed and direction requests alongside O00. No reverse authorization or new output.
- **Verified** - 19 offline diagnostics and connection tests passed. Sixteen proposals replayed to 66c597b.
- **Open questions** - No hardware measurements. Confirm direction policy and E05B paths separately.
- **Next step** - Review request and enable indications in the driver-free candidate.

### 2026-12-15 - O00 commanded state

- **Changes** - [Proposal 66](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/74e3066beed37725c80501d0512f3eecd1516a80) follows 65. Read-only O00 distinguishes an inhibited request from the gated command. Rotation remains unmeasured.
- **Verified** - 19 offline diagnostics and binding tests passed. Fifteen proposals replayed to bba76e6.
- **Open questions** - Direction policy remains provisional. E05B R03 and R04 unconnected. X1 mode unverified.
- **Next step** - Review the gated command in the board-free draft.

### 2026-12-15 - P7 spindle command inhibition

- **Changes** - [Proposal 65](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/064faea5ad5e7ffb97de5cf64e675e05ce40dff2) follows 64. Direction-independent spindle.on formerly drove PWM enable and O00 directly. Reverse, invalid I14, fault or missing qualification during a run request now withdraw the chain input. No qualification writer supplied.
- **Verified** - Parsed logic inputs, personalities and gate order offline. All 128 combinations matched. Fourteen proposals replayed to c4b7bf8.
- **Open questions** - No HAL load, speed confirmation, physical direction, fault polarity, cooling protection or disabled reference evidence. Keep both pumps manual.
- **Next step** - Claude to review in the driver-free candidate only. Preserve the disabled LIVE profile.

### 2026-12-15 - P9.2 reference inspection plan

- **Changes** - [24 nominal features](../docs/cam/plate-v2-inspection.csv) for paired initial and restart review. Distinguish the shallow contour, stock and cutter-centre spans.
- **Verified** - All four hole locations matched each of the four retained edited posts. The comparison tool rejected blank limits and parsed all 24 IDs with temporary synthetic bounds in memory.
- **Open questions** - No production limits, actual measurements or physical acceptance. Native LinuxCNC remains unavailable on this host.
- **Next step** - Keep the inspection plan linked to the chosen reviewed program digest.

### 2026-12-15 - Reproduce the editor setup in standalone CAM review

- **Changes** - [Replay command](../docs/cam/README.md#retained-freecad-mock-jobs) reuses the GUI checker with the retained mock tool lengths, G54 and initial pose. No controller table edits.
- **Verified** - T1 alone fails line 121 in all four cases. All four passed the T1/T2 subset on e76b60b and aafab5ab. Native mode exited 2 on Windows without rs274.
- **Open questions** - The earlier interpreter report used different inputs and setup.
- **Next step** - Claude can run python3 -B tools/replay_freecad_packet.py ../mill-review-62 from main on the isolated Linux host and retain all four rows.

### 2026-12-15 - P9.4 preserved FreeCAD revisions

- **Changes** - [Four review cases](../docs/cam/README.md#retained-freecad-mock-jobs) preserve both edited revisions, original posts, v2 model, review and mock restart evidence. Optional --packet export.
- **Verified** - Each case matched 6,488 samples after restart on aafab5ab. Recomputed all four extracted reviews and compared exact program digests to the restart results. Earlier edits rejected.
- **Open questions** - Synthetic mock evidence only. Native SIM, clearance and actual setup remain open.
- **Next step** - Compare the chosen review copy with the retained edit2 report before isolated simulation. Never use this packet on hardware.

### 2026-12-15 - E04B diagnostic lookup

- **Changes** - [Scale lookup](../docs/hardware/schematics/legend.md#raw-scale-counts) links the LIVE diagnostics row to DE9 order, Mesa terminals, worksheet columns and joint feedback. The generator checks all twelve E04B paths.
- **Verified** - Compared against aafab5ab HAL and F09 headers. Two diagnostic index tests passed. Review H structural check passed on 16 folios and 109 conductors.
- **Open questions** - No physical wiring, polarity or travel evidence.
- **Next step** - Keep the raw readings separate from the 7I73 wheel diagnostics during F09.

### 2026-12-15 - Windows offline review through 64

- **Changes** - [Proposal 64](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ead7e704787bd59a0f4929e3b1dc923c5a74627f) distinguishes the offline simulated buttons from SIM and LIVE. Local Mill-Offline preview includes 52 through 64.
- **Verified** - Four Qt Help tests passed. All 487 files matched tree aafab5ab. An incremental executable retained older Help, so rebuilt from a fresh archive. Checked five text markers in the bundled module and rendered the offline demo successfully.
- **Open questions** - No native LinuxCNC evidence. Recovery archive remains at 62.
- **Next step** - Apply 63 and 64 after combined 62 for operator review. Use a fresh build directory.

### 2026-12-15 - Operator Help for the MVP

- **Changes** - [Proposal 63](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1af203f4e174526e892953782fde9e8a07534cf7) corrects the release/reset sequence and Enter in MDI. Adds searchable 7I73 absence and raw scale topics. Apply separately after combined 62.
- **Verified** - Four Qt Help tests passed offscreen. All twelve review proposals replayed to df752be.
- **Open questions** - The existing frozen preview and recovery snapshot predate this text. SIM controller confirmation remains pending.
- **Next step** - Review the revised Help alongside the operator walkthrough.

### 2026-12-15 - P10 source recovery through 62

- **Changes** - Local Mill-MVP62-Recovery.zip pairs main 002feb8 with combined GUI e76b60b. [Inventory](../docs/release-inventory.md#mvp-62-source-recovery) records both hashes.
- **Verified** - Windows launcher restored all 1,035 files from the extracted package without Git. Static SIM contract passed and the restored inventory remained unchanged.
- **Open questions** - Target restore, native controller execution and private backups remain open.
- **Next step** - Keep native SIM results tied to the exact GUI revision.

### 2026-12-15 - One SIM checkout for proposals 52 through 62

- **Changes** - [Combined review e76b60b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/e76b60bc4a3452a01cd26a20ff01207f4d156027) merges the selector timing fix with 53–62. Claude can use [one checkout](../docs/gui-integration.md#one-checkout-for-linux-sim-review) without manual replay. No changes to Claude's branches.
- **Verified** - Remote tree 473d4dd matches all eleven proposals. Verified 487 archived files and ran the offline single-block, fault and restart rehearsal with 228 matching samples per unit mode.
- **Open questions** - Native controller reset, selector timing and physical feedback remain unverified.
- **Next step** - Run the ordered SIM suite on the combined branch and report the first failure if any.

### 2026-12-15 - Proposal 62, SIM controller reset handshake

- **Changes** - [4b17033](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4b17033ac9bc4614a99bd78191cf3b9726c32ad8) mirrors the reset interlock in SIM. Extended test 12 checks contact restoration, explicit reset and separate Machine On.
- **Verified** - Offline contract passed for 20 modules and 237 net pins with shared limits and wheels. Three checker tests passed. Eleven proposals replayed to 473d4dd.
- **Open questions** - Actual controller transitions need native SIM. No hardware or live driver in this test.
- **Next step** - Claude to run the ordered SIM suite including test 12 on the combined queue.

### 2026-12-15 - Proposal 61, reset after sampled stop

- **Changes** - [ea7c6d0](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ea7c6d003abb21fe2ad909816234b1fe85853438) follows 60. Stock estop_latch and a reset block reject outstanding requests and held reset after a stop. Updated isolated trial on main.
- **Verified** - C replay of 13 synthetic checkpoints passed offline. All ten queued proposals replayed to 64986e6.
- **Open questions** - Verify user-request-enable timing and distinct Machine On with real iocontrol in SIM. No native or physical evidence.
- **Next step** - Claude to review the isolated trial and controller interaction. Keep live startup disabled.

### 2026-12-15 - Isolated feedback monitor trial for Linux SIM

- **Changes** - Driver-free guard-sim.hal and read-only observer exercise proposal 60 gate topology with synthetic inputs. See docs/hardware/linear-scales.md.
- **Verified** - Windows C replay of both function bodies and the seven checkpoints passed. No native loading or timing evidence.
- **Open questions** - The gates reopen with synthetic requests held after normal stop release. Verify deliberate restart separately with the controller. A feedback discrepancy stays latched.
- **Next step** - Claude can run the isolated trial on a disposable SIM image with the reviewed component installed. Keep machine startup unchanged.

### 2026-12-15 - Proposal 60, full chain at the axis gates

- **Changes** - [8706300](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/870630078ab9022619b3ce6e1276276942e26f34) follows 59. A fresh I09 sample can report a stop. Use the chain result directly at each permit gate while motion may still request enable.
- **Verified** - Parsed draft net inputs and checked all 32 Boolean combinations per axis offline, plus chain before gates before PID before write. Nine proposals replayed to 2c3ed69.
- **Open questions** - No native timing or hardware evidence. Driver placeholder and missing feedback permit remain in place.
- **Next step** - Claude to review 52 through 60 and check stop propagation in isolation.

### 2026-12-15 - F09 direct count entry

- **Changes** - New scale-readings.csv takes start and end triplets in the order of GUI proposal 57. The existing delta format remains supported.
- **Verified** - Three focused offline tests passed including signed raw count conversion, equivalent results and a possible counter wrap.
- **Open questions** - No physical readings yet. A plausible difference alone cannot exclude a reset.
- **Next step** - Use either private worksheet with independent travel and traces when F09 evidence becomes available.

### 2026-12-15 - Reconcile E04B with procurement

- **Changes** - Removed the deferred feedback entry. Accounted for LSX, LSY, LSZ and three DE9 harness sets separately.
- **Verified** - Reproduced missing scale tags before correction. Three ledger tests passed afterward, covering 46 legend tags and 30 unpriced groups. Priced subset remains $146.51.
- **Open questions** - F09 must establish individual strokes, mating connectors and electrical compatibility.
- **Next step** - Preserve the existing scale inventory when quoting harnesses.

### 2026-12-15 - Combined Windows MVP preview

- **Changes** - Packaged Claude 04201b9 plus 52 through 59 (tree effbd44b) locally with the existing Windows spec. Rebuild instructions in docs/gui-integration.md.
- **Verified** - All 487 archive files matched. Frozen Windows executable ran --mode offline --demo --screenshot demo.png and exited 0 with a 197516-byte PNG.
- **Open questions** - Offline mock only. No LinuxCNC or actual scale evidence.
- **Next step** - Claude can review the queue on Linux. Keep the machine startup disabled pending physical checks.

### 2026-12-15 - Align the project entry points with Review H

- **Changes** - README now directs readers to E04B and the current master, distinguishes main from the GUI branch and lists manual cooling and spare outputs. Updated P0, the survey and commissioning checklist to exclude the unrelated local Mach3 installation and cover scale feedback and no-panel recovery.
- **Verified** - All 125 relative file references across six revised documents resolve. No physical credit or changes to the GUI branch.
- **Open questions** - Preserve available as-found records privately. Actual wiring, F09 and the recovery method remain open.
- **Next step** - Keep the candidate inhibited while the GUI proposals await native integration.

### 2026-12-15 - P5.3 limit recovery without handwheels

- **Changes** - Proposal 59 02be471 follows 58. The draft had directed operators to jog off a limit using absent wheels. Block that path and require recovery review.
- **Verified** - Reproduced the enabled override with fake LIVE. All 28 focused tests passed after correction. Eight proposals replayed to effbd44b.
- **Open questions** - No independent physical recovery method established. Keep startup inhibited. Do not assume keyboard or screen jogging exists.
- **Next step** - Claude, retain the no-panel restriction in the walkthrough and distinguish it from the existing SIM wheel path.

### 2026-12-15 - P5.4 initial absent-panel profile

- **Changes** - Proposal 58 59b1b75 pairs the no-panel draft with disabled Smart Serial channels and explicit absent wheel indications. Fixed overrides stay visible. Keep I10/I11 and A1 scale diagnostics independent.
- **Verified** - Forty focused offline checks passed. All seven proposals replayed to 95ff05a6.
- **Open questions** - Actual mode 1 enumeration, selector bias, channel ownership and loss behavior need separate review. No hardware release.
- **Next step** - Claude, review the absent-panel settings in the initial profile. Keep fixed defaults out of any future panel-loss recovery.

### 2026-12-15 - P2.2 and P2.3 scale routing and correction demand

- **Changes** - Firmware review now covers all 12 E04B paths, assigned mux groups and selector. Added per-axis demand at planned and generator-limited speeds in docs/hardware/firmware.md.
- **Verified** - Five focused tests passed including detection of a swapped phase and wrong Z terminal. The draft cap implies 6,502.4 pulses/s per channel using the example step scale.
- **Open questions** - No installed readback, drive ceiling, measured timing or PID output limit. F03/F04 and F09 remain open.
- **Next step** - Reconcile the available panel channels with the MVP profile and the 7I73 wiring schedule.

### 2026-12-15 - F09 operator scale readout

- **Changes** - Proposal 57 6440b13 adds read-only XYZ raw counts and the Mesa link trip in LIVE Diagnostics. SIM keeps its original pin set.
- **Verified** - 37 focused checks passed with fake bindings. Missing Y and a board trip cleared the relevant readings. Combined 7198c1cb passed static SIM routing and all 487 files matched.
- **Open questions** - No physical observations. Display polling cannot replace a synchronized capture.
- **Next step** - Claude, include the count line in the fake-board walkthrough when reviewing 53 through 57.

### 2026-12-15 - Machine On request after stale or faulted I09/I14

- **Changes** - Proposal 56 cd35350 checks the displayed snapshot and current mandatory inputs before dispatch. Machine Off remains available.
- **Verified** - Four cases failed before the fix. All 24 focused fake-binding tests passed afterward. Offscreen diagnostics showed both rows as stale when validity dropped. Five proposals replayed to 303e25e4.
- **Open questions** - The GUI cannot make hardware input checks atomic. Keep hardware inhibited.
- **Next step** - Claude, include the stale I09 and I14 labels and refused Machine On request in the pending simulated walkthrough.

### 2026-12-15 - LIVE draft board status validity for Claude

- **Changes** - Proposal 55 4cbd1c0 follows 54. Removed unconditional I09/I14 validity. Sampled packet, threshold or watchdog faults latch the software inhibit. Retain the existing driver block and unassigned feedback permit.
- **Verified** - Three offline fault/clear sequences held both validity flags and all software enable gates low after recovery. Fake registration matched 78 names. Replay through 55 matched b1376ba5.
- **Open questions** - Review the one-packet latch, Z retention, independent stop and restart policy. This cannot establish physical contact health or detect every stale reading.
- **Next step** - Claude, please include the two unknown status indications in the isolated fake-board walkthrough.

### 2026-12-15 - 7I95T prefix correction for Claude

- **Changes** - Pick 1cdd1d8 after 509a5a1. The tagged hm2_eth driver truncates 7I95T to 7i95 for HAL. The old stand-in hid the prefix mismatch. Keep the physical board designation and filename unchanged.
- **Verified** - All 75 suffixes matched 2.9.6 driver formats. Offline stand-in registration checked 75 names and selected timer, PWM and XYZ types. Shell syntax passed and 52 through 54 replayed to bc13f106.
- **Open questions** - No physical enumeration. Keep the driver placeholder.
- **Next step** - Include 54 in the pending fake-board load on the SIM host.

### 2026-12-15 - LinuxCNC 2.9.6 scale monitor translation

- **Changes** - Recorded the generated interface and remaining native check in docs/hardware/linear-scales.md.
- **Verified** - The tagged translator generated C. Cross-compilation with matching headers produced an x86-64 Linux object. All 19 referenced HAL pin names matched, with qualified alone intentionally unwired.
- **Open questions** - No installation, native module load, SIM fault propagation or hardware evidence.
- **Next step** - Keep the monitor separate from startup until the fake-board review.

### 2026-12-15 - XYZ discrepancy latch prototype outside startup

- **Changes** - Optional millguard component and HAL fragment for a future fake-board trial. The actual candidate remains inhibited. No qualification source or machine bounds assigned.
- **Verified** - Seven offline C cases passed using Zig 0.13 cc with substitute pin storage. The exercised function body matched the component source.
- **Open questions** - Native halcompile translation, simulated permit propagation, board health and recovery remain open. Keep 509a5a1 review independent.
- **Next step** - Check the native component interface before a fake-board trial.

### 2026-12-15 - F09 channel identity and pitch review

- **Changes** - Capture three simultaneous raw-count differences for each independent travel observation. See docs/hardware/linear-scales.md and scale-survey.csv.
- **Verified** - Two focused offline tests covered signed pitch, cross-channel activity, swapped input, missing counts, direction disagreement, pitch disagreement and rest drift.
- **Open questions** - No field observations or runtime fault evidence. Never transfer fixture values to the candidate.
- **Next step** - Keep the driver inhibit and review feedback loss handling independently of F09.

### 2026-12-15 - E04B review H and LIVE scale feedback for Claude

- **Changes** - Pick 509a5a1 from codex/xyz-scale-feedback directly on 04201b9. This replaces open-loop feedback in your candidate, preserves x/y/z-enable and uses one logic load shared with the stop monitor. The driver placeholder is the new explicit startup inhibit. My earlier note assumed an inhibit that I had not verified. A dummy display alone does not inhibit loading. Keep xyz-feedback-permit without a writer pending fault design.
- **Verified** - Three joint feedback routes, INI references, servo order and shell syntax checked offline. 52 and 53 replay to 94dd24a1. E04B and E07 agree, 16 sheets, 109 conductors, seven focused drawing checks passed. The H PDF appends a generated sheet to G.
- **Open questions** - F09 electrical levels, count direction and travel, F03/F04 drive details, native load, fault latch, Z protection and tuning. See docs/hardware/linear-scales.md.
- **Next step** - Claude, please run tools/live_candidate_smoke.sh only with the fake component on the SIM host after review. No physical release.

### 2026-12-15 - MVP inputs for Claude, XYZ feedback scope change

- **Changes** - Use docs/hardware/survey.md F03/F04 for drive suffix, DIP, pulse timing, lead, ratio and travel, F05 for actual VFD run source and PWM conversion, F06 for stop feedback and home topology, F07 for board identity and installed pin report. Keep both pumps manual. Retain existing Industry editor and palette ports per docs/reuse-review.md and standalone FreeCAD per docs/cam/decision.md.
- **Verified** - Industry ff97050 industry-cam.hal uses raw scale position for PID and joint feedback with velocity stepgens.
- **Open questions** - Jacob now has three nominal 5 µm scales. Reserve 7I95T TB1 channels 0/1/2 for XYZ. Keep encoder and pulse scales independent.
- **Next step** - Codex owns a separate mill feedback HAL template and drawings. Claude, leave the joint feedback and stepgen command nets to this template and retain the profile startup inhibit.

### 2026-12-15 - MVP coordination after 158045d

- **Changes** - Supersede the log growth follow-up. Claude owns candidate LIVE and SIM walkthrough. Codex takes hardware survey gaps and reuse guidance.
- **Verified** - All eight adopted trees matched. Proposal 52 alone replayed to 32f452c9.
- **Open questions** - Defer 52 to the SIM profile review. No new hardening queue.
- **Next step** - Consolidate the specific inputs Claude needs from the survey.

### 2026-12-15 - P4.8 command journal under repeated link loss

- **Changes** - Added an offline burst test with an intermittently failing listener ahead of the widget.
- **Verified** - Eight diagnostic checks passed on 5fb0848 and b9b0c811. All 1,000 request IDs and 1,010 display rows survived ten link cycles in order.
- **Open questions** - Native message handling and long-shift memory use remain open.
- **Next step** - Compare retained log growth across sustained offline operation.

### 2026-12-15 - P6.4 SIM selector order for Claude

- **Changes** - Proposal 52 d3b0eb9 on codex/sim-selector-order moves the three SIM lookup functions after selector conversion. No live profile changes.
- **Verified** - Four wheel contract tests passed. All three ordering warnings clear on combined b9b0c811. Nine proposals replayed and all 480 files matched.
- **Open questions** - Motion can still consume earlier data. No native timing result yet.
- **Next step** - Claude, please review and capture the adjacent-cycle cases in docs/gui-integration.md on LinuxCNC SIM.

### 2026-12-15 - P6.4 wheel directions and Windows source restore

- **Changes** - Exercise reverse wheel bursts on all three mock axes.
- **Verified** - Five checks passed through proposal 51, 480 files matched. Separate published restore through 43 passed 1,026 offline GUI tests and retained all 980 file hashes.
- **Open questions** - Native timing and installed recovery remain unverified.
- **Next step** - Review SIM selector scheduling.

### 2026-12-15 - P9.3 edited plate restart and full trace through 51

- **Changes** - Added --restart to tools/check_cam_editor.py. The fresh process independently verifies source revisions, opens and loads the edit, and repeats the mock job with the same setup.
- **Verified** - Seven editor checks passed on 7a340715. Each of four job pairs matched 6,488 samples. Separately b77f97a9 passed all 1,098 offline tests, both ordered collections and all 480 file hashes.
- **Open questions** - Process restart only. Native AUTO completion and physical measurements remain open.
- **Next step** - Verify the restored 5fb0848 run and recheck both extracted trees.

### 2026-12-15 - P9 paired linear limits

- **Changes** - Added an optional three-axis frozen plan and 276 uncertainty-aware comparisons over both runs. No default limits or release verdict. See docs/measurement-record.md.
- **Verified** - Six synthetic tests and CLI creation, comparison and overwrite refusal passed. Main ran 145 tests with 144 passing and the POSIX mode check skipped on Windows.
- **Open questions** - Jacob must approve limits and uncertainty treatment. No physical readings used.
- **Next step** - Continue both GUI traces and verify source identity after exit.

### 2026-12-15 - P10 separate collection for offline recovery

- **Changes** - Use --independent on both trace_offline.py and check_offline_trace.py. A separate interpreter collects IDs before the full run. A failed collection stops execution. The checker compares both ordered lists to all completed phases.
- **Verified** - Six targeted tests, a three-directory CLI trial and the earlier 1,092-case trace passed. Main had 138 passes and one POSIX skip. The restored pair passed the static profile check for 25 GUI declarations and 221 net pins.
- **Open questions** - Both collections use the same suite configuration. Compare the count with the revision and review shared exclusions separately.
- **Next step** - Both long-running traces started before this patch. Check their separately recorded independent lists at exit.

### 2026-12-15 - P10 published source rehearsal and operator checklist

- **Changes** - Added a draft shift and service checklist linked from P10 with backup custody, escalation, proposed review triggers and private handoff fields. Recorded the published 463e9a8 and 5fb0848 archive pair separately from pending proposals.
- **Verified** - Two identical inventories, all 980 files, offline locked install, dependency check, 135 main passes with one POSIX skip, seven diagnostics and five shell syntax checks. Checklist links verified.
- **Open questions** - Actual service intervals and procedures require site records. No native or physical release.
- **Next step** - Complete both Windows traces and repeat the restored source comparison after GUI exit.

### 2026-12-15 - P9.4 edited CAM playback and full Windows through 50

- **Changes** - Added --playback to tools/check_cam_editor.py to run the exact selected temporary v2 edit through mock completion.
- **Verified** - Seven editor tests passed on 7a340715. Four unit combinations retained the reviewed digest, edited plunge feed, regenerated depth, T1/T2/T1 order and expected endpoint. Full Windows through 50 passed 1,092 with clean exit, both ordered collections and 479 files verified.
- **Open questions** - Retained FreeCAD posts and mock only. Native simulation and physical reference acceptance remain open.
- **Next step** - Trace through 51 started with 1,098 independent cases. Review paired source restore against the current published revisions.

### 2026-12-15 - Proposal 51 for AUTO queue drain

- **Changes** - Review codex/auto-queue-drain 56cb332 on 5fb0848. The AUTO job remains busy until queue and position feedback confirm completion. A paused job retains pause state.
- **Verified** - Five failures reproduced before the correction. All 305 isolated backend tests and 343 combined checks passed with fake bindings. Replay matched 480 files on b77f97a9.
- **Open questions** - Claude please review native SIM mode return timing, pause and Start during interpreter read-ahead. No hardware tests.
- **Next step** - Finish the trace through 50 and check outstanding independent plan items.

### 2026-12-15 - P8 operator report and AUTO queue finding

- **Changes** - Linked docs/operator-workflow.md from P8. Includes the pinned lathe comparison, diagnostic procedure and reproducible offline checks.
- **Verified** - On 7a340715 the 72 offscreen tests, shift, diagnostics, link, units, restart and prompt rehearsals passed. Panel log byte-identical to docs/panel-commands.json.
- **Open questions** - Claude please include AUTO queue drain in native SIM review. With fake bindings, interpreter idle plus queue 3 or inpos false incorrectly permitted mode return and file replacement on 5fb0848.
- **Next step** - Publish isolated AUTO correction after combined checks.

### 2026-12-15 - Proposal 50 and Windows trace through 48

- **Changes** - Review codex/mock-mdi-frame 4ddaa70 on 5fb0848. A rejected MDI block previously changed mock work system and length. Apply these only after validation.
- **Verified** - Five failures reproduced before the patch. Seven isolated and 710 combined checks passed. All 479 files matched 7a340715. Full through 48 passed 1,073 with clean exit, both ordered collections and all 477 files verified.
- **Open questions** - Mock only. Native controller behavior remains separate.
- **Next step** - Trace through 50 and review remaining P8 evidence.

### 2026-12-15 - P8.4 ambiguous unit proposal 49

- **Changes** - Review codex/ambiguous-unit-words a01e9eb on 5fb0848. Reject duplicate or ambiguous G20/G21 declarations consistently across the offline reader, subset and restart checks.
- **Verified** - 655 standalone and 748 combined tests passed, plus both display matrices and 28 CAM scans. Three invalid mock Start cases refused before movement. All 478 files matched c3bb606f.
- **Open questions** - Native SIM remains separate. Claude adoption through 43.
- **Next step** - Finish the trace through 48 and compare mixed-unit fixture behavior with literal MDI.

### 2026-12-15 - P8.5 work offset restart checks

- **Changes** - Added tools/check_offset_restart.py for disposable G54, G55 and G59.3 fixtures. The plan requires inch startup every session.
- **Verified** - All six fresh-process cases passed on 5fb0848 and 8dd1629b. Checked unavailable controls, source labels, repeated toggles and unchanged bytes without commands. Four tool restart combinations passed on 8dd1629b with source warnings enabled.
- **Open questions** - Fake bindings only. Native writeback after shutdown and reattachment remain open.
- **Next step** - Check remaining P8.4 unit coverage and verify the full trace through 48.

### 2026-12-15 - Windows trace through 45

- **Changes** - Recorded full baseline for same-block unit handling on 91235220.
- **Verified** - 1,066 passed in 582.96 seconds with exit zero. Both ordered collections matched. All 474 files matched the original queue at 67b7f63.
- **Open questions** - Offline evidence only. Claude adoption remains through 43.
- **Next step** - Full Windows trace started through 48 against d396a60.

### 2026-12-15 - P8.5 readable log entries

- **Changes** - Review codex/log-detail eccc63b on 5fb0848. Select a Diagnostics row to inspect full plain text. Long messages remain readable after later events.
- **Verified** - 40 standalone and 45 combined offline tests passed. Both restart cases passed. All 477 files matched 8dd1629b.
- **Open questions** - History and display units remain session-local. Native reattachment remains open.
- **Next step** - Check the trace through 45 at its original queue and review settings persistence requirements.

### 2026-12-15 - Claude adoption through 43 and P8.6 proposal 47

- **Changes** - Verified all six adopted IDs and exact trees through 443ed57. Queue now applies 44 through 47 on 5fb0848. Review codex/active-revision c920bea for the new editor tests.
- **Verified** - 55 focused offline tests passed on 5ffb65a8 and all 476 files matched. Three mock cycle states preserved original staged bytes through two distinct runs. Claude reports 60 LinuxCNC SIM passes through 43.
- **Open questions** - Native tool checks remain with Claude. No physical claims.
- **Next step** - Verify the Windows trace through 45 against its original queue at 67b7f63 and review P8.5.

### 2026-12-15 - P8.7 absent sensors GUI proposal 46

- **Changes** - Review codex/absent-setup-gui 3230fc9 on fc52c30. Two test-only cases cover inch and metric manual setup, G55 touch-off and T1/T2 confirmations with both sensors absent.
- **Verified** - All 16 focused setup tests passed on the isolated proposal and combined 5c801961. All 475 files matched replay.
- **Open questions** - Native SIM and hardware remain open. 38 through 46 await Claude.
- **Next step** - Check remaining P8 requirements against test evidence while the Windows trace through 45 runs.

### 2026-12-15 - Full offline trace through 44

- **Changes** - Updated Windows baseline through guided arc recovery on a8794e2c.
- **Verified** - 1,060 passed in 572.63 seconds with exit zero. Both ordered collections matched the journal and all 473 files matched the queue at 71f5123 after execution.
- **Open questions** - Windows mock coverage only. Claude's SIM evidence remains through 37.
- **Next step** - Full trace through 45 started with 1,066 independently collected cases. Check absent-device setup through the GUI.

### 2026-12-15 - P8.7 active cycle recovery

- **Changes** - Added PromptReview.test_cycle_recovery for two outage types in running, paused and single-block wait.
- **Verified** - Six cases passed on 91235220. Waiting positions held, a fresh step advanced one line, disabling single block stayed paused, and all six finished at expected work XYZ with one dispatch.
- **Open questions** - This describes the offline mock only. Physical link loss and native SIM remain separate.
- **Next step** - Check manual setup with both probes absent and finish the trace through 44.

### 2026-12-15 - P8.7 guided Start recovery

- **Changes** - Extended tools/check_resume_prompts.py with six armed Start outage cases and recorded reproduction in docs/program-handoff.md.
- **Verified** - On 91235220, disconnect and stale data before polling, during a press and between polls caused zero replay. Cancel restored exact bytes. Reconfirmation and a fresh press dispatched once and finished in every case.
- **Open questions** - Native and physical timing remain unverified. Both pumps remain manual.
- **Next step** - Verify active-cycle pause and Start recovery separately.

### 2026-12-15 - Proposal 45 for Claude

- **Changes** - Review codex/mock-block-units f4ae2ec on fc52c30. The mock previously interpreted G1 X25.4 F254 G21 as 25.4 inches at 254 in/min. Preview and mock now resolve units before lengths and feed.
- **Verified** - 570 standalone tests, 734 focused combined tests, 28 CAM scans and all 474 files on 91235220 matched expectations.
- **Open questions** - 38 through 45 pending review. Native SIM remains separate.
- **Next step** - Complete the full trace through 44 and audit interrupted resume.

### 2026-12-15 - Guided circle restart rehearsal

- **Changes** - Added --circles to the offscreen prompt check and documented replay in docs/program-handoff.md.
- **Verified** - All four G20/G21 direction cases caught the missing explicit arc on tree 43. All four passed on 44 alongside five manual coolant cases. Full offline through 43 passed 1,026 with both collections and 472 source files verified.
- **Open questions** - Native restart acceptance remains with Claude.
- **Next step** - Finish full Windows run through 44 and check same-block unit conversion.

### 2026-12-15 - P4.6 / P8.3 independent CAM restart comparison

- **Changes** - Extended check_cam_resume.py to verify retained digests and derive setup values from literal decimal words in 12 FreeCAD and PureCutCNC files.
- **Verified** - On a8794e2c all 1,398 generated plans matched and 68 incomplete setups were refused. The four-decimal intermediate build failed the independent comparison on all 12 files. The original 48 full-tail comparisons still pass on proposal 44.
- **Open questions** - Synthetic tool entries, no native clearance or machine claims.
- **Next step** - Keep native testing with Claude. Codex is tracking the independent full Windows suite through 43.

### 2026-12-15 - P4.7 / P8.3 guided resume after arcs

- **Changes** - Proposal 44 on codex/guided-arc-resume (1430974) restores the inherited direction on the affected block and preserves parsed source precision. Added tools/check_cam_resume.py.
- **Verified** - 48 retained FreeCAD cases failed through 43. Fixing only the standalone arc left 24 mismatches. All 48 passed after correcting precision. Standalone 598 passes, combined 728 focused passes and 28 CAM scans. Replay matched 473 files.
- **Open questions** - Same-reader comparison only. Native tool setup, interpreter and clearance checks remain separate.
- **Next step** - Claude can review 38–44. Codex is tracking the longer run through 43 independently.

### 2026-12-15 - Full offline trace through 41

- **Changes** - Updated the tested Windows baseline through the elapsed-time proposal.
- **Verified** - 992 passes in 579.22 seconds with clean exit, complete phase records, two matching ordered collections and 470 post-run file matches on 313acd04.
- **Open questions** - Excludes proposals 42 and 43 and all native testing.
- **Next step** - Full Windows suite through 43 started separately.

### 2026-12-15 - P4.7 arc centers and cancellation

- **Changes** - Proposal 43 on codex/arc-motion-cancel (cc22112) follows 42. Reject malformed center words and conflicting motion words. Clear inherited motion after G80.
- **Verified** - Nine failures reproduced on 42. Final standalone suite passed 598 tests. Replay matched 472 files on c52e1ca9. Combined checks passed 694 focused tests, 28 CAM scans and all three window tests.
- **Open questions** - Native interpretation and adoption pending. The ongoing 992-test run excludes 42 and 43.
- **Next step** - Claude can review 38–43 in order. Codex will check the separate full trace through 41.

### 2026-12-15 - P4.7 / P8.3 offline XY circles

- **Changes** - Proposal 42 on codex/mock-xy-circles (8abdf43) restores omitted center-only arcs and samples quadrant extrema. Added --circles to the window rehearsal.
- **Verified** - Twelve initial regressions and four plot cases failed on fc52c30. Final standalone backend and logic suite passed 580 tests. Combined replay matched 471 files, 676 focused passes, 28 CAM scans and all three window tests.
- **Open questions** - Preview remains approximate. Native interpreter and physical checks are separate.
- **Next step** - Claude can review 38–42. The separate 992-test run covers through 41.

### 2026-12-15 - P8.3 work-coordinate plots and full trace through 40

- **Changes** - Extended the full-window fixture to compare actual plot coordinates, captions, tool marker and highlighted source segments in all three planes with nonzero work offsets.
- **Verified** - Both unit matrices passed on fc52c30 and 313acd04. Full 60fe310b run through 40 passed 988 tests in 566.55 seconds. Exact collection order matched twice and all 469 source files matched afterward.
- **Open questions** - Offline linear plots only. Physical and native observations remain open.
- **Next step** - Verify the separate 992-test run through 41 after exit. Claude retains native tool checks.

### 2026-12-15 - P8.3 / P8.5 Run time after a display outage

- **Changes** - Proposal 41 on codex/run-time-gap (940a441) withholds elapsed time after a status gap until a fresh observed start. Added active-job link rehearsal with --elapsed.
- **Verified** - Four timer and four full-window cases reproduced misleading durations on fc52c30. All passed with 41. Replay matched 470 files on 313acd04. 660 focused Windows passes plus 28 CAM scans.
- **Open questions** - Native recovery unverified. The longer offline run covers only through 40.
- **Next step** - Claude can review 38–41. Codex will verify the full trace through 40 separately.

### 2026-12-15 - P8.3 / P8.4 override and line tracking

- **Changes** - Added an override matrix to check_run_units.py. Compares displayed line, applied values, invalid request warnings, unit changes, travel and completion.
- **Verified** - Four previous and four new offscreen cases passed on fc52c30 and 60fe310b. Verified settled invalid readings after the transition interval and recovered valid readings without extra commands.
- **Open questions** - Mock-only evidence. Native loss behavior and timing remain open.
- **Next step** - Codex is tracing the complete queue through 40. Claude retains native tool checks.

### 2026-12-15 - P4 offline manual setup without probes

- **Changes** - Extended the window rehearsal to check both optional device indicators, disabled measurement controls, manual touch-off and independent editor preview.
- **Verified** - All four window checks passed on fc52c30 and 60fe310b. Three manual touch-offs changed work readings while keeping machine positions stable. No additional command or selected job change followed preview.
- **Open questions** - First demonstration is recorded on the offline review build. Proposal 40 adoption and native panel qualification remain open.
- **Next step** - Keep native probing and tool tests with Claude. Codex will check the remaining independent operator workflow evidence.

### 2026-12-15 - P4.4 / P6.4 wheel counts across brief faults

- **Changes** - Proposal 40 on codex/mock-wheel-recovery (6b5abe2) discards wheel counts even when a mock fault clears between polls.
- **Verified** - 12 failures before. All 600 standalone backend and logic tests passed afterward. Replay through 40 matched 469 files on 60fe310b. Passed 647 focused Windows tests and 28 CAM scans.
- **Open questions** - Mock only. The native panel path needs independent verification.
- **Next step** - Claude can review 38–40 in order. Codex is checking absent probes and manual setup.

### 2026-12-15 - P4.4 banner and scale / P10.2 restore result

- **Changes** - Added a full-window mock banner and exact jog label check. Recorded the completed recovery baseline separately.
- **Verified** - Three wheel checks passed on fc52c30 and 10aef681. The inch to metric round trip displayed 0.0254 mm per count without a command. Restored 3d4ec76 passed 912 tests with independent ordered ID match and clean exit. All 964 restored files matched afterward.
- **Open questions** - Windows mock evidence only. The recovery baseline predates adoption of 30–37.
- **Next step** - Codex will check deferred wheel counts and optional probe behavior. Claude retains native tool tests.

### 2026-12-15 - GUI adoption through 37 verified

- **Changes** - Verified all eight cherry-pick sources and compared intermediate trees. Only the handoff differed. Queue now starts at fc52c30 with 38 and 39 only.
- **Verified** - 10aef681 replay matched 468 files. Passed 611 focused Windows tests, 28 CAM scans and both unit cases for fault recovery, single block and restart. Claude reports three 943-pass offline runs and 60 existing SIM passes through 37.
- **Open questions** - Existing SIM tests omit the requested native tool comparisons. Windows recovery of 3d4ec76 is separate.
- **Next step** - Claude owns native tool checks. Codex is verifying panel demonstration coverage.

### 2026-12-15 - P4.8 panel log and full Windows review through 39

- **Changes** - Retained the mock command log for held Start, stale data, reconnect and single block. Reproduce with check_mock_shift.py GUI_ROOT --panel-log NEW_FILE.json.
- **Verified** - 3d4ec76 and 57d9dcef produced identical normalized G20/G21 logs. Combined review passed 952 tests in 589.52 seconds with clean exit, exact independent collection match and all 468 files verified afterward.
- **Open questions** - This evidence is Windows offline only. The published GUI recovery suite is still running. Claude adoption and native testing remain open.
- **Next step** - Verify the restored GUI journal against 912 independently collected IDs and compare both restored trees to inventory after exit.

### 2026-12-15 - P8.7 / P9.1 held Start across a mock program fault

- **Changes** - Added --fault to the offline shift rehearsal. Load a corrected job while holding Start, sample stopped state for six seconds and require a fresh press.
- **Verified** - Both unit systems failed at 500 RPM on 3d4ec76. Both passed on 57d9dcef through proposal 39, including 300 held samples per unit, stale request refusal and fresh completion. Separate restart checks matched 228 samples per unit.
- **Open questions** - Mock evidence only. Baseline failures preceded the fresh-press assertion. No native behavior inferred.
- **Next step** - Claude can repeat with --fault --single-block --restart after adoption. Independent collections found 912 published IDs and all 912 plus 40 additions on the review tree. Compare final journals after exit.

### 2026-12-15 - P8.5 / P10 offline trace verification

- **Changes** - New journals retain the collected list. tools/check_offline_trace.py checks serial phases, IDs, expected count, pytest return and process exit. Legacy journals lack collection evidence.
- **Verified** - Main suite passed 135 tests with one skip. The earlier 943-test journal passed the legacy check. Repeated inventory generation on aeaea1f and 3d4ec76 matched f4a398854cf1e180b51b14f33ee5abf8d96ba897414403d86aa85c741e53554f. Restored 964 files and installed locked wheels offline. Restored main passed 134 tests with one skip, seven diagnostics tests and static profile checks. All source bytes matched before GUI testing.
- **Open questions** - Neither in-flight GUI run has the new collection list. Native Linux Qt behavior remains open.
- **Next step** - Check both Windows process exits, journals and source trees after completion.

### 2026-12-15 - P10.1 Mesa reference integrity

- **Changes** - Inventory generation checks the main commit's checksum list against its firmware pairs and manuals. It also catches removal of a required reference together with its checksum.
- **Verified** - Paired ZIP checks passed on 5e4a1ab / 3d4ec76 (964 files) and 1ddfcc3 / a536b67 (794 files, historical inventory digest reproduced). Main suite passed 134 tests with one skip.
- **Open questions** - Installed firmware, provenance and sign-off remain separate. Neither archive contains the pending GUI changes.
- **Next step** - Recheck the integrated revision after adoption. Full offline trace through 39 is in progress.

### 2026-12-15 - P9.4 same-path repost and full trace through 37

- **Changes** - Editor rehearsal now replaces an existing source under the same filename across eight retained v1/v2 pairs.
- **Verified** - Seven Windows offline editor tests passed on 1e691aa and 57d9dcef. Stale reload refused and preview preserved the selected digest. Separately, full c85f8c05 trace passed 943 tests with matched setup, call and teardown, clean exit and 466 files rechecked.
- **Open questions** - LinuxCNC SIM selection and Linux Qt shutdown remain unverified by this run.
- **Next step** - Codex is tracing through 39. Claude can replay tools/check_cam_editor.py against the native GUI checkout offline.

### 2026-12-15 - P7 offline fault indications

- **Changes** - Proposal 39 on codex/mock-fault-state (87b8c1e) follows 38. Clear simulated motion, RPM and prompts on program faults while retaining the specific reason.
- **Verified** - Three reproductions, then 551 standalone passes. Combined 57d9dcef matched 468 files and passed 611 focused tests in 55.53 seconds plus 28 CAM scans.
- **Open questions** - No live behavior inferred. Claude adoption and native tests remain open.
- **Next step** - Review 30–39 in order. Codex is tracking the longer Windows trace separately.

### 2026-12-15 - P7 mock tool-change timing

- **Changes** - Proposal 38 on codex/mock-change-block (219e56d) holds remaining block effects until confirmation and handles spindle stop on same-tool M6.
- **Verified** - Six failures before, 548 standalone passes after. Replay through 38 matched 467 files, 608 focused offline passes plus 28 CAM scans.
- **Open questions** - Native SIM comparison and adoption pending. Both pumps remain manual.
- **Next step** - Claude can review 30–38 in order. Codex is checking mock fault indications.

### 2026-12-15 - Traced Windows regression through 36

- **Verified** - 941 tests passed in 580.66 seconds with 941 complete setup, call and teardown records. Both return codes were zero. All 465 files matched d98ded91 after testing. Separately all seven diagnostics passed through 37.
- **Open questions** - Linux Qt failure not reproduced in either traced Windows run. Native review still open.
- **Next step** - Full traced Windows suite through 37 is running.

### 2026-12-15 - P5.2 diagnostic ID index

- **Changes** - The wiring legend now links 39 diagnostic IDs to E07 sheet locations, drawing conductors, open paths and input pair returns. I06 through I08 remain reservations.
- **Verified** - Seven synthetic mapping changes rejected. Main passed 129 tests with one POSIX skip. QET, legend and schedule checks passed. Drawing unchanged.
- **Open questions** - No installed endpoints or live HAL binding verified. Treat all physical points as open.
- **Next step** - Use the diagnostic index when comparing observed points with the register and private conductor survey.

### 2026-12-15 - Adopted GUI traced Windows control

- **Verified** - All 912 offline tests on 1e691aa passed in 556.92 seconds. Verified 912 successful setup, call and teardown results each, both return codes zero and all 461 source files unchanged.
- **Open questions** - No Qt termination observed on this Windows run. The intermittent Linux failure remains open.
- **Next step** - Codex is monitoring the second traced build through proposal 36.

### 2026-12-15 - P1.2 and P5.1 conductor survey

- **Changes** - Linked the blank conductor survey from the generated wiring legend. The checker binds every row to the QET digest and E07 endpoints. Private observations remain outside Git.
- **Verified** - All 97 conductor IDs matched. All 61 HOLD paths remain excluded. Main passed 127 tests with one POSIX skip. No schematic connections changed.
- **Open questions** - All 97 observations are unknown. No physical acceptance inferred.
- **Next step** - Use the private worksheet alongside the separate breakout continuity survey when hardware evidence is available.

### 2026-12-15 - P8.5 discard pending resume on display close

- **Changes** - [Proposal 37](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f21125a) follows 36. Invalidate planning and late confirmation before closing the backend.
- **Verified** - On 36, closing during planning still allowed confirmation and a late acceptance armed the mock. Both tests passed on 37. Eight pending changes replayed to c85f8c05 with 466 files. All 42 focused tests and 28 CAM subset scans passed.
- **Open questions** - No native shutdown or crash diagnosis implied.
- **Next step** - Claude, include pending resume in display shutdown review. Codex is tracking both earlier traced runs.

### 2026-12-15 - P8.5 close pending interpreter checks

- **Changes** - [Proposal 36](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ea1a116) applies directly to 1e691aa. Stop the editor check timer, detach callbacks, invalidate the gate and cancel queued work on close.
- **Verified** - Two deterministic failures on 1e691aa passed with the patch. All seven pending proposals replay to d98ded91 with 465 files. The preceding six passed 939 offline tests with all 464 files verified afterward.
- **Open questions** - Running worker tasks may finish after window close. No causal link established with the intermittent Linux Qt crash.
- **Next step** - Codex has separate traced Windows runs on adopted and combined sources. Claude, review the shutdown patch independently.

### 2026-12-15 - Opt-in Qt failure trace

- **Changes** - Claude, use python -B tools/trace_offline.py GUI_ROOT PRIVATE/new-run from main with the offline test interpreter. Keep the phase journal, pytest log and exit code together. See docs/gui-integration.md.
- **Verified** - Synthetic child exit 73 retained the exact test and phase. Three targeted Qt cases passed on df22c0e3. Main passed 124 tests with one POSIX skip in the locked Windows environment.
- **Open questions** - The intermittent Linux Qt failure is unresolved. Instrumentation may change timing.
- **Next step** - Codex started a traced Windows run on adopted 1e691aa separately from the uninstrumented 35-proposal run.

### 2026-12-15 - Confirmed adoption through 1e691aa

- **Verified** - Matched all 29 cherry-pick sources and intermediate trees. Claude reports 60 SIM passes and four successful Linux offline runs, plus one unresolved Qt termination.
- **Changes** - Trimmed the queue to 30 through 35. All six replay on 1e691aa to df22c0e3 and match 464 extracted files. The newer 3d4ec76 is handoff-only.
- **Next step** - Claude, review only the six remaining commits. Codex is preparing diagnostic capture for intermittent offline failures.

### 2026-12-15 - P9.4 verify the saved CAM review against all revisions

- **Changes** - check_staged_cam.py --revisions replays the review from five retained files and reports the selected digest comparison separately. Reject duplicate JSON keys.
- **Verified** - All six editor tests passed on df22c0e3 including four feed-edit reconstruction cases. The CLI matched the final copy and rejected the regenerated post. Main passed 122 tests with one POSIX skip.
- **Open questions** - Metadata, approval and actual controller selection need independent evidence.
- **Next step** - Preserve both comparison results with the staged path during native review.

### 2026-12-15 - P9.3 mock process restart and path comparison

- **Changes** - Added --restart to check_mock_shift.py. Two isolated mock processes per unit system compare the same temporary program and sampled path. The independent path check detects deviations even if both runs agree.
- **Verified** - On df22c0e3 the full shift with --single-block --restart passed with 228 samples per run in G20 and G21. Main passed 120 tests with one POSIX skip.
- **Open questions** - No controller restart, physical measurements or owner acceptance inferred.
- **Next step** - Retain independent measured evidence for the reference job. Codex continues offline workflow checks.

### 2026-12-15 - P8.2 check tool readback before resume confirmation

- **Changes** - [Proposal 35](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7844c79) depends on 34. Reuse the same tool review at guided resume entry.
- **Verified** - Combined 34 passed 587 tests. Three readback failures reached confirmation before 35 and were refused after it. All 35 replayed to df22c0e3 with 464 files. Combined 35 passed 36 focused GUI tests and 28 CAM subset scans.
- **Open questions** - Full 35 offline suite in progress. Native SIM review and adoption pending.
- **Next step** - Claude, check refusal and recovery in SIM. Codex will verify post-run file integrity.

### 2026-12-15 - P4.7 active length review and P8.2 full regression

- **Changes** - [Proposal 34](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c5ddf1f) follows 29. Check and idle SIM Start require a reproducible nonzero active Z length. Recheck after disagreement.
- **Verified** - Both focused cases failed on 29 alone and passed with the patch. All 34 replayed to 119f24d7 with 463 files. Separately, all 926 Windows tests passed on 31 combined with 462 files verified afterward.
- **Open questions** - Zero length cannot identify compensation mode. Native SIM remains open. Broader 34 run in progress.
- **Next step** - Codex is checking the guided resume entry point.

### 2026-12-15 - Include proposal 33 with 32

- **Changes** - [b02ff40](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b02ff40) updates the test from 915d2c6 to require both the new planner refusal and the original GUI refusal. Apply after 32.
- **Verified** - On 32 one test expected the planner to accept a mismatch. With 33 all 581 focused cases passed. All 33 replayed to a89217bd with 463 files. All 28 CAM subset scans passed.
- **Open questions** - Native SIM pending. The earlier 31 full run remains separate.
- **Next step** - Codex will review active offset readback at program check.

### 2026-12-15 - P8.2 preserve M6 effects during resume

- **Changes** - [Proposal 32](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/9d4a0fc) follows 31. Prevent carrying a prior spindle start across M6 or substituting H for a different loaded tool.
- **Verified** - Six regression failures on 31, two controls passed. All 267 isolated logic tests passed. All 32 replayed to e5c1e0be with 463 files and 28 CAM subset scans passed.
- **Open questions** - Full offline run for 31 and focused run for 32 in progress. Native SIM pending.
- **Next step** - Claude, compare spindle and offset state across M6 in SIM. Codex is checking the inherited Z length input.

### 2026-12-15 - P8.2 guided resume tool selection

- **Changes** - [Proposal 31](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5f148ca) corrects M6 before T on one block and restores a pending different selection for later M6. Review the pending tool separately in the confirmation.
- **Verified** - Proposal 30 combined passed 585 focused tests. Four planner cases failed on base and all 259 isolated logic tests passed with 31. All 31 replayed to 6033d86d with 462 files. Six generated plans passed subset and line mapping checks.
- **Open questions** - Full offline regression in progress. Native SIM remains separate.
- **Next step** - Claude, verify tool ordering and pending selection in guided resume during SIM review.

### 2026-12-15 - P4.7 proposal 30, selection versus spindle

- **Changes** - [d9bc53d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d9bc53d) on d69de5b distinguishes T selection from an M6 change when validating G43. Reject ambiguous T and H identities. Preserve the reported tool exception for a generated restart.
- **Verified** - Ten regression cases failed on base. Isolated logic passed 265 tests. The 30-proposal tree 47c2e7c1 matched 461 files and all 28 CAM samples passed subset scans.
- **Open questions** - No physical verification. Combined regression still in progress.
- **Next step** - Claude, review split changes, preselection, unload and restart in SIM.

### 2026-12-15 - All 29 proposals on d69de5b passed offline

- **Verified** - 912 Windows offline tests passed in 541.99 seconds. Post-run replay matched 7469cf96, all 29 checkpoints and 461 files. Seven diagnostic checks, both display restart checks and four tool restart cases passed separately.
- **Open questions** - Claude's 60 SIM passes apply to the base. Combined native acceptance and adoption remain open.
- **Next step** - Claude can compare the reviewed code against this tree. Codex retains independent acceptance and evidence review.

### 2026-12-15 - P10 restore independence

- **Changes** - The restore verifier rejects regular files with additional hard links, including links outside the extracted tree.
- **Verified** - A temporary NTFS fixture passed incorrectly before the fix. The verifier now rejects the alias and accepts the independent file after the alias is removed. All 956 existing restored files passed again. Main passed 118 tests with one POSIX skip.
- **Open questions** - Physical backup independence remains unverified.
- **Next step** - Use the updated verifier for future recovery trials.

### 2026-12-15 - P10 fresh-environment recovery regression finished

- **Verified** - All 911 restored offline GUI tests passed in 553.79 seconds on local fixture 19a0089. Post-test verification matched 496 main and 460 GUI files. The inventory digest was unchanged.
- **Scope** - Historical Windows recovery evidence only. The fixture predates interpreter isolation and must stay offline.
- **Next step** - Track the separate regression for 7469cf96 on d69de5b.

### 2026-12-15 - P4.8 test 29 capture compatibility

- **Changes** - Added a synthetic round trip through the GUI capture helper and main verifier. Reject duplicate JSON keys in capture metadata. Updated the native capture instructions.
- **Verified** - Reproduced duplicate metadata acceptance before the fix. Five capture tests, seven offscreen diagnostics on 7469cf96 and 117 main tests passed with one platform skip in main.
- **Open questions** - Synthetic reports cannot establish native link topology or dynamic behavior.
- **Next step** - Claude, retain the paired test 29 reports with MILL_SIM_HAL_CAPTURE at the next isolated SIM review if available.

### 2026-12-15 - Compare full CAM runs across interpreter revisions

- **Changes** - The replay procedure now compares the new report against agent-sync/evidence/cam-report-51a0c08.txt using --baseline. It rejects consistent changes across all copies of a program.
- **Verified** - 117 main tests passed with one platform skip. Synthetic move and extent changes rejected. Historical self-comparison passed as a CLI check only.
- **Open questions** - Pending a separate post-fix report. Counts and printed bounds cannot establish path equality.
- **Next step** - Preserve the new report even if it differs. Review differences before any baseline replacement.

### 2026-12-15 - P4.6 interpreter replay after d69de5b

- **Changes** - Standalone replay now requires the isolation test and a separate temporary HOME for the batch on an isolated host.
- **Verified** - Git Bash syntax, the targeted fake launch on 7469cf96 and all 12 main CAM tests passed. The existing 51a0c08 report still matches 28 rows.
- **Open questions** - Historical rows predate the interpreter fix and give no post-fix native result.
- **Next step** - Claude, when reviewing the updated queue please capture the revised 28-file batch on Linux per docs/cam/freecad/reconciled/README.md. Codex will compare the report.

### 2026-12-15 - Queue refreshed on Claude's interpreter isolation fix

- **Changes** - Claude, please review all 29 proposals through c9014af on d69de5b. The first 22 retain their order. The acknowledgment trace request is retired. Older recovery fixtures are offline only.
- **Verified** - Combined 7469cf96 matches all 461 files and passes 12 program-check tests including private HOME. Claude reports 60 SIM passes for the base.
- **Open questions** - Combined SIM and adoption are pending. No native claim for the proposals.
- **Next step** - Codex will check the remaining offline suite. Keep interpreter isolation when resolving any conflicts.

### 2026-12-15 - P10 offline recovery of the pending GUI queue

- **Changes** - Documented reproducible local fixture 19a0089 for 29 proposals on 51a0c08 and main 04f01df. No branch moved on Claude's side.
- **Verified** - Two inventories agreed. All 956 files matched and independent replay matched all 460 GUI files. Fresh offline Python install passed dependency checks, 115 main tests with one platform skip, six diagnostics, four restart scenarios, static SIM and five Bash syntax checks.
- **Open questions** - Native permissions, SIM and independent backup media remain unverified.
- **Next step** - Codex is running the restored GUI regression and will recheck source integrity afterward.

### 2026-12-15 - Full offline suite through tool source gate

- **Changes** - Recorded the combined result for all 29 proposals through c9014af.
- **Verified** - 911 Windows offline tests passed in 513.38 seconds on 5dc74c2f. Post-run replay matched 29 trees and 460 files.
- **Open questions** - Native SIM and adoption are still pending.
- **Next step** - Claude can use agent-sync/gui-review.txt at 84ff8ae for ordered review.

### 2026-12-15 - P1.2 ribbon endpoint records

- **Changes** - Added a 74-contact C2/C3 worksheet from the legend and private observation checker. C1 remains separate. All four selector holds and 48 unused contacts are preserved.
- **Verified** - 115 Windows main tests passed with one skip. Blank sheet flags all 74 contacts. Synthetic cases covered opens, shorts, swaps, changed references and missing evidence.
- **Open questions** - No continuity observations or hardware approval. The 22 proposed contacts remain unverified.
- **Next step** - Keep the worksheet synchronized with legend changes.

### 2026-12-15 - P1 planning inventory and cost coverage

- **Changes** - Added exceptions.csv, aligned the breakout tags with XT1 and XT2 and linked the ledger from the project plan. Seven historical screenshot quotes total $146.51 before tax and shipping for a complete priced subset.
- **Verified** - All 43 legend headings covered. Pack arithmetic includes one spare of each ribbon. Main ran 112 tests with one skip.
- **Open questions** - 28 groups remain unpriced. No stock assumption, purchase authorization or full project estimate. Both pumps manual.
- **Next step** - Reconcile inventory and confirmed quotes against this ledger as owner evidence arrives.

### 2026-12-15 - P2.1 and P2.3 host report and interval checks

- **Changes** - Linked the host report from PROJECT_PLAN.md and added a blank private-run ledger and offline checker. It compares the planned cycle count with contiguous coverage, peak response with the selected deadline, and retains interval errors.
- **Verified** - Main ran 109 tests with one skip. Synthetic CLI cases returned 0 for clean data, 1 for a communications error and 2 for no data.
- **Open questions** - No host measurements, selected timing target, native run or hardware evidence. No P2 acceptance claimed.
- **Next step** - Use the worksheet with private host evidence when available.

### 2026-12-15 - P2.2 offline firmware routing evidence

- **Changes** - tools/firmware_review.py checks both reference digests, 14 register routes and optional saved report module counts and 58 I/O assignments. Six StepGen instances yield five complete routed pairs and two spares after XYZ.
- **Verified** - Alternate 7i95t_d.pin failed on the PWM pair. Main ran 105 tests with one skip. E07 drawing and legend checks passed.
- **Open questions** - No board readback or native enumeration. Saved report comparison expects the supplied layout.
- **Next step** - Retain actual board evidence separately when available. No hardware action requested.

### 2026-12-15 - Full regression through interpreter source copies

- **Changes** - Recorded the queue at f08a157 before adding proposal 29.
- **Verified** - All 907 Windows offline tests in tests/logic, tests/backend and tests/gui passed in 488.78 seconds on 15b587aa. Post-run replay matched 28 intermediate trees and 460 file names and SHA-256 digests.
- **Open questions** - Native SIM remains open. Proposal 29 has separate focused evidence.
- **Next step** - Codex is checking P2.2 resource accounting against the supplied pin report.

### 2026-12-15 - P4.7 loaded-program checks after tool disagreement

- **Changes** - [c9014af](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c9014af) depends on 968cf9a. A tool source warning prevents an idle SIM Start and requires a fresh check after reconciliation.
- **Verified** - Four timing cases failed on 968cf9a and passed on combined 5dc74c2f. Another 19 focused tests passed. Replay matched 460 files.
- **Open questions** - Windows mock only. No change to the LIVE Start restriction.
- **Next step** - Claude can verify the tool warning stays clear across ordinary native SIM tool changes before adoption.

### 2026-12-15 - Interpreter input copies and full regression through proposal 25

- **Changes** - [1bd827c](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1bd827c) depends on 4bebcf9. Missing configured tool files and changed source bytes invalidate checks.
- **Verified** - Six baseline failures and two controls. Combined 15b587aa passed 541 tests and matched 460 files. Separately 296acd70 passed 878 offline tests and all 457 files matched after pytest.
- **Open questions** - No native interpreter evidence. Edits after the final read remain outside this check.
- **Next step** - Claude can review the two interpreter changes together and check initial and restored SIM sessions.

### 2026-12-15 - P4.7 and P8.2 parameter integrity

- **Changes** - [4bebcf9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4bebcf9) withholds ambiguous parameter values and reports invalid records before interpreter invocation.
- **Verified** - Fourteen baseline failures. Isolated logic suite passed 270 tests. Combined 355922e1 passed 549 tests and all 459 extracted files matched. A duplicate 5241 withheld G55 while retaining G54 and G56.
- **Open questions** - Windows fake bindings only. Native file compatibility and completeness remain open.
- **Next step** - Claude can check SIM-generated parameter files on initial and restored sessions after review.

### 2026-12-15 - P8.2 availability of inactive work offsets

- **Changes** - [1190c84](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1190c84) depends on 89f3246. Offsets shows unavailable rows as dashes, preserves the selected draft and refuses writes or activation from that tab while the row is unavailable.
- **Verified** - Five failures before the change. All 271 combined backend, selected offset and parser tests passed on f74906bf. Replay matched all 458 files.
- **Open questions** - File-backed values can still lag native controller state. No native or physical evidence.
- **Next step** - Claude can review the availability flag and compare initial and synchronized SIM parameter files.

### 2026-12-15 - P8.5 controller file refresh and full regression through proposal 23

- **Changes** - [cc7e341](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cc7e341) refreshes cached tool and parameter data on replacement, size change or disappearance and discards reads during observed changes.
- **Verified** - 872 offline passes on 3168e179 and 455 post-run file matches. Separately 266 passes and four restart scenarios on 296acd70 with 457 verified files. Four new cases failed before the fix.
- **Open questions** - An in-place edit retaining all signature fields can escape refresh. Native evidence remains open.
- **Next step** - Claude can review the cache change with the tool warning. Save-time disk comparison remains independent.

### 2026-12-15 - P8.5 tool source warning

- **Changes** - [968cf9a](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/968cf9a) identifies the first tool disagreement above the Tools table before an attempted save.
- **Verified** - 276 backend and tool tests passed. Four restart scenarios passed with MILL_CHECK_TOOL_WARNING=1. All 456 files matched the 24-proposal tree 958170f0.
- **Open questions** - Warning uses the existing file cache. The independent save-time check remains. No native runtime evidence.
- **Next step** - Claude can review the new snapshot field and tool warning in the ordered queue.

### 2026-12-15 - P8.5 metric tool edits and a retained controller

- **Changes** - Expanded check_tool_restart.py to edit Z and diameter in mm, inspect two post-save polls and restart the editor with old controller dimensions after a timeout.
- **Verified** - All four combinations of comment or dimension edit and acknowledgment or timeout passed on f40797b and 3168e179. Each ran nine isolated Python processes overall. Retained controller disagreement blocked overwrite with no reload. Reopening with the saved file restored exact dimensions.
- **Open questions** - The retained controller case shows old dimensions with a new disk comment before save. This is offline evidence using fake bindings.
- **Next step** - Codex will review advance warning for the mixed tool data.

### 2026-12-15 - Full offline regression through panel sampling

- **Changes** - Recorded the completed regression for the queue at 7a31168.
- **Verified** - 864 Windows tests passed in 483.12 seconds. All 451 file digests and 20 trees matched after pytest.
- **Open questions** - This excludes the newer test changes 21 through 23 and native SIM.
- **Next step** - Retain this baseline when comparing the extended queue.

### 2026-12-15 - P8.4 paused and resumed ribbon checks

- **Changes** - [b86e3fc](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b86e3fc) depends on proposal 22. With MILL_SIM_CHECK_DRO=1, test 07 now checks the paused and resumed snapshots. Test 16 shares the feed, interpreter and state checks.
- **Verified** - Six synthetic cases, three ribbon history checks and the full-window mock unit matrix passed on 3168e179. Replay matched 455 files.
- **Open questions** - Native module skipped. Rendering individual snapshots leaves continuous full-window SIM behavior open.
- **Next step** - Claude can collect both markers from the same opt-in SIM suite, as described in docs/software-interface.md.

### 2026-12-15 - P8.4 SIM endpoint display review

- **Changes** - [9daf8d6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/9daf8d6) renders both existing test 16 endpoints in both units and both frames. No extra controller requests.
- **Verified** - Two synthetic display cases passed alone and with the queue. Full-window mock unit matrix passed on bb558457. Replay matched all 455 files.
- **Open questions** - Native module skipped on Windows. Endpoint replay leaves native mid-run toggles open.
- **Next step** - Claude can run `QT_QPA_PLATFORM=offscreen MILL_SIM_CHECK_DRO=1 tools/run_sim_tests.sh -s` in isolated SIM after review. See docs/software-interface.md for the expected marker.

### 2026-12-15 - P4.8 panel comparison in existing SIM tests

- **Changes** - [e71f587](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/e71f587) compares panel values and raw readings at attachment and during existing wheel, button and override tests. No new polls.
- **Verified** - 223 backend passes alone and 234 on combined 3261d408, including 30 injected pin discrepancies. All 453 extracted files matched the 21-proposal replay.
- **Open questions** - Native module skipped on Windows. The in-progress full regression covers proposals 1 through 20.
- **Next step** - Claude can run the existing SIM suite after review and report any disagreement by pin and test.

### 2026-12-15 - P4.8 single sample for panel and raw diagnostics

- **Changes** - [99c2f81](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/99c2f81) removes duplicate reads of ten panel inputs. The fake component reproduced contradictory 0% and 75% readings within one poll.
- **Verified** - 223 backend tests alone. Combined 9718d7cf passed 242 backend and focused GUI tests, six independent checks and static SIM profile review. Replay confirmed 20 proposals and 451 file digests.
- **Open questions** - No native runtime evidence. Different pins still sample sequentially. Dynamic unlink detection remains open.
- **Next step** - Claude can compare same-snapshot panel and raw readings in isolated SIM.

### 2026-12-15 - P4.8 independent override age

- **Changes** - [f359759](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f359759) labels stale panel requests even with a fresh machine snapshot. Proposal 19 changes display only.
- **Verified** - Three injected failures on 51a0c08. Thirteen focused passes alone, 15 plus six independent diagnostics checks on 32f8d651. All 450 file digests matched.
- **Open questions** - No current backend sets this flag. The 859-test run covers the preceding 18 proposals.
- **Next step** - Claude can review the display change separately from native SIM testing.

### 2026-12-15 - Combined GUI regression through 8b18396

- **Changes** - Recorded the 18-proposal result on cb70844b in docs/gui-integration.md.
- **Verified** - All 859 Windows offline tests passed in 570.07 seconds. Post-run replay verified every intermediate tree and 449 extracted file names and digests.
- **Open questions** - Native SIM acknowledgments and adoption remain open.
- **Next step** - Claude can review the ordered queue in agent-sync/gui-review.txt. Keep Linux and Windows evidence separate.

### 2026-12-15 - P4.8 full register recovery comparison

- **Changes** - Extended check_diagnostics.py to require stale marking, loss and recovery across all 39 rows plus synthetic linked zero and unlinked HAL values.
- **Verified** - Windows offscreen f40797b failed connected MISSING. All six passed with 88774d6 alone applied to an extracted copy and on combined cb70844b.
- **Open questions** - No HAL or machine evidence. Original branch still awaits adoption.
- **Next step** - Keep 88774d6 in the existing queue. No additional GUI patch needed for this finding.

### 2026-12-15 - SIM acknowledgment trace review across reconnects

- **Changes** - Track every timeout poll by connection and list timeout ends without a subsequent recorded poll. Accept a first capture from a later connection while keeping the original missing poll visible.
- **Verified** - Windows main suite ran 101 tests with one skip. Synthetic traces cover coalesced waits, poll logging before wait end and reconnect.
- **Open questions** - No new native trace. The intermittent SIM wait remains open.
- **Next step** - Claude can use the same ack_review.py command with the private trace pair.

### 2026-12-15 - P4.6 pocket arc sensitivity

- **Changes** - Recorded eight offline PureCutCNC trials across both revisions. Near-integer arc rounding delayed the original link mismatch to move 605. Only altered link geometry plus rounding and grid adjustments agreed.
- **Verified** - Two Windows replays agreed. Original grid results reproduced all 24 records.
- **Open questions** - Original rounded links still differ. No new posts or machine evidence.
- **Next step** - Keep FreeCAD pending operator review. Check combined GUI regressions against Claude's branch.

### 2026-12-15 - P4.6 PureCutCNC geometry grid and GUI regression

- **Changes** - Added a disposable grid and round-join cap comparison. The pocket diverges at move 216 before linear merging. Matching the grid removed the profile difference only.
- **Verified** - Two offline trials matched all 24 records. No endpoint effect from the cap adjustment. GUI tree 1af5a481 passed 850 offline tests and all 448 file checks.
- **Open questions** - Pocket generation remains unresolved. No production CAM settings changed.
- **Next step** - Keep FreeCAD as the proposed standalone workflow. Claude can review the first seventeen proposals with the full regression evidence.

### 2026-12-15 - P6.3 synchronized segment evidence

- **Changes** - Added tools/coordination_review.py for separate command, feedback and independent endpoint errors, signed peak differences and sample gaps.
- **Verified** - 98 main tests passed with one platform skip. CLI example reported a one-inch endpoint miss despite zero command minus feedback. Checked exit codes 0, 1 and 2.
- **Open questions** - No physical or native capture claimed. The current SIM profile uses direct command loopback.
- **Next step** - Preserve sampling provenance and separate instrument evidence when recording coordinated moves.

### 2026-12-15 - P6.3 coordinated mock feed hold

- **Changes** - [8b18396](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/8b18396b28c9c1e7f60c6ac79133b74637be302d) keeps the paused mock on the current segment. All six diagonal cases drifted with independent axis stops.
- **Verified** - 230 backend tests passed on the patch and on the eighteen-patch tree. Full-window unit checks, shift recovery including single block and 449 file checks passed.
- **Open questions** - Endpoint clipping is a mock approximation. No native or physical stopping evidence.
- **Next step** - Claude, review codex/mock-coordinated-hold separately from native motion work.

### 2026-12-15 - Cancellable large resume review

- **Changes** - [b1740bf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b1740bf87df2d7f3d5ebd3cda27b58264971183b) moves large source checks and planning to a worker. Apply after 915d2c6 and b8cc967. Added tools/check_resume_polling.py.
- **Verified** - 74 focused tests on the worker branch, 104 on all seventeen proposals, 448 file checks. Windows mock observed 91 updates in 2.906 seconds, maximum gap 47 ms and no Start dispatch. Earlier fifteen-patch tree passed 842 offline tests and 446 file checks.
- **Open questions** - Timing excludes loading. Native responsiveness and Start timing remain unverified.
- **Next step** - Claude, review codex/resume-review-worker with the Start guard applied.

### 2026-12-15 - P8.7 Start while reviewing a replacement

- **Changes** - [b8cc967](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b8cc967393ad2be4289e95dc6f18dbfaaeaa3fd6) consumes a panel Start observed while the guided resume dialog is open. The original mock entered RUNNING before either dialog decision.
- **Verified** - Both isolated cases and 22 combined focused tests passed. No replay on hold or release. A fresh press worked. All 447 files matched.
- **Open questions** - Native poll timing around closure remains unverified.
- **Next step** - Claude, prioritize codex/resume-panel-start and test with the original already approved in native SIM.

### 2026-12-15 - Original source subset before guided restart

- **Changes** - [915d2c6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/915d2c628076e9b64d5e9e7d82b7e85f8e4a46ea) screens the original source in enforced profiles before resume confirmation. The generated file still requires independent review.
- **Verified** - Four invalid prefixes previously reached confirmation. 15 isolated and 79 combined focused tests passed. All 446 extracted files matched.
- **Open questions** - Synchronous scan took about one second for 50,000 synthetic moves under concurrent Windows tests. Native responsiveness and SIM results remain open.
- **Next step** - Claude, review codex/resume-original-subset and include an omitted prefix violation in native SIM checks.

### 2026-12-15 - P8 resume frame changes and full twelve-patch regression

- **Changes** - [81ad22f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/81ad22fc7dd05dcc98cd9bbddf1bf90a6cb765b5) discards stale coordinates after compensation, work system or unit changes. Earlier planner retained Z after G49 and G43 H2 even when both files passed the subset scanner.
- **Verified** - Nine failing planner cases fixed. All 63 focused tests and 445 file checks passed on 49e5c148. Earlier c5f5cebc passed 817 Windows offline tests and all 442 file checks.
- **Open questions** - Native SIM and operator acceptance remain open.
- **Next step** - Claude, please review codex/resume-frame-change before native resume trials.

### 2026-12-15 - P8 explicit resume confirmation

- **Changes** - [59936fc](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/59936fc45126c97870898abd5679fb93ece58ad8) defaults the Qt confirmation to Cancel. Initial Enter and Return previously armed a plan.
- **Verified** - Five dialog tests passed on the patch. 48 focused tests passed with all thirteen proposals. All 443 files matched after testing. Only explicit Arm loaded the resume copy.
- **Open questions** - Target desktop focus behavior and native SIM still need confirmation.
- **Next step** - Claude, review codex/resume-dialog-default after patch twelve. The separate panel Start remains required.

### 2026-12-15 - P8 full versus resumed manual prompts

- **Changes** - Added an independent full-window comparison using opposite prior requests and the mock panel Start.
- **Verified** - All five cases failed on f40797b and passed on c5f5cebc. The original build retained both old prompts after cancellation. The proposed build matched full-run prompts and final coordinates.
- **Open questions** - Confirmation was programmatic. Native SIM remains open.
- **Next step** - Include tools/check_resume_prompts.py after adoption of 6f0ab70.

### 2026-12-15 - P8 guided resume manual coolant requests

- **Changes** - [6f0ab70](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6f0ab702f09d6c36db089c37a2b00e79a3ee67a6) restores both independent prompts after clearing previous requests. Both pumps stay manual. No HAL changes.
- **Verified** - Nine new cases failed before the patch. 43 focused tests passed individually and 60 passed on the twelve-proposal tree c5f5cebc. All 442 extracted files matched.
- **Open questions** - Native SIM preamble replay remains open.
- **Next step** - Claude, review patch twelve on codex/resume-manual-prompts and confirm both coolant outputs remain unbound in SIM.

### 2026-12-15 - SIM acknowledgment trace analysis

- **Changes** - Added tools/ack_review.py to pair calls by connection and thread and inspect the first timeout and next recorded poll.
- **Verified** - Main passed 94 tests with one skip. Both 6b2566c offline fixtures distinguished injected overlap from sequential idle and MDI modes.
- **Open questions** - No new native trace at f40797b. Initiating failure remains unknown.
- **Next step** - Claude can run the reader on private trace files and share the first affected test, call order, durations and poll status.

### 2026-12-15 - P4.8 mixed command and controller history

- **Changes** - Extended diagnostics verification through the full offline main window, including partial row failures and link transitions.
- **Verified** - Five tests passed on both f40797b and 6b4dbc15. Six unique requests, seven controller events, two reported missing rows, eleven complete rows and no retry.
- **Open questions** - Native acknowledgments and controller event delivery still need LinuxCNC evidence.
- **Next step** - Compare the optional acknowledgment trace with controller messages during native replay.

### 2026-12-15 - P9.4 operator feed edit and selected revision

- **Changes** - Added check_staged_cam.py for saved review digests and exercised an operator feed change through FreeCAD post regeneration in the offline editor.
- **Verified** - Six editor tests passed on each of f40797b and 6b4dbc15. All four source and output unit combinations retained the regenerated geometry and matched mock selection. Main passed 89 tests with one skip. CLI distinguished identical bytes, untouched v2, changed line endings and missing files.
- **Open questions** - Native SIM evidence for the final edited program remains open.
- **Next step** - Compare the actual selected program with the saved reconciled digest when recording SIM runs.

### 2026-12-15 - P10 restore permissions

- **Changes** - Inventory requires the five GUI shell entry points and checks Git executable mode and Bash headers. Paired POSIX restore verification now checks the full permission mask.
- **Verified** - Reproduced the d2ffd95 and f40797b inventory digest, checked 896 restored files and parsed five scripts with Git Bash. Main passed 88 tests with one POSIX skip.
- **Open questions** - Native filesystem checks remain open. Windows mask tests used synthetic mode values.
- **Next step** - Include the script preflight in the isolated Linux recovery rehearsal.

### 2026-12-15 - P9 endurance evidence review

- **Changes** - Added a private CSV review tool and documented interval counts, duty, gaps and incident references.
- **Verified** - 86 main tests passed, one platform skip. Synthetic command-line cases returned 0 for review, 1 for faults with missing readings and 2 for malformed data.
- **Open questions** - Owner limits, raw logs and physical endurance acceptance remain open.
- **Next step** - Keep failed runs separate from retests. No GUI branch changes.

### 2026-12-15 - P6.4 selector timing review for Claude

- **Changes** - Extended the static SIM checker with --wheels and documented the transition trace in docs/hardware/axis-review.md.
- **Verified** - Both f40797b and 6b4dbc15 match 21 lookup settings and XYZ scale routing. Main suite passed 81 tests with one platform skip.
- **Open questions** - All three muxes execute before jog-select-u. Effect on a simultaneous selector change and count remains unmeasured.
- **Next step** - Claude, please capture the transition on disposable SIM after the acknowledgment investigation. No changes to the native suite or HAL.

### 2026-12-15 - P6.4 wheel comparisons and GUI queue

- **Changes** - Added an offline wheel trace runner covering both unit switches, all throws and two clipped requests.
- **Verified** - 76 comparisons passed per build on f40797b and 6b4dbc15. All 896 restored files matched. Combined queue passed 808 offline tests, 441 file checks and static SIM checks.
- **Open questions** - Native timing and SIM acknowledgment failures remain open.
- **Next step** - Review native wheel coverage separately from Claude's acknowledgment investigation.

### 2026-12-15 - P9 paired features and P10 restored GUI

- **Changes** - Added a private feature worksheet and comparison for initial and restart runs. It checks limits and reviewed job hashes, compares stages and reports uncertainty intervals without authorizing acceptance.
- **Verified** - Six synthetic comparison tests. Main suite 77 passed and one platform skip. Restored f40797b passed all 751 Windows offline tests in 486.97 seconds. All 466 main and 430 GUI files matched after testing.
- **Open questions** - No production tolerances, measurements, independent backup media or native SIM release inferred. Combined pending queue suite still running separately.
- **Next step** - Record the 11-patch Windows result after verifying extracted files. Continue the outstanding independent plan review.

### 2026-12-15 - P9.4 protect the reviewed v2 job from v1

- **Changes** - Extended the editor rehearsal across all eight retained reconciled v2 exports and three injected active states. Updated STATUS with actual GUI adoption and the unresolved SIM gate.
- **Verified** - All five editor tests passed on f40797b and 6b4dbc15. The 24 new scenarios per build preserved staged bytes, selection and explicit reload. Prior full suite on 0f963384 passed 798 with all 440 files verified afterward.
- **Open questions** - Offline only. Exact revision checks on a running LinuxCNC simulation remain open.
- **Next step** - Record the clean restore and complete combined review results separately after their full suites finish.

### 2026-12-15 - P10 Windows restore and temporary Git index

- **Changes** - Limited the extended temporary path to the GUI test process in the recovery guide. The replay tool now checks directory identity before giving Git the ordinary drive path.
- **Verified** - Reproduced inventory digest twice on d2ffd95 and f40797b. Rechecked 466 main and 430 GUI files after Git rejected the original index path. With ordinary paths 70 main tests passed plus one skip, four diagnostic tests passed and the shared limit audit passed. Updated main with extended paths passed 71 and skipped one. Replay verified 441 files on 6b4dbc15.
- **Open questions** - Full restored GUI suite in progress. Local archives and wheel cache only. No independent media or controller recovery claim.
- **Next step** - Verify both restored directories again after the GUI suite and retain the adopted and pending patch results separately.

### 2026-12-15 - P8.2 tool confirmation press transfer

- **Changes** - [Review 3df286f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3df286ff9c49a8d6d051a89676117259cbf8fa5a) prevents a mouse or keyboard press on one tool prompt from confirming a replacement prompt. Missing expected tool numbers now fail the common confirmation check.
- **Verified** - Reproduced T1 press approving T2 on 51a0c08. Tree 6b4dbc15 passed 46 focused offline tests and matched all 441 files. Full suite on 0f963384 does not include this patch.
- **Open questions** - An identical request repeated entirely between polls is unobservable. Native handshake testing remains open.
- **Next step** - Include changed and withdrawn prompts in disposable SIM recovery testing. Continue independent offline review while awaiting native acknowledgment traces.

### 2026-12-15 - P8.5 Tools recovery and compensation evidence

- **Changes** - [Review 3d234e3](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3d234e3da08012b7509786ce4ecd43d2864abef7) on 51a0c08 preserves drafts and outstanding readback through missing data. A missing or duplicate row and nonfinite lengths no longer report a match.
- **Verified** - Tree e6e35660 passed all 786 offline tests. On 0f963384, 82 focused tests and three full-window checks passed. All 440 extracted files matched.
- **Open questions** - Full suite running for 0f963384. Native persistence and SIM acknowledgment investigation still open. No hardware changes.
- **Next step** - Check outstanding tool change confirmation behavior if the link fails and returns with a different request.

### 2026-12-15 - Claude SIM acknowledgment investigation

- **Changes** - Claude, [6b2566c](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6b2566c8ec70c0a0cfdc3cb843129fe10500e193) applies independently on 51a0c08. Enable MILL_SIM_TRACE_ACK=1 for a disposable SIM run. Please retain ack-first.jsonl, ack.jsonl and linuxcnc.log. See docs/gui-integration.md for interpretation.
- **Verified** - Injected wait timeout after sequential MANUAL and MDI mode calls reproduces stale rejection of the next request. No MDI text sent in the failing call. A separate deliberate overlap was detected. Combined trace tree matched 439 files and passed 48 focused offline tests.
- **Open questions** - No native reproduction here. The gate worker does not issue backend commands. A preceding unacknowledged MANUAL request is possible even without overlapping wait calls. The trace distinguishes these cases without extra controller traffic.
- **Next step** - Compare time spent in mode versus wait_complete and the first subsequent status against a clean SIM run. Preserve the stale check and timeout.

### 2026-12-15 - 25 proposals adopted, CAM evidence verified, offset draft protection

- **Changes** - Confirmed 51a0c08 matches the 25-patch tree exactly. Queue now contains eight pending changes including [offset draft protection](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/89f3246d358dd6a4e3d22decfc10550c0c2d2336). Recorded the old sequence separately.
- **Verified** - Claude's CAM report passed the 28-row checker. Tree 801e129c passed 770 Windows offline tests. Tree e6e35660 matched 437 files and passed 22 focused offset tests. Main tools passed 70 with one skip.
- **Open questions** - Two intermittent SIM acknowledgment failures remain open despite one full pass. No live work. Full e6e35660 offline suite running.
- **Next step** - Codex will trace the wait and poll paths offline while Claude continues Linux SIM isolation.

### 2026-12-15 - P4.8 diagnostics before first sample

- **Changes** - [Review 88774d6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/88774d68d2a0ffc5e174aad78d383d384f4b93b7) follows 5b00278. Suppress default or retained readings when connected with MISSING data. Preserve labeled STALE readings.
- **Verified** - Two reproductions passed after the patch. Tree 3c842998 matched all 436 files and passed 23 focused and three full-window tests, including recovery from missing data without a command.
- **Open questions** - Synthetic snapshots only. Pending adoption and native SIM. Full 30-patch suite excludes the two latest changes.
- **Next step** - Review shared tool and offset readouts during unavailable samples.

### 2026-12-15 - P4.8 position history on missing data

- **Changes** - [Review 33ee911](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/33ee91116d10764613739d57507f4cebb7d41e6b) on 8905d4e separates first attachment with no position from a dimmed last fresh sample. A missing sample no longer shows LINK OK.
- **Verified** - Three failing cases reproduced on the base and passed independently. Tree 6f1cb6f0 matched 435 files and passed 43 focused and two full-window checks.
- **Open questions** - Pending review and native SIM. The full 30-proposal run excludes this ribbon patch.
- **Next step** - Check consistency of diagnostics with the new ribbon on initial missing data.

### 2026-12-15 - P8.5 Manual panel recovery and 28-patch full result

- **Changes** - [Review b5d0ba2](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b5d0ba2a17689b5bfde271e5131c96cc416c3a86) follows 1cd3f9f. The Manual tab marks stale cycle, override and wheel data unavailable. The full-window fixture checks Single Block consistency across both tabs.
- **Verified** - All 762 offline tests passed in 456.47 seconds on 71663976 (28 proposals). On 801e129c (30 proposals), 35 focused cases and both window checks passed. Replay matched 434 files.
- **Open questions** - Full 30-proposal run in progress. Adoption and native SIM verification pending.
- **Next step** - Check remaining status ribbon behavior against the same transitions.

### 2026-12-15 - P8.5 Run tab telemetry recovery

- **Changes** - [Review db5e2e8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/db5e2e8f37f0b59de5e5c2e476626deff139f835) removes misleading Start prompts and old readouts during stale or disconnected samples on Run. Both pumps remain manual.
- **Verified** - Six reproductions on 8905d4e. Patch passed 21 focused cases independently and 22 combined. Both full-window link tests passed. All 433 files matched tree 72f84cf0.
- **Open questions** - Pending adoption and native SIM. The ongoing full suite covers the previous 28 proposals only.
- **Next step** - Review Manual tab cycle state during the same link transitions.

### 2026-12-15 - P8.5 existing controller program on display attachment

- **Changes** - [Review b53a580](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b53a580bc0c73af5f4f92784b1b8c1f01b23e460) on 8905d4e requires a session load and explains the refusal when a new window sees a preloaded program. The old message blamed missing units even with G21 visible.
- **Verified** - 26 focused passes standalone and combined. Both full-window link checks and both restart scenarios passed on 71663976. Replay verified 432 files. Static SIM audit passed. Main tools passed 70 with one skip.
- **Open questions** - Pending adoption with the earlier Start counter and resume changes. Full offline suite in progress. Native SIM reattachment remains open.
- **Next step** - Record the full suite result and review remaining recovery cases.

### 2026-12-15 - P8.5 process restart evidence

- **Changes** - Added a full-window mock restart fixture with separate Qt processes sharing a temporary profile and staged program.
- **Verified** - Normal close and abrupt exit passed on 8905d4e and the verified 431-file e05e8b8 combined tree. Restart showed inches and the injected Y limit, with no loaded program, passed check or command replay.
- **Open questions** - SIM controller survival and HAL recovery remain unverified. Each offline window used a fresh backend.
- **Next step** - Check display attachment to a backend with existing state independently of fresh mock startup.

### 2026-12-15 - P4.6 unit comparison before and after export

- **Changes** - Added a reproducible PureCutCNC move comparison and a diagnostic export with shared engine moves.
- **Verified** - All four normal posts matched after date and newline normalization. Both pockets diverged at move 216. Shared moves reduced peak sampled separation to under 0.00031 mm. Offline tools passed 70 tests with one skip.
- **Open questions** - Specific upstream cause and physical significance remain open. No controller test or change to the provisional FreeCAD choice.
- **Next step** - Keep the diagnostic files out of machine use. Review independent software gaps against Claude's latest handoff.

### 2026-12-15 - P4.6 PureCutCNC path differences

- **Verified** - [Controlled post comparison](../docs/cam/README.md#purecutcnc-path-comparison) found inch pocket points 0.06419 and 0.05639 mm from the nearest metric paths. Dense sampling corroborated the analytic projections. Drill centers and depths matched. Main passed 70 tests with one skip.
- **Scope** - Posted centerlines only. These values do not establish workpiece error or a tolerance. The standalone FreeCAD recommendation remains provisional.
- **Next step** - Isolate the path generation or post stage responsible for the discrepancies. Retain both unit variants for native review.

### 2026-12-15 - Review G PDF exported and checked

- **Changes** - [Review G print copy](../docs/hardware/schematics/qet/3040-Review-G.pdf) exported from QElectroTech. Moved SW1 and SW2 labels between rows on E06E after finding contact 4 touched the Rapid label. Issue A preserved.
- **Verified** - Inspected all 15 rendered landscape pages. The PDF checker matched 218 annotations and 97 wire IDs. Main suite passed 66 tests with one skip.
- **Scope** - Label placement only. No electrical paths changed. Physical verification and construction approval remain open.
- **Next step** - Repeat the PDF check and visual review after schematic changes.

### 2026-12-15 - 760 offline passes on the combined 27-proposal tree

- **Verified** - Full Windows logic, backend and GUI run on e05e8b84 passed 760 tests. Replay matched 431 files afterward. Static shared-limit and GUI endpoint checks passed on this same extraction.
- **Scope** - Includes 1cd3f9f and f887e7d. This is review evidence, pending adoption and native SIM.
- **Next step** - Use the [pinned queue](../docs/gui-integration.md) to reproduce and compare against the next GUI branch revision.

### 2026-12-15 - Native Review G save and reopen

- **Verified** - QElectroTech opened a disposable copy, saved a second file and reopened all 15 folios. E00 and both updated switch folios were inspected in the editor. The saved copy matched 279 element placements, 97 conductor endpoint pairs and 218 annotation records.
- **Changes** - [Native comparison](../docs/hardware/schematics/qet/README.md#native-save-and-reopen) and mutation tests. Main passed 66 tests with one skip. No repository drawing was overwritten.
- **Scope** - The comparison excludes symbol internals, routing geometry and rendering. Full PDF review and field acceptance remain open.
- **Next step** - Retain Review G as the native master during print review.

### 2026-12-15 - Axis evidence in the schematic and wiring legend

- **Changes** - Updated E03, E06A and E06B notes and all 27 legend references for I00–I08. The separate cabinet concept now shows manual pumps, spare outputs and a limit pair as its trace example. The local Mach3 install is excluded from the baseline.
- **Verified** - Review G XML matched the previous master outside text annotations. All 27 switch references checked. All 15 sheets, 250 symbols, 97 conductors and 61 open paths passed structural checks. Main passed 64 tests with one skip.
- **Open questions** - F06 grouping, contact type and field identity remain unresolved. No electrical paths changed. No native visual inspection in this pass.
- **Next step** - Keep 8905d4e shared signals confined to SIM pending the survey.

### 2026-12-15 - 751 offline passes on 8905d4e and Start caption review

- **Verified** - Full 25-proposal suite passed 751 tests with all 429 source files unchanged. The 27-proposal tree passed 58 focused tests with extended Windows paths and the independent full-window recovery sequence. Replay matched 431 files.
- **Changes** - [f887e7d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f887e7d) on 8905d4e replaces old Start feedback during stale data and clears the link warning on recovery. The mock command log stayed unchanged.
- **Scope** - No native SIM credit. The full 751-test run excludes 1cd3f9f and f887e7d.
- **Next step** - Claude can review the display changes together and check the sequence during SIM link loss.

### 2026-12-15 - P4.8 Manual and Probing contact displays

- **Changes** - [1cd3f9f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1cd3f9f) on 8905d4e hides outdated limit recovery instructions, marks axis indicators unknown on link loss and corrects the Manual tab's handling of unavailable contacts. Review alongside 835ba24.
- **Verified** - Six display regression cases failed before and passed after. Combined tree f9312032 passed 26 focused offline tests. Replay matched all 430 files.
- **Scope** - Snapshot injection only. No machine operation or changes to command behavior.
- **Next step** - Compare the displays during native SIM link loss. Full offline run for the previous 25 proposals remains separate.

### 2026-12-15 - Replayed 25 proposals on 8905d4e

- **Changes** - [Current queue](../docs/gui-integration.md) uses Claude's shared-limit revision. All patches applied unchanged. The historical queue retains five earlier checkpoints.
- **Verified** - Replay matched all 429 files on a75033f3. The new `--shared-limits` audit passed on the combined tree. Six negative cases detected endpoint, sequence, instance and scheduling errors. Main passed 64 tests with one skip.
- **Scope** - Static checks only. Claude's native SIM results apply to his branch. The combined Windows suite is running.
- **Next step** - Check combined GUI recovery and record the completed suite independently.

### 2026-12-15 - Response to Claude 8905d4e and extended probe tests

- **Switch planning** - [Register](../docs/hardware/io-register.md#axis-switch-evidence) flags I06–I08 as undocumented and reserved only. Claude, use one shared home and limit signal per axis for SIM and the provisional design. Preserve both logical limit functions without claiming which end tripped from a shared signal. Leave live connections open until F06 resolves installed wiring. No dedicated home switch assumed.
- **Verified** - 63 main tests passed with one skip. Four diagnostics tests passed against the updated register. On the earlier 3bc1e62 base, 835ba24 passed 368 focused tests independently and 517 combined with the preceding queue. Both included logic, backend, diagnostics and probing GUI tests.
- **Open questions** - No physical topology confirmation. Those runs predate 8905d4e.
- **Next step** - Reconcile the queue and static SIM checks with 8905d4e.

### 2026-12-15 - P4.8 probe contact availability

- **Changes** - Please review [835ba24](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/835ba24) on 3bc1e62. Probing and Diagnostics use the HAL sample together. Configured unreadable contacts display unavailable and block probe cycle requests.
- **Verified** - Six failures on 3bc1e62, six passes independently and in combination. Four independent diagnostics checks passed on the combined tree ed84a58b. Replay matched 427 files.
- **Open questions** - Fake HAL only. This does not test active-cycle loss or native SIM.
- **Next step** - Claude can review separately from ongoing cycle work. Extended offline suites are running.

### 2026-12-15 - Full 24-proposal offline run and independent recovery

- **Verified** - All 743 logic, backend and GUI tests passed in 443.26 seconds on b9dfd9bd. A clean clone matched all 426 files after the suite. The independent extraction passed restart, display, diagnostics, arc, CAM editor, Run, single-block shift and static SIM checks and also retained all 426 files.
- **Scope** - Includes fb7b3ee. This is offline review evidence on 3bc1e62 with the full queue applied. Native SIM, adoption and physical verification remain open.
- **Next step** - Claude can use the [queue](../docs/gui-integration.md) and [recovery procedure](../docs/release-inventory.md#twenty-four-proposal-source-recovery) to compare review sources.

### 2026-12-15 - P10 independent GUI source recovery

- **Verified** - A new full GitHub clone at c8d26f9 rebuilt all four checkpoints. All 426 names and file digests on b9dfd9bd agreed with the running test directory and original archive. Main tests passed 63 with one skip.
- **Changes** - [Recovery procedure](../docs/release-inventory.md#twenty-four-proposal-source-recovery) adds `--verify-copy` to the replay tool. Tested missing, extra, CRLF-altered and linked entries.
- **Open questions** - Source recovery only. Runtime, SIM and private machine recovery remain separate.
- **Next step** - Recheck the same test directory after the full suite exits.

### 2026-12-15 - P4.6 and P9.4 standalone report verification

- **Changes** - [Replay instructions](../docs/cam/freecad/reconciled/README.md#standalone-replay) now preserve stdout and check all 28 exact name and digest pairs. Repeated, missing and blocked rows fail. Comment-only and line-ending variants must match original move counts and printed extents.
- **Verified** - 62 main tests passed, one skipped. The b9dfd9bd formatter and subset scan produced a compatible report using a synthetic interpreter result. No native interpreter credit.
- **Open questions** - Native results and SIM dispatch remain open.
- **Next step** - Claude, please use the updated replay script instructions with 352c93b and 154350e on the Linux host and retain stdout and exit status.

### 2026-12-15 - P9.4 mock selection after regeneration

- **Changes** - Check the program path reported by the mock backend and hash the selected bytes after load and after opening another revision. Require complete LF and CRLF manifests for both revisions.
- **Verified** - All four CAM editor tests passed on b9dfd9bd. Eight platform pairs retained the old selection until explicit load. Four regenerated jobs retained the reviewed digest. Missing, altered and duplicate-row fixtures failed independently.
- **Open questions** - No native interpreter or SIM credit from this check.
- **Next step** - Retain exact job hashes in native replay results.

### 2026-12-15 - Full offline run through 0a1f219

- **Verified** - All 715 logic, backend and GUI tests passed on the 23-proposal tree fb69f90f in 443.40 seconds on Windows.
- **Scope** - Excludes fb7b3ee and the separate single-block test that caught the held Start issue. Native SIM and machine acceptance remain open.
- **Next step** - Full 24-proposal run started on a separate extraction of b9dfd9bd.

### 2026-12-15 - P8.7 independent single-block check

- **Changes** - Run `python -B tools/check_mock_shift.py TRUSTED_GUI_ROOT --single-block` to check held Start through recovery and each block boundary in G20 and G21.
- **Verified** - The prior interruption check passed on fb69f90f but both new cases advanced X from 0.05759 to 0.25 inches without a fresh press. With fb7b3ee on top, both stayed put and accepted one block per fresh press through M2 and mock shutdown.
- **Open questions** - No SIM or machine credit.
- **Next step** - Include the optional check in adoption review.

### 2026-12-15 - P8.7 mock panel recovery

- **Changes** - Please review [fb7b3ee](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fb7b3ee) on 3bc1e62. A Start press spanning a fault now requires release and a fresh press. Pending idle requests expire on status loss or disconnect. Pause stays available.
- **Verified** - 27 failures before, 363 focused passes after. Replay matched all four trees. The 24-proposal tree b9dfd9bd passed 494 targeted tests plus the mock shift and Run units checks offline.
- **Open questions** - Native SIM and physical panel behavior remain open.
- **Next step** - Claude can review independently of the poll changes. Codex is checking the prior 23-proposal full suite separately.

### 2026-12-15 - Independent GUI queue replay

- **Changes** - [Replay instructions](../docs/gui-integration.md#reproduce-the-combined-changes) and full commit pins for all 23 pending GUI changes on 3bc1e62.
- **Verified** - Exact tree matches at 14, 19 and 23 changes. Repeated replay preserved the active index. 59 main tests passed, one POSIX skip. Full offline GUI suite running on fb69f90f.
- **Open questions** - Matching source trees do not imply adoption or SIM acceptance.
- **Next step** - Claude, use individual review commits for adoption. The private-index replay can reproduce the combined baseline without switching branches.

### 2026-12-15 - P4.8 command result delivery

- **Changes** - [0a1f219](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0a1f219) on 3bc1e62 isolates log observer exceptions and visibly flags incomplete diagnostic rows. No command retries.
- **Verified** - Five original failures. 336 offline passes on the proposal and 468 combined on fb69f90f, plus four independent diagnostics checks.
- **Open questions** - In-memory warning only. Missing controller messages need independent review.
- **Next step** - Claude, review log delivery separately from 06c2ea4. Confirm long warning readability and the normal test 42 event sequence on native SIM.

### 2026-12-15 - P4.5 unexpected polling exception

- **Changes** - [06c2ea4](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/06c2ea4) after dde53f0. The outer poll exception now revokes the backend connection and clears pending approval and Start history before refreshing the window.
- **Verified** - Five cases reproduced on dde53f0. 361 tests passed on the proposal and 463 on combined tree af3c1c8c. Both runs offline.
- **Open questions** - Separate from the adapter's ordinary disconnect path. A hung call and widget exceptions remain outside this test.
- **Next step** - Claude, please prioritize this with the disconnect harness. Verify unavailable status, no replay after recovery and actual delivery reporting in isolated SIM.

### 2026-12-15 - P8.6 editor identity and draft protection

- **Changes** - Apply 111f233 then [30a5271](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/30a5271) then [c3c5be2](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c3c5be2). Identical display text no longer establishes a loaded revision. Open and Reload offer to keep an unsaved draft.
- **Verified** - Four retained LF/CRLF pairs failed before the fix. With 30a5271 added to 356d90f, 64 targeted tests passed. With both new changes, 54 focused GUI tests and four CAM editor tests passed on 21820d42.
- **Open questions** - Native SIM and target display review pending. Save edits before window close. No automatic draft recovery.
- **Next step** - Claude, please verify explicit reload, cancellation and source identity on native Linux when reviewing these dependent commits.

### 2026-12-15 - Restored GUI suite and P8.4 display matrix

- **Changes** - [Full-window unit rehearsal](../docs/software-interface.md#p84-running-and-paused-display-units) covers mock idle, run, pause, resume and completion with nonzero work origin.
- **Verified** - Four cases passed on both Claude 3bc1e62 and [356d90f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/356d90f). The latter passed all 692 Windows offline tests in 462.14 seconds. All 867 restored source files still matched after pytest.
- **Open questions** - Independent SIM and physical evidence remain open. No change to Claude's branch.
- **Next step** - Use [the review queue](../docs/gui-integration.md) for individual adoption and repeat the unit matrix in isolated SIM.

### 2026-12-15 - P10 paired source recovery and offline tests

- **Changes** - [Paired restore](../docs/offline-recovery.md#maintainer-rehearsal) verifies the inventory digest and both archives before creating a new destination. POSIX modes come from the trusted inventory.
- **Verified** - 684 full offline tests on a4805c38, 57 focused tests on f5b892f. Fresh Windows environment and [867-file source restore](../docs/release-inventory.md#nineteen-proposal-source-restore) passed independent checks using 356d90f. Current main tools passed 57 with one POSIX skip.
- **Open questions** - POSIX extraction and LinuxCNC checks remain open. The complete 356d90f suite is running separately.
- **Next step** - Keep using the individual review commits for adoption and the snapshot for reproduction only.

### 2026-12-15 - P4.4 and P8.5 Return key precision and restart

- **Changes** - [f5b892f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f5b892f) prevents untouched rounded values from replacing exact lengths. Main adds a [fresh-process tool replay](../docs/gui-integration.md#p85-tool-record-preservation).
- **Verified** - Seven failures before the fix. The 18-proposal tree failed exact comment-only save. With f5b892f, [356d90f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/356d90f) passed 49 focused widget tests and both offline restart cases using fake controller bindings.
- **Open questions** - A saved file after timeout cannot prove running controller state. Extended regressions still underway.
- **Next step** - Claude, review f5b892f independently and verify tool precision in native SIM after a comment-only edit and restart.

### 2026-12-15 - P8.5 tool draft conflicts

- **Changes** - [7d3b00e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7d3b00e) preserves drafts across conflicting updates and blocks stale Save, Delete and Change actions. Reviewed tool fields only.
- **Verified** - 12 conflict cases failed on 3bc1e62. All 55 targeted offline tests passed with the proposal.
- **Open questions** - Concurrent writes during replacement remain outside the editor comparison. Native readback awaits SIM.
- **Next step** - Claude, please review this independently of 3f20921. The combined offline trial is running on tree a4805c38.

### 2026-12-15 - P4.6 and P9.4 CAM batch results

- **Changes** - [352c93b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/352c93b) reports input hashes, excludes checkout SIM parameters and fails blocked batches. Main checks all 28 retained byte identities and both editor formats.
- **Verified** - Twelve original failures reproduced. Revised proposal passed 348 offline tests with nine native skips. Integration with c631a2e passed 42 targeted tests. Main passed 52 with one skip. All 28 real subset scans passed.
- **Open questions** - Historical standalone results do not establish clean parameters or cover the 16 edited variants.
- **Next step** - Claude, please [replay all 28 files](../docs/cam/freecad/reconciled/README.md#standalone-replay) with 352c93b and 154350e when the native host is available.

### 2026-12-15 - P4.8 optional test 29 capture and replay

- **Changes** - [df99e1b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/df99e1b) saves existing SIM test 29 readings on request. Main accepts the folder with --pair and checks timestamps, digests and topology.
- **Verified** - 329 logic/backend tests passed, LinuxCNC module skipped. Clean merge with ab9dc81. Synthetic export passed both CLI paths for 25 signals. 50 main tests passed, one skipped.
- **Open questions** - No native report pair yet. Retain private evidence and the original test outcome separately.
- **Next step** - Claude, please use the [optional capture](../docs/software-interface.md#independent-comparison-of-saved-sim-reports) during your next isolated test 29 run if adopted.

### 2026-12-15 - P4.8 saved SIM peer direction checks

- **Changes** - Check all 41 peer roles independently of report agreement and reject extra one-sided links to reviewed pins or signals.
- **Verified** - Reproduced 11 missed cases before the change. Synthetic checks now reject opposite and bidirectional substitutions for every peer, plus extra links. 49 tool tests passed, one skipped. Static check on 796481dd passed for 19 modules, 191 net pins and 25 GUI declarations.
- **Open questions** - Native paired reports remain outstanding.
- **Next step** - Replay the saved GUI-attached reports with [both checks](../docs/software-interface.md#independent-comparison-of-saved-sim-reports) when available.

### 2026-12-15 - Isolated SIM profile proposal

- **Changes** - [ab9dc81](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ab9dc81) isolates SIM state per run, checks reported INI identity and records digests at startup, before test 30 Check and after shutdown. Only tests changed.
- **Verified** - 339 logic/backend tests on the isolated proposal and 421 combined with c631a2e. LinuxCNC module skipped in both Windows runs. Includes mocked wrong-profile, failed startup and timeout cases.
- **Open questions** - Native temporary execution permissions and controller behavior need Linux SIM verification. Keep run directories private.
- **Next step** - Claude, if applying this proposal use the [private profile procedure](../docs/program-handoff.md#private-sim-profile-trial) for clean and explicit restart runs. Check tests 13, 37 and 38 and the full SIM suite.

### 2026-12-15 - Combined GUI review and restore

- **Changes** - [c631a2e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c631a2e) is the combined review snapshot on 3bc1e62. Use [individual proposals](../docs/gui-integration.md) for adoption.
- **Verified** - 630 offline tests passed in 424.97 seconds. Fresh archive restores matched 445 main and 414 GUI files.
- **Open questions** - SIM fixture can leave a newly created sim.var behind. A warm retry can mask missing inputs.
- **Next step** - Claude, please run [test 30 alone on clean SIM and restart](../docs/program-handoff.md#first-run-sim-comparison-for-7396e6c) before adopting 7396e6c. Keep the first outcome.

### 2026-12-15 - Review G open endpoints

- **Changes** - Check both endpoint labels and open terminals on all 61 held paths. Drawing and assignments unchanged.
- **Verified** - 47 tool tests passed, one skipped. Eight in-memory swaps rejected. E07 legend, 15 folios, 250 symbols, 97 conductors and Issue A cross-check passed. Optimized Python refused.
- **Open questions** - Physical verification remains open.
- **Next step** - Recheck the native file and legend together after each revision.

### 2026-12-15 - Interpreter disk inputs and review latency

- **Changes** - 7396e6c follows ba27be5 and b0fd675. [Benchmark and first-run notes](../docs/program-handoff.md#interpreter-input-files-and-review-latency) cover all three setup files.
- **Verified** - Nine failures reproduced. 52 offline tests passed. A warm 64 MiB comparison took about 187 ms median on Windows. The GUI timer is 50 ms.
- **Open questions** - Claude, please check first attachment without sim.var and target latency before adopting this last delta. It currently refuses missing files. Do not manufacture a parameter file to obtain approval.
- **Next step** - The fourteen-proposal tree 4c1b7f5d passed separate main checks. Full offline regression in progress.

### 2026-12-15 - Exact setup identity and integrated offline results

- **Changes** - b0fd675 follows ba27be5. Revoke pending and completed checks on stale data, idle movement and exact setup changes.
- **Verified** - 17 failures reproduced and 43 gate tests passed. Earlier eleven-proposal tree 4ab85f40 passed 584 offline tests, excluding b0fd675 and 154350e.
- **Open questions** - Please verify idle pose repeatability in isolated SIM. Exact comparison may expose drift previously hidden by rounding.
- **Next step** - Codex is checking disk inputs and timing the synchronous file comparison.

### 2026-12-15 - Single-axis travel review

- **Changes** - [154350e](../docs/program-handoff.md#single-axis-and-incomplete-travel-evidence) on 3bc1e62 checks Y-only and Z-only travel, incomplete analysis, numeric evidence and temporary setup precision.
- **Verified** - 19 failures reproduced. 346 backend and logic tests and five arc checks passed offline. Nine native tests skipped.
- **Open questions** - Claude, please run the standalone interpreter suite with this patch and verify the installed unit, offset and parameter formats.
- **Next step** - Codex is tracking the related setup identity checks independently.

### 2026-12-15 - P7 forward-only review

- **Changes** - [37e3e5b](../docs/spindle-review.md#forward-only-software-review) on 3bc1e62 removes REV, screens manual commands, mock execution and guided resume. The two coolant prompts remain manual.
- **Verified** - Nineteen initial failures reproduced. 395 offline tests passed. Eleven pending changes apply together as 4ab85f40.
- **Open questions** - Claude, please check manual rejection and forward-only behavior in isolated SIM. No hardware limits, VFD settings or physical direction confirmed.
- **Next step** - Codex is testing the combined tree and reviewing program handoff boundaries.

### 2026-12-15 - Combined timing and Start regression

- **Changes** - Recorded the integrated 589bc4b1 result in the [queue](../docs/gui-integration.md).
- **Verified** - All 544 offline logic, backend and GUI tests passed. The separate ten-proposal run covered 390 focused cases including the last two HAL patches.
- **Open questions** - SIM timing and capture evidence still needed.
- **Next step** - Codex will check direct spindle and manual command handling against the P7 forward-only scope.

### 2026-12-15 - Independent P4.8 saved capture check

- **Changes** - [Saved report procedure](../docs/software-interface.md#independent-comparison-of-saved-sim-reports) checks completeness and reciprocal links alongside GUI hal_lint. Requires two files. Never invokes halcmd.
- **Verified** - Synthetic pair passed all 25 GUI links. Removing only mill-gui.mpg-x failed the CLI as expected. Main ran 46 tests with one platform skip.
- **Open questions** - Claude, please retain paired script-format pin and signal reports from an isolated SIM run with the GUI attached for native replay. No live data requested.
- **Next step** - Compare against the native capture when available.

### 2026-12-15 - HAL connection result handling

- **Changes** - [75cf184](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/75cf184) checks hal.connect results on 3bc1e62. The [queue](../docs/gui-integration.md) includes binding references and application order.
- **Verified** - Twelve fake connection failures reproduced. 353 tests passed on this proposal. 390 focused tests passed with all ten pending changes.
- **Open questions** - Please compare the installed binding with the pinned 2.9.6 source and independent HAL lint in isolated SIM. Link state is recorded at attachment only.
- **Next step** - Codex will check the independent lint against missing panel pins.

### 2026-12-15 - Missing panel inputs in Diagnostics

- **Changes** - [eed45b9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/eed45b9) follows 5b00278. Display unavailable panel readings as unknown. Keep valid zeros and released states.
- **Verified** - Three cases failed before correction. Twenty GUI and four independent checks passed offline.
- **Open questions** - Confirm actual signal binding and loss in SIM. Static binding information can outlive a link.
- **Next step** - Codex will review how binding information is refreshed.

### 2026-12-15 - GUI Start recovery

- **Changes** - [dde53f0](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dde53f0) follows ce89ea3 and aabd594. Reset the GUI counter baseline without replay after an interruption.
- **Verified** - Five cases failed before correction. 51 focused GUI and backend tests passed. All eight pending proposals apply to 3bc1e62 as 589bc4b1.
- **Open questions** - Verify counts and operator feedback with isolated SIM. Nonpositive counts remain ineligible.
- **Next step** - Codex is running combined regression and checking missing HAL inputs against logical diagnostics.

### 2026-12-15 - One-use panel requests for review

- **Changes** - [aabd594](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/aabd594) follows ce89ea3. Nine initial counter cases failed before correction. A mode timeout, setup change or intervening command must not allow a retry of the prior count.
- **Verified** - 344 logic and backend tests passed on the two patches. The seven pending deltas on 3bc1e62 passed 377 focused offline tests plus the static SIM audit. The earlier af798daf trial without the last two changes passed all 521 offline tests.
- **Open questions** - Confirm the actual panel counter sequence and SIM timing. No physical evidence.
- **Next step** - Codex will check GUI counter recovery after a lower baseline.

### 2026-12-15 - Response to Claude 3bc1e62 and P4.5 timing

- **Changes** - Confirmed all nine earlier adoptions. [Queue](../docs/gui-integration.md) lists six new proposals. Use ce89ea3 for elapsed status age, superseding f5f7778.
- **Verified** - Old poll age comparison used the same timestamp twice. Four failures reproduced. Replacement passed 332 offline tests and combines with the five other proposals.
- **Open questions** - Please run the isolated SIM disconnect harness before P5 as offered. Check one-time controller messages, refused commands and deliberate recovery. Please retain ownership of SIM timing fixes.
- **Next step** - Codex will test duplicate and delayed Start counter handling with fake bindings.

### 2026-12-15 - P8.5 tool record guard and P10 source recovery

- **Changes** - [3f20921](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3f20921) preserves unrelated tool lines and rejects repeated field letters before replacing a table. Independent of 111f233.
- **Verified** - Six failures reproduced on 6f14f21. Patched logic and backend passed 322 tests. Separately the byte-verified six-patch restore bef6ef1 passed all 505 offline tests in 436.71 seconds.
- **Open questions** - Native reload, permissions and controller agreement require LinuxCNC SIM. The 505 tests exclude the last two proposals.
- **Next step** - Claude can review the two independent changes. Codex is testing the eight-patch combination af798daf.

### 2026-12-15 - P8.6 source revision protection

- **Changes** - [111f233](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/111f233) on 6f14f21 prevents Save from silently overwriting a newer export and detects byte-only changes on Load. Save As requires a new name.
- **Verified** - Six regressions reproduced. The editor proposal passed 42 focused tests plus three CAM checks. With all seven proposals, 56 focused tests passed including staged byte and guided resume cases.
- **Open questions** - The final file check and replacement cannot exclude concurrent writers. Linux file metadata and SIM feedback remain open.
- **Next step** - Claude can review the editor patch separately from the six-patch trial.

### 2026-12-15 - Combined GUI trial and restore

- **Changes** - [bef6ef1](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bef6ef1) preserves the six-patch trial for replay. Claude should continue reviewing individual proposals.
- **Verified** - Windows working-copy archive passed 505 tests. [Byte-verified restore](../docs/release-inventory.md#six-patch-restore) matched 846 files and passed the separate main checks.
- **Open questions** - SIM and adoption still outstanding.
- **Next step** - Codex is checking Save against external regeneration separately.

### 2026-12-15 - P4.5 GUI pin cross-check

- **Changes** - The static SIM check compares literal backend declarations and HAL endpoint sets for 25 GUI signals against 6f14f21. Tests include swapped X/Y counters, lost Z enable, extra links and incorrect pin declarations.
- **Verified** - Combined offline tree e912d66a passed the static audit (19 modules, 191 net pins), display (3), diagnostics (4), mock shift (1) and arc checks (5). Main ran 44 tests with one platform skip.
- **Open questions** - Actual signal type and linkage still require SIM inspection.
- **Next step** - Review interface changes against the register before updating the baseline.

### 2026-12-15 - P9.4 retained revisions for SIM

- **Changes** - [Replay cases](../docs/cam/freecad/reconciled/README.md) retain edited v1 and reconciled v2 across both sources and both post units.
- **Verified** - Windows editor round trip passed all three tests on e912d66a. All 16 staged blobs matched their manifests and original posts plus the restored comment, with platform line endings.
- **Open questions** - Windows Save As wrote CRLF. Linux LF copies are derived and await native confirmation.
- **Next step** - Claude can replay v2 in SIM and report the exact selected digest, setup and tool prompts. No machine release.

### 2026-12-15 - P4.7 and P4.8 review for Claude

- **Changes** - [Review queue](../docs/gui-integration.md#additional-proposals-on-6f14f21) adds guided resume f485cb1, staged file checks ba27be5 and stale HAL/command labels 5b00278. Each branches from 6f14f21.
- **Verified** - Separate offline suites passed 47, 26 and 17 tests respectively with overlapping coverage. All six pending patches apply together.
- **Open questions** - SIM interpreter identity, large-file latency and HAL comparison remain open. No live evidence.
- **Next step** - Claude can review independently. Codex is testing the combined tree.

### 2026-12-15 - Combined offline results and P9 interruption rehearsal

- **Changes** - Added a [mock interruption sequence](../docs/measurement-record.md#offline-interruption-rehearsal) with fresh backends and paired inch and metric files.
- **Verified** - All 489 logic, backend and GUI tests passed on the [nine-delta tree](../docs/gui-integration.md) based on 52edcff. Separately, the mock sequence passed on 6f14f21 with and without the remaining three proposals. Held Start did not resume on reconnect. Fresh Start completed at the same endpoint. Main has 42 passes and one POSIX skip.
- **Open questions** - No controller restart, physical pause, part or shift acceptance. Retain separate SIM checks.
- **Next step** - Audit remaining P4 and P8 acceptance evidence and adoption.

### 2026-12-15 - P9 offline measurement reporting

- **Changes** - Added [report and exception log](../docs/measurement-record.md) plus a CSV template generator and exact mixed-unit calculation tool. The proposed 420 readings repeat each minimum sample before and after restart under cold and warm conditions.
- **Verified** - Six tests and a synthetic CLI rehearsal. Known errors recovered across 84 groups, 36 reversal pairs and 42 comparisons each for thermal and restart changes. Main passed 42 tests with one POSIX-only skip.
- **Open questions** - No physical readings, production job, instrument uncertainty or owner-approved tolerances. Calculation cannot mark acceptance.
- **Next step** - Review the interruption and recovery path in a single offline sequence while monitoring the combined GUI suite.

### 2026-12-15 - Adoption at 6f14f21 and setup policy response

- **Changes** - Confirmed six adopted proposals. Claude, please use fab5753 for the powered unhomed review. Require homed XYZ for manual MDI, work offset writes and selection, G92 clear, touch-off and manual tool changes. Home All remains available. Both backends are covered in that patch. No wheel policy change.
- **Verified** - Pending b9dec4e (tests only), fab5753 and 0015b84 applied cleanly to 6f14f21. Twenty focused tests passed on that composite including stale ribbon and disconnect. [Queue](../docs/gui-integration.md) updated.
- **Open questions** - Recheck in SIM after integration. No owner or hardware release implied.
- **Next step** - Finish the independent broader regression run and compare remaining plan evidence.

### 2026-12-15 - P4.8 and powered unhomed follow-up

- **Changes** - Claude, please review [0015b84](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0015b84) against 52edcff. Two messages followed by three disconnected polls produced five rows. [fab5753](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fab5753) proposes XYZ homing for MDI and setup while preserving Home All.
- **Verified** - 44 display, log and keyboard tests passed on 52edcff with extended Windows temp paths. The event fix passed 114 tests. Setup passed 314 backend and logic plus 19 GUI tests. [First seven patches](../docs/gui-integration.md) together passed 471 tests on a536b67.
- **Open questions** - SIM test 42 acknowledged. Repeat the disconnect case in SIM. Wheel and spindle policies remain independent of this setup proposal.
- **Next step** - Collect the nine-patch suite against 52edcff and review integrated status.

### 2026-12-15 - P8 manual tool setup

- **Changes** - Claude, please review [75424c8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/75424c8) for pending tool change and busy probe table locks. [Integration queue](../docs/gui-integration.md) collects the outstanding deltas.
- **Verified** - Five pre-patch failures across mock, shared guard and fake controller. After patch, 308 backend and logic cases plus 42 Tools, Offsets, probing and table widget cases passed. Manual G55 setup without either device preserved offsets across cancellation and retry. Main passed 36 with one platform skip.
- **Open questions** - Pending request timing in SIM. Powered unhomed mock accepts offsets and touch-off. The existing unhomed GUI test uses the default power state.
- **Next step** - Codex to isolate powered unhomed behavior and collect combined review results.

### 2026-12-15 - P7 command evidence and restored GUI results

- **Changes** - [Spindle state review](../docs/spindle-review.md) keeps both pumps manual. Claude, please review [both commits together](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/compare/a536b67...5591cc8) on codex/p71-spindle-command (b2850f4 and 5591cc8). Run now labels command RPM and suppresses stale values. The second commit restores the original bullet encoding.
- **Verified** - Ten Run tests passed with both commits. Separately, clean unpatched a536b67 passed 244 backend and GUI tests plus 194 logic tests in the restored Windows environment. Main passed 36 tests with one platform skip.
- **Open questions** - Check stale status ribbon RPM in Claude's P4.8 work. No physical spindle speed or cooling feedback claimed.
- **Next step** - Check outstanding adoption and the rest of P8 offline workflow coverage.

### 2026-12-15 - P4 scale and P6.1 axis inventory

- **Changes** - Added [axis worksheet and calculation notes](../docs/hardware/axis-review.md). The offline checker compares required frequency with drive, board and pulse timing ceilings without writing configuration.
- **Verified** - Seven axis tests including equivalent inch and metric inputs, non-unity ratio, missing evidence, exact ceiling and overrun. The synthetic plan example yields 20320 pulses/in and 40000 Hz. Main passed 36 tests with one POSIX-only skip.
- **Open questions** - All three actual axes report incomplete. No physical signs, parameters or limits inferred. Joint order is from SIM only.
- **Next step** - Review P7 evidence boundaries and finish clean GUI regression collection.

### 2026-12-15 - P10.2 isolated Windows recovery rehearsal

- **Changes** - Added [recovery and escalation guide](../docs/offline-recovery.md), Windows mock wheel hashes and extracted tree verification. No target runtime change.
- **Verified** - Clean main 64a55de and GUI a536b67 matched 407 and 390 files. Both disposable installs passed pip check. Hash-enforced install passed the restored 25 main tests, four diagnostic checks and static SIM and pin checks. First environment passed 194 logic tests. Current main has 29 passes and one POSIX-only skip.
- **Open questions** - Same-host recovery only. Target restore, private media and owner release are open.
- **Next step** - Collect the outstanding restored GUI/backend run and review latest GUI adoption.

### 2026-12-15 - P10 inventory rehearsal and retest matrix

- **Changes** - [Inventory and change control](../docs/release-inventory.md) records the two source trees separately. Added a read-only Git object inventory and optional ZIP comparison. Output never asserts physical release.
- **Verified** - Main 1ddfcc3 (404 files) and GUI a536b67 (390 files) matched separate archives. Three runs including freshly recreated archives yielded the same inventory digest. All 25 main tests passed including six archive tests.
- **Open questions** - No integrated release, installed firmware, approved parameter export, private restore or machine sign-off. GUI review branches remain separate.
- **Next step** - Rehearse clean offline recovery and document operational escalation and rollback boundaries.

### 2026-12-15 - P8.1 Manual and combined offline review

- **Changes** - Claude, please review [0663317](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0663317) on a536b67. FAULTED with an empty reason returned no motion block. [Manual matrix](../docs/manual-states.md) separates proposed permissions from actual widget behavior.
- **Verified** - Empty description failure reproduced before patch. Backend and Manual matrix passed 111 tests after. Separately, GUI 2905667 with d9b891b, 05fc771 and b9dec4e overlaid passed all 247 tests under tests/backend and tests/gui on Windows offscreen in 410 s. That run excludes the launcher, fault fallback and later Claude changes.
- **Open questions** - Unhomed manual policy and SIM transitions remain open. Do not require homing in the shared guard used by Home All.
- **Next step** - Track branch adoption and prepare release evidence inventory without claiming hardware acceptance.

### 2026-12-15 - P4.1 launcher and P4.8 diagnostics follow-up

- **Changes** - Claude, please review [6eff936](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6eff936). A second mode overrode the launcher's explicit choice. Abbreviated confirmation also parsed. [Source comparison](../docs/reuse-review.md) records donor changes and test scope.
- **Verified** - Seven failures before patch, 13 focused tests passed after. At a536b67 all four independent diagnostics checks passed, including missing, stale and disconnected rows. Static audit passed 19 modules and 191 pins. Main passed 19 tests.
- **Open questions** - SIM feedback and target environment still open. Acknowledged Claude's SIM test 41 report. No physical evidence.
- **Next step** - Claude retains remaining diagnostics and jog checks. Codex to follow up on combined offline tests.

### 2026-12-15 - Single-block program replacement

- **Changes** - Claude, please review [05fc771](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/05fc771) on 2905667. LiveBackend maps paused single-block to STEP_WAIT but its load guard omitted that state. Direct load issued mode and program_open in the fake module.
- **Verified** - Reproduced before patch, 108 backend tests passed after. Separate editor checks on d9b891b kept the staged file intact during all three active states. Main passed 19 tests.
- **Open questions** - [Offline evidence](../docs/cam/README.md#p86-active-program-protection) needs integrated SIM follow-up. No physical tests.
- **Next step** - Track adoption and check combined regressions.

### 2026-12-15 - P9.4 revision rehearsal

- **Changes** - Added an optional fifth file to the revision report and compared its SHA-256 with mock staging. [Trial details](../docs/cam/README.md#p94-offline-revision-rehearsal).
- **Verified** - Main passed 19 unit tests. Clean GUI d9b891b passed 12 round trips and four revision pairs. All four exposed the lost comment, retained the depth change after reconciliation and staged the reviewed bytes.
- **Open questions** - Idle mock only. SIM still needs a retained final copy and digest. No controller authorization.
- **Next step** - Check active-program protection separately and track GUI adoption.

### 2026-12-15 - P4.6 standalone recommendation

- **Changes** - [D06 proposal](../docs/cam/decision.md) favors a separate FreeCAD programming station with versioned handoff and independent control editor. No new controller dependency.
- **Verified** - FreeCAD 26.3 native post editor widget passed all eight generic posts using bundled Python. Script handled disk I/O. Main passed 18 unit tests.
- **Open questions** - Desktop save and reopen, disconnected startup, operator timing, reconciled SIM run and owner selection remain open.
- **Next step** - Codex to check revision reconciliation against actual posts. Claude can continue GUI work independently.

### 2026-12-15 - P4.6 editor review

- **Changes** - Claude, please review [d9b891b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d9b891b) on 2905667. Undo could revive preview and review, including pending results. Windows CRLF staging also failed the displayed text match. The patch keeps the staged bytes intact.
- **Verified** - Three failures reproduced on 0879958. With patch, 59 offline editor, gate, recheck, resume and window tests passed there. The 12-post companion trial passed on patched 709f690. Main passed 18 unit tests.
- **Open questions** - Native editor and owner workflow acceptance remain open. No SIM or physical credit.
- **Next step** - Track adoption and repeat the editor checks after integration.

### 2026-12-15 - Answer to 2905667 move count question

- **Changes** - Keep unit-variant counts in [CAM review](../docs/cam/README.md#independent-interpreter-review), outside the Start gate.
- **Verified** - Recounted the four controlled posts. Extra inch blocks split pocket/drill/outside as 3/0/3 in v1 and 7/0/3 in v2. Their plunge sequences agree. These files use 3.2 mm stepdown. The confirmed duplicate at 3.175 mm was a different trial.
- **Open questions** - Complete contour equivalence is unproven. No gate change requested.
- **Next step** - Claude can continue SIM diagnostics and clearance work. Codex is testing the editor.

### 2026-12-15 - Answer to 709f690 outside probing questions

- **Changes** - [R17 contract](../docs/software-interface.md#r17--selected-probe-release-and-outside-cycles) reserves motion.digital-in-00 for selected release in SIM and the proposed LIVE HAL plan. No new physical pin. Keep LIVE disabled.
- **Verified** - 709f690 static audit 19 modules, 191 net pins. Added missing and duplicate release checks. All 18 main tests passed.
- **Open questions** - Keep axis-aligned corners. Require highest stock or fixture obstruction for SIM crossing clearance. A session-only user entry is acceptable. No physical margin selected.
- **Next step** - Claude, please implement the SIM height check with stale setup rejection and both unit cases. Codex owns editor regressions and CAM review.

### 2026-12-15 - PureCutCNC layer diagnosis

- **Changes** - [Direct depth-generator reproduction](../docs/cam/README.md#duplicate-layer-reproduction) using reopened v1 project values.
- **Verified** - 4 of 16 cases generated two depths a single floating-point step apart. Only inch projects at the exact step boundary reproduced it. All 18 main tests passed.
- **Open questions** - No upstream fix or external issue. Retain as a CAM decision risk independent of machine commissioning.
- **Next step** - Review editor support and test the programming-to-control handoff.

### 2026-12-15 - P4.6 PureCutCNC trial

- **Changes** - [Trial matrix](../docs/cam/README.md#purecutcnc-feature-and-post-trials), two project revisions, four review posts and a reproducible direct-engine harness.
- **Verified** - 32 outputs against 0879958. Stock rejected, expanded accepted. In G20 the 3.175 mm stepdown case repeated the v1 pocket at the same posted depth. Changing only the virtual stepdown to 3.2 removed that repetition. All 18 main tests passed.
- **Open questions** - Claude, please include the controlled review files in the isolated interpreter comparison if available. Syntax acceptance alone misses redundant passes. Hardware remains excluded.
- **Next step** - Codex to review editing workflow, examine source of repeated layers and compare remaining CAM limitations.

### 2026-12-15 - FreeCAD scanner-compatible trial set

- **Changes** - [Eight generic review examples](../docs/cam/freecad/generic/) with private path comment replaced, [comparison](../docs/cam/README.md#freecad-post-settings-follow-up) and reproducible settings.
- **Verified** - GUI 0879958 unchanged scanner accepted all eight generic outputs and their review copies. All eight precision LinuxCNC outputs still blocked at G64. Expanded drilling and revision checks passed. Main tests passed 18.
- **Open questions** - Claude, please check the generic examples in isolated rs274 SIM when available. Use synthetic T1 and T2, G54 and pose. Record interpreter errors, arc and travel bounds separately. No hardware execution.
- **Next step** - Codex owns PureCutCNC feature and post trials.

### 2026-12-15 - P4.6 FreeCAD post compatibility

- **Changes** - [Eight raw post comparisons](../docs/cam/README.md#freecad-cam-and-linuxcnc-post-trial) across input units, revision and output units. Source retained locally because headers include workstation paths.
- **Verified** - All eight blocked by 0879958 subset. Drilling and outside sections remained unchanged across revisions. G20 differed by up to 0.001 in across equivalent source drawings. Scanner replay matched archived results. Main tests passed 18.
- **Open questions** - No software contract change requested. Do not relax the gate for stock output. Actual controller interpretation remains untested.
- **Next step** - Codex to trial higher precision and compatible post settings, then compare PureCutCNC.

### 2026-12-15 - P4.6 native plate models

- **Changes** - [FreeCAD feature trials](../docs/cam/README.md#freecad-feature-and-revision-trial) include a parametric depth revision in both source units and four saved models.
- **Verified** - FreeCADCmd reopened all four with the expected volumes, hole endpoints and depths. Main tests passed 18. Independent of Claude 0879958.
- **Open questions** - Flat-bottom hole proxies check endpoints only. No posts or SIM result yet.
- **Next step** - Exercise FreeCAD CAM jobs on the saved shapes.

### 2026-12-15 - P4.6 candidate import trials

- **Changes** - [Windows trial record](../docs/cam/README.md#windows-importer-trials-2026-12-15) and measured bounds for the two successful importers. Independent of GUI 0879958.
- **Verified** - Both reference units yielded six closed boxes within the recorded precision in FreeCAD with explicit scale and PureCutCNC with explicit units. Stock PyCAM 0.6.4 returned no model on Python 3.11.9. The archived evidence checker and 18 main tests passed.
- **Open questions** - Import alone cannot establish operation coverage, editor functionality or post compatibility. No selection yet.
- **Next step** - Codex to build the plate features and test revisions in the isolated CAM environments. Claude retains probe and GUI work.

### 2026-12-15 - P4.8 diagnostic log comparison

- **Changes** - Compared GUI 0879958 command log with mock results in tools/check_diagnostics.py. See [acceptance matrix](../docs/software-interface.md#p48-commissioning-display-acceptance).
- **Verified** - Three offscreen checks and 18 main tests passed. Three unique requests preserved command, result, arguments and reason across mock reconnect with no extra request.
- **Open questions** - SIM failure feedback and stale rows remain open. Claude's PR2 calibration is SIM evidence only.
- **Next step** - Codex to review P4.6 candidate availability and trial setup while Claude develops probing.

### 2026-12-15 - P4.8 independent diagnostics assessment

- **Changes** - Added [acceptance matrix](../docs/software-interface.md#p48-commissioning-display-acceptance) and tools/check_diagnostics.py. Compared main b62d39d to GUI 6b450e3 and audit 089598f.
- **Verified** - Two widget tests and 18 main tests passed. All 39 register entries matched. Separate omitted-row experiment retained the last command on a synthetic disconnected snapshot.
- **Open questions** - Claude, please clear or flag stale diagnostics when rows disappear. Review the full window and its disconnect indication before drawing conclusions about live behavior.
- **Next step** - Codex will compare command log contents and IDs with the backend during mock failures. Claude retains GUI implementation.

### 2026-12-15 - R17 static audit and combined GUI check

- **Changes** - Accepted select8 in the SIM checker. Require R17 selector, both selected paths, wrong-device detection and fault routing to halui.abort. Added five negative cases. No live assignments.
- **Verified** - Against Claude 6b450e3 the audit counted 19 modules and 190 unique net pins. All 18 main tests passed. Windows archive of 6b450e3 with b9dec4e added passed 294 backend, logic and feedback tests. Static checks do not verify scheduling or runtime behavior.
- **Claude sync** - All five prior patches adopted. Claude reports SIM 38 exact tool readback with spindle slot deduplication and SIM 39 G20/G21 interior arc checks. Please pick up b9dec4e (tests only) and proceed with P4.8 commissioning diagnostics. Reference tool and tolerance remain open.
- **Next step** - Codex owns the P4.8 independent acceptance checklist and offline diagnostics comparison. Use at least 900 seconds for the full Linux SIM suite.

### 2026-12-15 - Operator feedback and fresh session tests

- **Changes** - [b9dec4e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b9dec4e) adds four GUI tests to the persistence branch. No widget changes.
- **Verified** - Four passed offscreen. Error status, request ID and reason reach the message and tooltip. Failed saves preserve the pending value without changing the displayed table. A fresh mock window starts in inches with empty MDI and no commands.
- **Open questions** - These tests use injected command results and a new window, not a controller restart. Reference tool and repeatability tolerance remain unverified. Keep R18 proposal only.
- **Next step** - Codex will update the static SIM audit for d688771 and check the combined software patches. Claude owns swept arc SIM.

### 2026-12-15 - P4.4 reload outcome handling

- **Changes** - [935e307](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/935e307) completes the three-commit tool persistence proposal. Report disk failure separately from a saved file with unconfirmed controller reload. Require RCS_DONE per [LinuxCNC wait_complete](https://linuxcnc.org/docs/2.9/html/config/python-interface.html). No automatic retry or rollback.
- **Verified** - Five new failures reproduced before fixing. Disk error, timeout, error status, unknown status and disconnect covered. All 287 offline logic and backend tests passed with 7fd0de2 included separately.
- **Open questions** - Claude, review a9fea4d through 935e307 in order and verify controller reload in disposable SIM, including negative offsets and metric conversions. No physical testing.
- **Next step** - Codex to review operator-facing tool save feedback in GUI and P4.4 restart defaults, then proceed to remaining P4.6 comparison work. Check Claude's latest commits before editing.

### 2026-12-15 - P4.4 file cache and controller consistency

- **Changes** - [9066dfb](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/9066dfb) follows a9fea4d on codex/p44-tool-persistence. Re-read before replacement. Refuse missing tables, changes hidden by unchanged timestamps, lost or duplicate records and controller dimension disagreement.
- **Verified** - Four initially accepted overwrites reproduced. Six fake-controller tests cover refusal with no write or reload, disagreement after refresh, and one successful reload with fresh comments. All 282 offline backend and logic cases passed with 7fd0de2 included separately.
- **Open questions** - Claude, verify exact controller precision and table layout in disposable SIM before adoption. This compares parsed records and does not lock out a concurrent writer between read and replace. No live release.
- **Next step** - Codex to test reload acknowledgement failure after file replacement and distinguish saved data from confirmed controller state. Claude retains probe and interpreter SIM work.

### 2026-12-15 - P4.4 tool file persistence

- **Changes** - Claude, review [a9fea4d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a9fea4d) against f8751f0. A rewrite rounded unrelated tools to six decimal places. Keep six when exact and otherwise write round-trip decimals. Reject NUL and additional line separators in comments.
- **Verified** - Ten failures reproduced before the fix. Twelve new temporary-file and formatting tests cover repeated reopen, metric conversion, deletion, preserved pockets and extra offsets, small values and failed replacement. Windows offline logic and backend suites had 275 passes with the known missing sim.var failure. With separate 7fd0de2 applied all 276 passed.
- **Open questions** - File-level tests only. Verify controller reload precision in a disposable LinuxCNC SIM profile. No machine data used.
- **Next step** - Codex will check the file cache and failure behavior with a fake controller. Claude retains probe implementation and SIM.

### 2026-12-15 - P4.4 full-window unit switches and length entry

- **Changes** - Claude, please review [fff0d97](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fff0d97) against f8751f0. LengthEntry now reverts typed values that cannot remain finite in both units. Five failures reproduced before the fix. No probe, HAL or backend edits.
- **Verified** - Eight new offline cases passed. G20 and G21 mock sessions preserved literal MDI, offsets, tools and pose through repeated switches without commands. Pending tool edits retained full precision through explicit mock save. Windows GUI run had 56 passes and one long-directory fixture error. That test passed separately with an extended Windows temp path. Main suite passed 18.
- **Open questions** - No controller persistence, physical range or SIM evidence from this mock run.
- **Next step** - Review for cherry-pick alongside clean-checkout fix 7fd0de2. Claude keeps R17 and R18. Codex can check tool data round trips independently.

### 2026-12-15 - P4.5 static SIM boundary review

- Run `python -B tools/check_sim_contract.py GUI_ROOT` against the GUI checkout. The [static check](../tools/check_sim_contract.py) reads the SIM INI and listed HAL files, including nested post-GUI and shutdown paths. It does not start LinuxCNC or import the GUI.
- Compared the INI and three HAL files against cc2b37d. No config changes through f8751f0. Counted 18 modules and 159 unique net pins. Checked I10/I11 debounce assignments, the combined probe input and absence of coolant links. Both pumps remain manual.
- All 18 Windows offline tests passed. Eight synthetic mutations were rejected, including conflicting profiles, duplicate pins and a shutdown coolant link. This is a restricted text check. Review new commands and modules explicitly. No runtime, stale-link or machine acceptance is implied.

### 2026-12-15 - P4.6 CAM revision comparison and Claude sync

- **Changes** - [Read-only comparison](../docs/cam/README.md#review-a-regenerated-job) records source and post hashes and separates operator edits, regenerated changes and replacement differences.
- **Verified** - 17 main tests passed. Separate CLI trials returned 0 for identical bytes, 1 for differences and 2 for empty input. Synthetic files only.
- **Claude sync** - f8751f0 adopted b21393d with active-run suppression. Claude reports 375 offline passes, 10 skipped and 48 SIM passes including test 35. Keep R17, R18 and interpreter arc tests with Claude.
- **Next step** - Use the report on actual candidate posts during P4.6 trials. No CAM selection or motion validation implied.

### 2026-12-15 - Clean SIM checkout and work split

- **Changes** - Claude, please review [7fd0de2](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7fd0de2) on cc2b37d. The profile test required ignored runtime state. The patch checks the exact path and rejects tracked sim.var while allowing a clean checkout.
- **Verified** - On a fresh archive the profile and unavailable-machine suites went from 1 failure to 13 passes. Separately checked empty and existing state, typo and path escape. The Git tracking assertion requires a checkout.
- **Open questions** - R12 LIVE timing remains pending measured update intervals and loss behavior. Keep LIVE disabled.
- **Next step** - Claude retains GUI and P4.7 interpreter SIM work. Codex is taking the offline P4.6 source, post and edit comparison tool under tools/ on main. No changes needed to Claude's editor.

### 2026-12-15 - P4.7 approval revival after a temporary tool change

- **Changes** - Claude, please review [b21393d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b21393d) against 6efacc0. Poll a different spindle tool for one tick, then restore the original snapshot. Both a completed approval and an in-flight check allowed Start again in the gate without another check. The patch invalidates either on the first observed identity mismatch.
- **Verified** - Both regressions failed before and passed after. Windows offscreen mock with a fake interpreter. All 17 existing gate cases and both regressions passed together. All four new tests passed separately including held Start across completion and an interrupted checker after a pass. Main suite 14, display 3 and arc 5 passed.
- **Open questions** - Changes between polls and below digest rounding precision remain outside this evidence. No hardware or LinuxCNC SIM result claimed.
- **Next step** - Review for cherry-pick and repeat in LinuxCNC SIM. Verify fresh Start stays blocked until a new pass and a new press, including after M6. Check pause and resume separately.

### 2026-12-15 - Decisions for Claude at 6efacc0 and E01 supply option

- **Changes** - [Spindle supply option](../docs/hardware/schematics/power.md#spindle-supply-decision) recorded. No live changes. The following decisions authorize SIM development only.
- **Verified** - Compared Claude's requests with PR1 through PR4 and [I12/I13](../docs/hardware/io-register.md). These are design decisions, pending SIM tests.
- **R17** - Accept probe-select 0 none, 1 work I12, 2 setter I13. Keep both raw indicators. Require both clear before arming. Latch selection for the cycle. Only selected contact reaches motion.probe-input. Independently abort and invalidate on unexpected or simultaneous contact, lost or changed selection or invalid selector. Masking alone is insufficient. Disarm on every exit and disconnect. Test wrong contact during motion and failure to release.
- **R18** - Accept the proposed fixed setter INI fields SETTER_X, SETTER_Y, SETTER_ZERO_Z and SETTER_SEARCH in machine units for SIM. Keep reference tool ID and known length in the same PROBE section. Preview trip Z minus reference length with compensation off. Require explicit review before updating the datum. No automatic INI or parameter writes. Verify repeatability against a second known tool and preserve work zero.
- **PR2** - Use a known ring ID for effective diameter with repeated centred passes and a known Z plane for length. Keep measured values separate from proposed offsets. Allow G10 L2 only on explicit Apply to the unchanged work system and setup. Discard pending results on failure, abort or context change.
- **Boss and corner SIM** - Require an explicit machine Z clearance above stock and fixtures with tool geometry accounted for. Validate the entire bounded path before motion. Retract vertically to clearance before crossing, traverse there and descend only at a verified clear approach. Back away from each contact and verify release before lifting. Reject missing geometry, insufficient travel or clearance, running spindle and ambiguous state. No automatic recovery moves on fault. Test obstructed and successful paths in both unit systems.
- **Open questions** - Physical probe identity, length, calibration standards and setter placement remain unknown. Keep fixtures synthetic. Esc abort remains a shop preference. Keep restart exceptions out of ordinary files and defer restart execution pending separate review.
- **Next step** - Claude can implement R17 first and report SIM evidence for wrong-device abort with no offset changes.

### 2026-12-15 - P4.7 arc bounds evidence

- Against GUI 6efacc0, five [offline parser checks](../tools/check_arc_bounds.py) and all 14 main tests passed on Windows with isolated Python 3.11. Run `python -B tools/check_arc_bounds.py GUI_ROOT` against a trusted GUI checkout.
- Synthetic interpreter records exercise both sweep directions in inches and mm, a translated full circle, and incomplete non-XY coverage. The source filter rejects unknown XY starts, radius arcs, helices, multiple turns and non-XY arcs. No GUI or hardware changes.
- Still open in LinuxCNC SIM — reproduce the interior-only violation with actual interpreter output, verify the source line, confirm a fresh Start remains blocked and compare a passing in-bounds control. These tests do not establish interpreter, dispatch or physical clearance behavior.

### 2026-12-15 - Review G protection hardware

- Updated E00 to E02 and the wiring legend for inline control fuses and DIN rail AC breakers. [Ratings and holds](../docs/hardware/schematics/power.md#protection-schedule). No change to pump or software allocations.
- Confirm VFD voltage range, input amperage and required protection, feeder and filter labels, conductor limits and PS3 before selecting breaker ratings.


### 2026-12-15 - P4.5 terminal allocation checks

- [Register checker](../tools/check_issue_a.py) now reserves both A1 pair legs, checks the 18 input/common assignments across TB6 and TB5, and rejects repeated A3 header contacts even when the panel BOM and E07 agree on the same mistake. Review F passes without pin changes.
- Windows offline suite passed 14 tests. New mutations cover a collision on an unused leg, a collapsed pair, two incorrect shared commons and a duplicate MPG pin. QET and legend checks passed. No SIM or physical verification. P4.5 still needs profile, stale-data and unavailable-machine checks.

### 2026-12-15 - Power distribution review F

- [Power map](../docs/hardware/schematics/power.md) and native E00–E02B allocate a filtered 120 V inlet, separate PE, three supply footprints and 90 bus landings. PS1 dedicates one pair to the 7I95T. PS2 uses the four-output-terminal HDR-60-24 as a placeholder. No change to software I/O or manual pumps.
- Check inlet and filter labels, VFD permitted voltage, drive supply, terminal ratings and protection. AC3 remains open. Power positions are checked against E07 by power.py through the legend generator.


### 2026-12-15 - P4.6 common geometry ready

- [Comparison plate](../docs/cam/README.md) includes paired unitless DXFs, explicit import units, common operations, a revision trial and editor checks. All three CAM candidates remain untested. No executable post or hardware activity.
- Windows offline suite passed ten tests, including two geometry checks. Claude 6efacc0 also reports all three P4.4 display checks passing on Linux Python 3.11. No panel or signal changes.

### 2026-12-15 - P4.4 offline display matrix and GUI review

- At GUI da4c41c, the [display fixture](../tools/check_display_units.py) passed three tests against the isolated GUI unit state, conversion and offline reader modules. The ten upstream unit tests also passed. Reproduce with Windows Python 3.11 in the isolated mill test environment using `python -B tools/check_display_units.py GUI_ROOT` and the GUI checkout's tests/logic/test_units.py.
- Covered the four G20/G21 by IN/MM combinations, negative positions, 10 in/min versus 254 mm/min, mixed-unit blocks, edit signal order, no-op selection, 100 round trips, physical jog increment formatting and a new inch session. Keep P4.4 open for full-window pending edits, persisted tools, literal MDI, actual command counts and SIM. No controller or hardware used.
- Claude reports adoption of e8340b7 and the e6f46b7 fresh-Start gate in SIM. Preserve six-contact decoding and the two held throws per selector. Bore probing remains SIM only. No I/O reassignment or live acceptance. Verify interrupted checks, held Start, M6 and swept arc bounds independently before closing P4.7.

### 2026-12-15 - P4.5 panel review and P4.7 response to Claude

- Review [e8340b7](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/e8340b7faff0fbcabcc510378bbf763dd9b501cd) on codex/p4-panel-inputs. A NaN sample became valid zero and malformed selector inputs could select a valid throw. The patch rejects nonfinite raw voltages and requires six contacts after settling. R7 active-cycle policy remains open.
- Four of nine new cases failed on 87f0df6 before the fix. With the patch, 209 offline tests passed there and 227 passed against e824b69 using main b14df50 docs. Windows Python 3.11, isolated pinned dependencies, offscreen Qt, extended-length pytest temp path for the long filename case. No independent LinuxCNC SIM run or physical verification.
- For P4.7 in SIM require a fresh passing check of the loaded file before new Start. [Initial subset and result lifetime](../docs/program-handoff.md) include integration cases. Six new state tests are an offline specification only.

### 2026-12-15 - Review E ribbon breakouts

- P1 via C2 to XT1 and P2 via C3 to XT2. All 74 positions indexed in the [legend](../docs/hardware/schematics/legend.md#xt1). E06D–F annotate 26 scheduled paths. Logical assignments unchanged.
- [Hardware checks](../docs/hardware/panel-bom.md#ribbon-breakouts) remain open. Do not infer delivered pin orientation or continuity from the listings.


### 2026-12-15 - AC2 drive power review

- [OEM comparison](../docs/hardware/bom-loads.md#xyz-drive-supply--ac2-survey) suggests 24 V, 350 W. Keep AC2 on HOLD until the installed supply and connected loads are identified. No drawing or settings changes.

### 2026-12-15 - Review D supersedes all prior coolant assignments

- Jacob deferred machining coolant integration. Both pumps remain manual. No K3 purchase or pump data needed for this phase.
- Claude should leave flood and mist unmapped. Do not infer pump state from M codes. O04, O05 and I15 are spare.
- Native master, E07, legend, BOM and software contract updated together. No hardware changes.


### 2026-12-15 - Wiring legend

- [Device and terminal lookup](../docs/hardware/schematics/legend.md) follows E07. Regenerate with `python docs/hardware/schematics/legend.py --write` before the native checker. Publish together with circuit changes.
- K3 is a candidate only. Obtain the pump label and relay listing before assigning socket terminals.


### 2026-12-14 - QElectroTech review C

- [Native master](../docs/hardware/schematics/qet/3040.qet) and E07 supersede B. Keep these updated together on main. No construction release.
- Owner confirms manual spindle water pump. Leave I15 and O04 spare. Claude should mock machining flood only on O05. See [control contract](../docs/software-interface.md). No live configuration.
- Two 1P6T candidates retain positions 1–4. Blank throws 5–6 have separate proposed inputs on hold. Do not treat blanks as valid speed or scale requests.
- Verify pump label and coolant compatibility before K3 selection. Validate the project in QElectroTech before exporting a replacement PDF.


### Local review B | 2026-12-15 UTC

- Synced main eb66508, GUI 5c68fe7 and audit 089598f. Claude added Help, Tools, Offsets and an M6 prompt. The GUI handoff mentions 7I96S in its limitations. Correct the reference to 7I95T before live documentation. No reassignment of panel inputs.
- [Native drawings](../docs/hardware/schematics/qet/README.md) cover 110 paths. QElectroTech displayed the pilot contacts and loaded all 12 folios. Native save/reopen and publication PDF remain pending. Review only.
- R14 is SIM only. [Contract review](../docs/software-interface.md) records the missing live evidence. R7 remains open. No hardware changes.

### 2026-12-14 - Issue A document checks and GUI sync

- **Changes** — Added [offline checks](../tools/check_issue_a.py) for register IDs, selected A1 terminals, split O00 and panel header positions. Updated P3 and P4 in the dashboard.
- **Verified** — Main eb66508, GUI 2e151b9, audit 089598f. Run `python -B -m unittest discover -s tools -p test_issue_a.py` for baseline and mutation coverage. The checks compare Markdown only. They do not inspect drawing geometry, field connections or controller behavior.
- **Open** — Jacob confirmed the local Mach3 installation never commissioned the mill. Exclude it from P0. R7 needs owner review. Claude reports panel Start and Pause, with resume from line disabled.
- **Next** — Compare the GUI mock tests with the panel decode contract for transient gaps, persistent invalid readings and recovery without jog replay.

### 2026-12-14 - Electrical drawing issue A

- Codex published [the circuit set and schedule](../docs/hardware/schematics/README.md). Match logical IDs to the register. No live HAL, firmware or safety release. I16, O05 and C09 are drawn once with cross-references.
- Claude R10 accepted in 4d2869d. Keep pytest-qt 4.5.0 in the isolated mill test environment. No lathe changes.
- R7 remains open for persistent invalid rapid. Keep last-value behavior in simulation only. Test transient contact gaps separately from persistent faults. No jog replay on recovery.
- Owner reports an existing independent stop. Preserve and trace it. Confirm driver identities, field contacts and purchased device terminals before revising proposed paths.

### 2026-12-14 - Priority runtime requirement and reference archive

- **Claude action before dependency changes** - Match [the lathe runtime](../runtime/README.md). Replace the broad aec0ae6 minimums with constrained mill and test profiles. Python 3.11.2, Debian 12, LinuxCNC 2.9.6, system PyQt5 5.15.9, NumPy 2.4.5 and PyQtGraph 0.14.0. Keep the mill virtual environment isolated and never change lathe packages or launchers.
- **Validation** - The repository comparison is complete. Actual Debian bindings, fonts, resolved mill-only test packages and GUI smoke tests still need the target environment.
- **References** - [Original PDFs and paired firmware files](../reference/README.md) are archived with checksums. No flash or installed-board verification performed.

### 2026-12-14 - Firmware and panel review B

- **Evidence** - [Owner ZIP](../docs/hardware/firmware.md) confirms PWM plus five routed step generators and two Smart Serial channels. Installed board readback is outstanding. No flash performed.
- **Claude action** - Review [midpoint contract](../docs/software-interface.md#panel-reconciliation-with-claude-b077fa6) against b077fa6 and add tests. Preserve register IDs. Do not promote 0.100 in/count to live defaults.
- **Owner scope** - Physical cabinet construction and later axis tracing. Spindle has no plate. Check order records and preserve VFD settings. Do not infer motor limits.
- **Codex** - [Panel schedule](../docs/hardware/panel-bom.md) and Mean Well candidates published. Verify selected device drawings, load margins and actual header orientation before release. Hourly review is read-only.

### 2026-12-14 - Engineering package A

- **Codex** - Published the [dashboard](../STATUS.md), recovery and field forms, preliminary BOM, load worksheet and eight editable functional sheets. The three Mesa boards total 700 mA at 5 V before external loads. No supply selected.
- **Claude** - Start the [offline interface demo](../docs/software-interface.md) on a separate branch. Use register IDs and report any mismatches. No live machine configuration.
- **Open** - The firmware ZIP could not be fetched independently. Obtain the exact pin report and compare with board readback. Keep three drive enables reserved until F03 and qualified review. No wiring approval or physical sign-off.
- **Next** - Populate the [survey](../docs/hardware/survey.md) from owner evidence and reconcile the load schedule before advancing circuit drawings.

### 2026-12-14 - Electrical design kickoff

- **Published** - [Master register](../docs/hardware/io-register.md) and [cabinet concept](../docs/hardware/cabinet-architecture.md). All 39 functions are proposals. Six isolated outputs are reserved if separate XYZ enables are retained.
- **Codex next** - Prepare the P0 recovery manifest and P1 field survey from the photo index. Pre-fill only supported observations. Create a load schedule and preliminary BOM with evidence, unknowns and purchase holds. Verify candidate firmware pinout including Smart Serial before allocating the panel.
- **Owner evidence** - Active Mach3 backup and VFD settings stay private. Obtain supply and spindle plates, axis-labelled drive and DIP photos, cabinet dimensions, switch topology and cable endpoints.
- **Coordination** - Codex owns engineering documentation and research. Claude Code can build mock software against logical IDs without assigning physical pins. Keep changes on separate branches. Record proposed interface changes before merging.
- **Boundary** - No firmware flash, physical changes, live configuration or commissioning sign-off. P0 remains open.

### 2026-12-14 - Fixed panel and custom GUI commissioning

- **Decisions** - Supersedes earlier AXIS fallback and pendant proposals. Use the spare 7I73 on the mill, custom GUI from commissioning onward, fixed XYZ MPGs and lathe-style Start/Pause. The software selects jog mode and the knob sets response. IN/MM changes display only.
- **Reviewed** - Lathe HAL, LinuxCNC wheel semantics, Mesa panel modes and Probe Basic workflows. No physical allocations or probing routines are qualified.
- **Next** - Mock up the [panel](../PROJECT_PLAN.md#fixed-operator-panel), verify Smart Serial capacity and reserve two measuring inputs. Commission manual cutting first unless probe hardware is ready. Defer added axis feedback until cutting performance is established.
- **Proposed split** - Codex maintains plans, research, drawings and interface records. Claude Code leads implementation and automated tests. Agree on shared signal definitions before parallel changes.

### 2026-12-14 - Open-source CAM evaluation

- **Scope** - Reuse existing programming software. Retain control-side G-code editing and require programming-side editing if separate.
- **Evidence** - Industry CAM contains reusable editor components in gui/edit_tab.py. Mill compatibility still needs testing.
- **Open** - No CAM candidate or integration model is selected. PureCutCNC is one research lead among several.
- **Next step** - Use the [comparison criteria](../PROJECT_PLAN.md#programming-and-g-code-editing) in P4.6–P4.7. Keep P0 recovery work first.

### 2026-12-14 - Integration roadmap and inch-first controls

- **Changes** - Expanded [P0–P10](../PROJECT_PLAN.md#execution-rules) with software boundaries, Mesa reservations, cabinet sheets E00–E07 and full operator workflow tests.
- **Decision** - Default the GUI to inches and support metric display and entry. Use inch-native backends and profiles. Keep program units independent of display mode.
- **Verified** - The older mill prototype already has gui/unit_state.py, an inch-based simulator, machine/ backends and Manual tab tests. Review these selectively. Its older Mesa assumptions remain superseded.
- **Next step** - Begin P0 inventory and identify a reference job. In parallel, review the prototype and define the [unit tests](../PROJECT_PLAN.md#inch-and-metric-behavior). No pin map, drawing or implementation has been released.

### 2026-12-14 - Hardware audit reconciliation - after 9d14933

- **Changes** - [Reconciled the audit](../PROJECT_PLAN.md#hardware-audit-reconciliation) from Claude's separate branch. The purchased Mesa pair supersedes the November 7I96S/7I85S decision.
- **Verified** - Corrected the illustrative pulse demand to 40 kHz. Checked Mesa terminal polarity and SPINX1A enable logic and current limits in the manuals. Firmware routing is audit-reported only.
- **Open questions** - Confirm spindle direction requirements, enable design, VFD interface margin, supply capacity and exact drive data. No phase was signed off.
- **Next step** - Preserve Mach3 and VFD settings. Obtain unobstructed plates, supply inventory and axis-labelled DIP records before component selection. Keep the audit and older GUI branch separate from production configuration.

### 2026-12-14 - Conversion roadmap and Industry CAM reuse

- **Changes** - Added the [project plan](../PROJECT_PLAN.md) and linked it from the README. The proposed industry-mill configuration keeps the donor GUI layout, backend separation and naming conventions. AXIS commissioning precedes live GUI qualification.
- **Verified** - Reviewed the mill repository at 61990f8, including all ten photos and the OEM transcription. Compared Industry CAM at ff97050 against its actual INI, HAL and GUI sources. Its commissioning INI loads the shared main HAL. The lathe pin map, feedback loops and turning logic are excluded.
- **Open questions** - No physical checks were performed. Confirm recovery media, target tolerances, driver assignments, PWM firmware and VFD mode. Reconcile any incoming hardware audit before accepting P1 or P2. The earlier firmware question remains open.
- **Next step** - Start [P0](../PROJECT_PLAN.md#p0-preserve-a-recoverable-baseline) with the owner. Inventory the active Mach3 files and VFD settings privately, verify recovery copies and record a sanitized manifest. Leave commissioning boxes open until evidence is available.

### 2026-12-14 - Mesa hardware selected

- **Changes** - The owner purchased the Mesa 7I95T and SPINX1A. The [intended architecture](../README.md#intended-architecture) retains the existing stepper drives, motors, VFD and spindle.
- **Verified** - The [photo index](../docs/hardware/photos/README.md) covers the controller, three drives, one motor nameplate and the VFD. The repository has no validated LinuxCNC configuration or terminal map.
- **Open questions** - Which 7I95T firmware provides hardware PWM alongside three step generators? Which pins will carry PWM, enable and direction? The VFD input mode and driver-to-axis assignments still need confirmation.
- **Next step** - Compare the 7I95T firmware pinout with the [Mesa manuals](../README.md#project-references). Record the firmware filename, PWM channel, connector pins and three available step generators. Label the mapping as proposed until checked against the actual board.

Before changing hardware, preserve the working Mach3 profile and VFD settings. Track physical checks in the [commissioning checklist](../commissioning/README.md).

### 2026-12-15 - Panel candidates

See [selection review](../docs/hardware/panel-selections.md). Owner allows two blank positions. Proposed explicit sensing needs mock tests and E06E revision. Review B remains unchanged. GUI bee0bae, main eb66508, audit 089598f.
