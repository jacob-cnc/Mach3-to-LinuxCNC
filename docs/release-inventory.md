# Engineering inventory and change control

**Review only.** P9, an integrated release revision, approved parameters, installed firmware evidence, a target installation restore regression and owner sign-off are outstanding. Neither archive is an installation package. Keep the two trees separate. The GUI branch contains an older copy of the hardware documents.

The [29-proposal rehearsal](offline-recovery.md#recovery-of-29-pending-proposals) uses a local fixture to exercise the pending GUI changes. Keep its evidence separate from the published branch baseline.

## Integrated MVP source review

Use a clean Git clone with both histories and support for `git archive --mtime`. The builder fixes ZIP timestamps to the newer source commit. Two repeated builds on the same host produced matching hashes. Record each build separately across environments. Run the following from main with a new destination. Substitute exact recorded commit IDs to reproduce a past review.

~~~text
python -B tools/integration_archive.py 57952bd e10dd62 ../Mill-review --bundle ../Mill-SIM-213.zip
~~~

The integrated ZIP is a source snapshot for engineering review. It combines the adopted application and controller sources with current drawings, worksheets and planning records. The two original recovery archives remain independent. The builder checks the merged file set, modes and SHA-256 digests against the two inventories. It refuses divergent changes to shared paths. Only use Mill-review.zip after successful completion. Preserve review.json separately for its source commits, tree, archive digest and file inventory. The snapshot has no Git history. Run history-dependent tools from the checkout.

Extract to a short path. In the extracted root run `python -B docs/hardware/schematics/qet/check.py` and consult [offline setup](offline-setup.md). The GUI requires its own Python dependencies. Physical startup remains inhibited. The separate [paired SIM trial](gui-integration.md#paired-sim-trial) includes additional tests.

### Integrated SIM review 242

[Transfer hashes and Windows verification](manifest-242.md) cover the adopted operator changes and overhead map. Rebuild from a checkout containing both histories to fresh paths and record the resulting digest.

~~~sh
python -B tools/integration_archive.py f6d5f5d a8335e3 ../Mill-review-242 --bundle ../Mill-SIM-242.zip
~~~

### Integrated SIM review 228

[Source transfer and offline verification](manifest-228.md) include the adopted Diagnostics changes and panel atlas. Rebuild to fresh paths with both commits available locally. Record the new archive digest separately.

~~~sh
python -B tools/integration_archive.py dc17f54 cc6318c ../Mill-review-228 --bundle ../Mill-SIM-228.zip
~~~

### Integrated SIM review 213

[Transfer manifest](manifest-213.md) for the adopted GUI and 946 verified files. The optional --bundle argument wraps the three recovery files in one new ZIP. Use [one-command restore](manifest-213.md#restore-the-transfer-in-one-command) with a trusted copy of tools/restore_bundle.py and the independently recorded outer ZIP digest.

### Integrated SIM review 206

[Manifest and restore evidence](manifest-206.md) for the 937-file source transfer. This includes the probe monitoring proposals and updated XYZ wiring legend.

### Integrated SIM review 190

[Manifest, restore evidence and limits](manifest-190.md) for the 926-file Linux and Windows recovery rehearsal.

### Integrated SIM review 127

[Review manifest and outstanding approvals](manifest-127.md)

Local Mill-SIM-127 combines main a938538 with GUI proposal 080f7e7, including review J traces. Rebuild with `python -B tools/integration_archive.py a938538 080f7e7 ../Mill-SIM-127` in a new destination. The reviewed tree was 3eecfecb7dd583c92596aaaeb855046f98346e7e.

| File | SHA-256 |
| --- | --- |
| review.json | `9ea059566a2b6b959ecb886fd172117f0e40955a4fa5d3f346510a81fbe34051` |
| restore.pyz | `595ec5af34aa2fb0e8b1c356f282d5621f5ff9a195f0fc5814d7c30f3f4dbf7f` |
| Mill-review.zip | `f3a1a0008df7310b7cb9f0fd37e53175b3099f4c900c98f6fccefa169501da5c` |

[Guest transcript](sim-start-127.txt) records an isolated Debian 13 LinuxCNC 2.9.4 restore as a non-root user. All 878 files passed digest and mode checks. All five launch scripts passed executable and Bash syntax checks. The SIM INI started display.sh and launch_gui.sh without MILL_HEADLESS. The temporary MILL_PYTHON wrapper set QT_QPA_PLATFORM=offscreen and invoked the [observer](sim-start-127.py.txt) in the restored root with the original launcher arguments. An earlier attempt without the wrapper's Qt setting exited 134 because the guest had no X display. The successful run used guest system Python and emitted a Python 3.13 reserved-path deprecation warning.

The observer checked three fresh connected SIM snapshots in E-stop, eight tabs and the M01 trace through LSX.4. It closed the window and LinuxCNC returned zero. No physical device, motion, virtual environment installation, target PC, graphical desktop or real-time performance was tested. This supersedes the historical native permission-check gap below for this archive only.

### Restore the integrated source without Git

Transfer Mill-review.zip, review.json and restore.pyz together. Keep the builder's printed SHA-256 values separately. Verify restore.pyz against that record **before executing it**. From the transfer directory, use Python 3.11 with a new destination under a short, existing path. Substitute the separately recorded inventory digest for INVENTORY_HASH.

~~~text
python -I restore.pyz review.json Mill-review.zip Mill-source --sha256 INVENTORY_HASH
~~~

The helper checks the inventory, complete ZIP and individual entries before creating the folder. It restores executable bits on POSIX and verifies the extracted files. Use a fresh folder if a transfer is interrupted. A trusted current checkout can run `python -B tools/restore_sources.py` with the same arguments in place of the zipapp.

For the local MVP 98 transfer from main e0352ed and GUI 253c56d, the helper was built separately after the snapshot. The Windows restore verified all 846 files. POSIX permissions remain to be exercised on Linux.

| File | SHA-256 |
| --- | --- |
| restore.pyz | `595ec5af34aa2fb0e8b1c356f282d5621f5ff9a195f0fc5814d7c30f3f4dbf7f` |
| review.json | `9e263f1429b80c53d304e76a1d23b7b9189c60846f6dc384c6d9f69171b8c90c` |
| Mill-review.zip | `91fe6fcbae411716d0c88e49e1173b9b332b8dcedb7e1c70523ac13ac0afc4f2` |

## Windows offline preview 239

Extract Mill-Offline-239.zip to a short path and run **Open Offline.cmd**. Confirm OFFLINE MOCK. Open Manual to review the compact Handwheels row and hover over the inactive jog mode. Open Wiring/3040-Overhead.html to trace wires with the zoom controls in view.

Review.txt identifies engineering revision 2ad5781 and GUI 42b2784 plus the four pending changes in gui-review.txt (finder, probe entry guard, jog help and SIM draft test). The combined tree 1ee99d8c9e2e27ec7557b860d3183b5bb1d63c81 matched all 516 source files. Ten focused offline Qt checks passed. The packaged demo and inspection export ran, the restored demo launched and all 389 files verified again. Controller restart testing is separate.

Local ZIP size 62,192,042 bytes. SHA-256 751afd81fdbed98d4c4191ab8ad4ca5112110ec1328d210b9c3ce87643e7c432.

## Windows offline preview 236

Extract Mill-Offline-236.zip to a short local path. Run **Open Offline.cmd** and confirm OFFLINE MOCK. Review.txt identifies the base, review patches, executable digest and drawing sources. Use Wiring/3040-Overhead.html for the Diagnostics selector and zoom toolbar.

GUI dc13776 plus finder c1c4812 and probe entry guard 3c78f4a yielded tree 09c9a800d86d4764154bb0a7aaf978b6cce738c6. Both proposals awaited adoption at build time. Engineering inputs came from 3d17e70 with the Review.txt packaging addition recorded in this commit. All 516 GUI source files matched. Eight focused checks passed covering unfinished entries, rejected retries, wiring lookup and jog mode. The staged finder came directly from the review queue. The synthetic replay remained a separate generated build input.

Eight inspection pairs and the offline demo completed. All 389 files matched after extraction and after the restored demo. A temporary instrumented copy of the restored viewer passed Edge checks at 1416 and 492 pixels wide, including panning at maximum zoom, three signal selections and reset. This does not verify desktop browser dispatch from Qt or controller behavior.

Local ZIP size 62,196,883 bytes. SHA-256 e737427222df1490d514191068131d44c479ae8fd59a9694b53e573c7def9150.

## Windows offline preview 230

Extract Mill-Offline-230.zip to a short local folder. Use **Open Offline.cmd** and confirm OFFLINE MOCK. The Manual tab uses a bright border for the active jog mode and dashed amber for pending. Open Wiring/3040-Overhead.html for the continuous wiring view. The PDF and editable SVG are beside it. The original 3040-Panel set remains available.

Adopted GUI ed8920f, tree 3fdce181f5459bab83b8bc0a0f520e74406a2d35. All 515 source files matched. The focused Qt jog mode check passed. The packaged Manual capture showed Incremental active and both labels legible. M5 and M9 appeared in the eight-tab inspection set. M10 remains reserved. The route check rejected mismatched L01a, C3.34 and inconsistent HTML in temporary copies. Both the initial extraction and the restored offline demo verified 388 files. These are Windows offline observations only.

Local ZIP size 62,193,876 bytes. SHA-256 66f71d816b96fc74afc0a316cf4fb2795b20d82bffa9d16a5d796e2f42914140.

## Windows offline preview 227

Extract Mill-Offline-227.zip to a short local path. Run **Open Offline.cmd** and check for OFFLINE MOCK. Open Wiring/3040-Panel.html to trace wires across the 23 sheets. The PDF and editable draw.io file are adjacent. Use Diagnostics to double-click M01 or open Wiring/finder.html directly.

The build used e144c4c plus ecaf8ef and 5aa0538. All 515 files matched tree 4fd895ab33426b7960765c292fd02c3f321b9bd4. Claude adopted both patches at cc6318c with only a handoff difference. Nine focused checks passed. The themed mode picker rendered legibly at 440 by 259 offscreen. The frozen demo and eight inspection pairs completed. This does not verify the physical display or Windows browser association.

227 reuses the 226 executable and captures. The verifier now resolves long relative paths before enumeration after Windows skipped a deeply nested license file on a relative restore check. The original file matched by absolute path. All 385 files in 227 verified before and after the restored offline demo using the corrected verifier.

Local ZIP size 61,665,568 bytes. SHA-256 50b4baafb95f9d6db15052044ebc504f6754c2d6207f422471e1228f75c72e84.

## Windows offline preview 225

Use the same extraction and startup procedure as 224. Mill-Offline-225.zip includes Claude’s ba447eb readback correction and both proposed Diagnostics changes. Review tree cb0b97fa5a4e54f3a8cdd6f1572b1d8caa5b5fbd matched 514 source files. Forty-two offline Qt checks passed across tool and offset history, wiring lookup and inspection codes. The frozen demo and eight inspection pairs completed. All 382 files verified after extraction. Desktop browser dispatch remains unverified.

The local ZIP contains 60,954,587 bytes. SHA-256 `ea313a97fec162f046b13c07a3814e2fddf8a83ce7e516859ae653c752f6f68d`.

## Windows offline preview 224

Extract the local Mill-Offline-224.zip to a short path. Start **Open Offline.cmd** and check for **OFFLINE MOCK**. Select Diagnostics and double-click M01 to request its local wiring finder page. Alternatively open Wiring/finder.html directly. Use Wiring/legend.csv for the device list. F12 shows control codes and Shift+F12 shows the current tab legend. D20 is the optional synthetic recording control.

The ZIP contains 60,952,954 bytes. SHA-256 `e2a3fe951dcacc0ee8a03cafb0fbdb6690835198668e6a4439e005f4c3b4c9e5`.

The reviewed source matched 514 files at tree 8fd022bd1d6ab68b161c96fbb149741dd188df19. PyInstaller 6.22.3 built the app on 92a0829 with the main finder added. The optional recording and updated external inspection registry were included before final captures. Seven source overlay cases passed. The frozen offline demo and eight pairs of inspection captures completed, D20 appeared without a temporary code, and all 382 package files verified before and after the restored demo. Desktop browser dispatch from the executable remains unverified.

This local review predates Claude’s floating-point readback adjustment ba447eb. It uses simulated data and has no live controller support.

## Windows offline preview 200

Extract Mill-Offline-200.zip locally. Run **Open Offline.cmd** and verify **OFFLINE MOCK**. In a new session use **Edit → Open**, choose plate-mm-v2-G21.txt and press **Preview**. Compare plate-mm-v2-G20.txt. Opening does not stage the file. If the Samples directory was moved, browse manually using All files.

The local ZIP contains 61,423,029 bytes. SHA-256 `6c4eadf92cba7d8ba365886ed99b8965c20df00f58570f2ab5f390d026ec8eff`.

PyInstaller built GUI tree 5947213d719b9b3e4899834698af32b818969ccb with the generated synthetic viewer. The queue matched 508 source files. Both captures and the restored offline demo exited zero. All 378 package entries verified before and after restored startup. Five editor tests passed on proposal b54a115 with file selection simulated. Qt directory filtering matched all four sample names. SIM and LIVE filters are unchanged.

Interactive Windows follow-up 201 used the packaged executable and **Offline mock**. The first **Edit → Open** displayed all four plates under Samples with the Offline programs filter. After cancel and reopen, entering plate-mm-v2-G21.txt in File name opened the saved text. **Preview** reported 131 moves. The editor displayed **Not loaded in controller** both before and after Preview. The app closed and all 378 files still matched. This checks editor behavior only. The preview count is separate from the LinuxCNC interpreter trace.

## Windows offline preview 195

Extract the local Mill-Offline-195.zip to a short path. Run **Open Offline.cmd**, confirm **OFFLINE MOCK** and follow **Start here.txt**. For wiring review open Wiring/finder.html and filter by HOLD topic. Compare LSX with the [drive enable trace](hardware/schematics/legend.md#drive-enable-trace). The editable drawing is Wiring/docs/hardware/schematics/qet/3040.qet.

ZIP size 61,418,231 bytes. SHA-256 `29346cd7a8754c58b526b575217848b5f8be04b8bf3f51c3cc5b2c37f7099166`.

This refresh reuses the verified 188 runtime. The queue at d9546ae reproduces e8da169. Only SIM tests and Claude's handoff differ from GUI tree e83c689. All 508 exported source files matched. Both offline captures were regenerated. All 378 packaged files matched after extraction and again after a restored demo screenshot. Runtime files matched 188 byte for byte. The finder, legend and editable QET matched main at d9546ae. The static comparison covered 21 XYZ endpoint sets, shared permit, gate inputs and mode and scale bindings. Hardware startup remains inhibited.

## Windows offline preview 188

Local Mill-Offline-188.zip, 61,422,069 bytes. SHA-256 `8efadb89fec6c8c0b5cea060208bf8cbdd9bba4d74b97486d5734836aab05bc2`. Extract to a short path. Use **Open Offline.cmd** and confirm OFFLINE MOCK. Follow **Start here.txt**. Use the preview 170 build steps with the queue at b7d592a and current packaging helper.

The GUI source tree e83c689 combines aaa1030, refresh 178 and walkthrough 187. All 508 clean source files matched. This is the [interrupted SIM rehearsal](measurement-record.md#p91-interrupted-sim-shift-187) source revision. The Windows executable itself uses the mock. Two offline captures succeeded. All 378 manifest entries matched after extraction and after the restored executable rendered a demo.

Under Wiring/docs/hardware/schematics, open legend.md and qet/3040.qet. Both matched the master files byte-for-byte after extraction. All direct local file links from the legend resolved. Supporting notes can reference additional repository material. The PDF and finder remain at the top of Wiring. The packaging check compared the QET schedule, disabled panel defaults, both cabinet button sources and 15 XYZ net endpoint sets. Review J has 68 open paths. No native QET editor round-trip, firmware acceptance or physical approval is implied.

## Windows offline preview 170

Extract Mill-Offline-170.zip to a short path and run **Open Offline.cmd**. Confirm OFFLINE MOCK. In Diagnostics choose **Open synthetic XYZ scale recording in browser**. The local recording is independent of GUI commands and machine data.

The queue at a80ba4a combines GUI 94c47bd and five pending proposals in ade68270. Export with `git -c core.autocrlf=false archive` to preserve the wiring digest. Keep one clean export for verification. Before PyInstaller, run `python tools/build_loop_view.py BUILD_COPY/docs/hardware/schematics/scale-replay.html` from main. Follow the preview 90 capture and packaging steps below with the current packaging script.

All 506 clean source files matched. Both offline captures and the restored demo exited zero. The button appeared in the inspection sheet and the bundled HTML matched regeneration. Browser dispatch was mocked in the GUI test. All 366 packaged files matched before and after restored launch. Local ZIP size 61,281,057 bytes. SHA-256 `1f2af048d4d82cce1acb39b057a6230f80c5faf29175f5fea1308804885198a3`.

## Windows offline preview 166

Extract Mill-Offline-166.zip to a short path and run **Open Offline.cmd**. Confirm OFFLINE MOCK. The [setup card](offline-setup.md) follows Claude's first layout update. Compare shots/01-manual-plain.png and shots/02-run-plain.png. Run now shows cabinet indicators and overrides. The ribbon reports work coordinates and commanded spindle state.

Local ZIP size 61,263,899 bytes. SHA-256 eaa440ac9b7516ec0fdb307ee73d8202f08b3a6ebeb9eeae9c0d069cdab4a8bb. Queue at main 6e6a0c2 combines GUI 94c47bd with four proposals in tree 2b76186. Use the setup card from this release for packaging. All 506 source files matched and all four sample digests matched retained SIM jobs. Both offline captures succeeded. All 365 files matched before and after the restored executable rendered the demo. Optional pyqtgraph.opengl was unavailable. This verifies offline packaging and rendering only.

## Windows offline preview 164

Extract Mill-Offline-164.zip to a short local path. Run **Open Offline.cmd**, confirm OFFLINE MOCK and use the [setup card](offline-setup.md). Use the bundled Wiring folder for proposed terminal routes. The four samples match the retained [LinuxCNC cycles](program-handoff.md#full-sim-cycles-112). These are offline examples.

The ZIP is 61,355,859 bytes with SHA-256 1885da9fb73445a09de6e31960cf6fd20f2ebf4ee4ddfb2cd9d8071c8d84031f. The queue at main 3cde1db combines GUI cd31b21 with setter return and wheel recovery proposals 114763e, a23e470 and 24d34d2. The clean source export matched 504 files in tree 6ed10d37. Both offline captures succeeded. All 365 files matched after extraction and again after the restored executable rendered the demo. Optional pyqtgraph.opengl was unavailable.

This checks packaging and offline rendering. The Windows mock cannot exercise the LinuxCNC HAL changes, establish physical wheel validity or verify clearance.

## Windows offline preview 148

Extract Mill-Offline-148.zip locally and launch **Open Offline.cmd**. Confirm OFFLINE MOCK. Follow the [setup card](offline-setup.md). Inspect the motor coordinates in Diagnostics and the probe calibration units. This build includes the adopted probe fixes through 139. The Windows mock cannot exercise HAL or prove physical motion.

The local archive is 61,351,103 bytes. SHA-256 is 4b33bfb871e42028e8918432f1c173a68587d34f088305b9d0528d150647d349. Use the queue at main 26ef190 to reproduce source tree fd5281b5 from GUI a09a121 plus pending HAL review 146. All 503 source files matched. Both offline captures passed and all 365 packaged files matched before and after the restored executable rendered a demo. Optional pyqtgraph.opengl was unavailable.

## Windows offline preview 133

Extract local Mill-Offline-133.zip to a short path and launch **Open Offline.cmd**. Confirm OFFLINE MOCK. In Edit choose Open and All files, then preview a text file in Samples. Start here.txt walks through changing model and output units. No cycle start is needed. The four sample hashes matched the [SIM records](program-handoff.md#full-sim-cycles-112). The Windows mock does not run the LinuxCNC interpreter.

The ZIP is 61,350,215 bytes with SHA-256 14213e8ba35c52308eac1fff0f8a53b71d1f6020f5c2750a8a6971252d119d0f. Review 4f722f4 matches adopted GUI 0555ac8 except for the Claude handoff. For this build use the queue from main 895bd7c. All 503 clean export files matched the build inputs. PyInstaller wrote caches into the build tree, so use a second clean export for package_preview.py. Optional pyqtgraph.opengl was unavailable. Both offline captures succeeded. All 365 files matched after extraction and again after launching the restored executable for a demo capture. This verifies packaging and rendering only.

## Reproduce the inventory

### Portable Windows preview 126

Local Mill-Offline-126.zip (61,336,118 bytes) uses GUI proposal 080f7e7 and the wiring finder from main 86f7a03. SHA-256 is `368c2ca59e294756411ea30a05952c377da3bb5252667b14a30ff34ba3db866e`. Extract to a short path and run **Open Offline.cmd**. Open Wiring/finder.html for terminal lookup or use the included revision J PDF and conductor CSV. Diagnostics M01 through M06 show drive and encoder traces. The mock has no physical position readings.

All 503 source files matched the reviewed tree. The two offline captures exited zero. All 360 files matched before and after launching the extracted executable for a fresh offscreen demo capture. Optional pyqtgraph.opengl imports were unavailable during the build. This Windows package does not verify LinuxCNC operation or hardware.

### Portable Windows preview 116

Local Mill-Offline-116.zip (61,234,807 bytes) combines b5e39e7 with main drawing data from cff8556. SHA-256 is `d8eeb6aa791bd1085e4c2809a12309bf3675cf571abe9798e357823152066690`. Extract and launch **Open Offline.cmd**. Run now separates file and controller units and identifies start pose in bounds. Both captures exited zero and 357 restored files matched. As in preview 107, optional OpenGL imports were unavailable. This package is an offline mock.

### Portable Windows preview 108

Local Mill-Offline-108.zip (61,234,890 bytes) reuses the preview 107 executable with updated diagnostic-wiring.json and fresh offline captures. SHA-256 is `77d49b93363f1320627dbc9365d276f5e7aeaab029941e9395bba30fe03a854d`. Extract and run **Open Offline.cmd**. In Diagnostics select M01/M02 for X, M03/M04 for Y or M05/M06 for Z. Scroll within the trace for E04B scale feedback. These references describe the design only. Both captures exited zero and 357 files matched after extraction.

### Portable Windows preview 107

Local Mill-Offline-107.zip (61,208,274 bytes) combines 2cfeba1 with the revision J drawing data from fbfd4e6. SHA-256 is `48b95efdee144111780ed56f5d818ab5dee021fcfeaf3e97f2ba2802dc788a26`. Extract to a short path and open **Open Offline.cmd**. Select a Diagnostics row for design references.

Keep the clean export for replay. Build from a separate copy with main's docs/hardware/schematics/diagnostic-wiring.json added at the same relative path. Follow the preview 90 capture and packaging steps below. The current packager checks the bundled drawing digest before archiving. Both captures exited zero and the Diagnostics image showed M01 on E04. A fresh extraction matched 357 files. PyInstaller warned about optional pyqtgraph.opengl imports. No OpenGL test or controller run was performed.

### Portable Windows preview 94

Local Mill-Offline-94.zip (61,204,799 bytes) includes proposals 77 through 94 from the queue at 6b853ad. SHA-256 is `372885cb59bbee6d8d157c407fdfdd678a2dbb712122b8e284baf11cc2612701`. Extract under a short path and use **Open Offline.cmd**. Follow the preview 90 build procedure below with tree d0b6aef50ad07b0e871b385a96b7644fd9822fdf.

All 495 source files and 356 extracted manifest entries matched. The restored executable exited zero in offline demo capture. Only 216 pixels differed between the two 1920 by 1080 captures, confined to x 1866-1889 and y 95-104. PyInstaller skipped pyqtgraph.opengl because OpenGL was absent. No GUI import of that module was found. Live joint error recovery still needs SIM evidence.

### Portable Windows preview 90

Local Mill-Offline-90.zip includes proposals 77 through 90 on GUI 06cd0a2 using the queue from main a1a906b. ZIP SHA-256 is `3dcf81d50853b654d1c5d81eae27037b23df3df3a63e6643c3f4a259375af587`. Extract under a short path such as `C:\Mill`, open **Open Offline.cmd** and follow **Start here.txt**. This is a mock rehearsal. Live scale capture and following error require controller data.

For maintainers, verify the clean source with replay_gui.py before building. Use the GUI PyInstaller spec with external work and distribution paths. In the fresh distribution root run the bundled executable offscreen with `--mode offline --demo --inspect-sheet shots` and then `--mode offline --demo --screenshot demo.png`. Both exited zero. From main with the build environment run the following command.

~~~text
python -B tools/package_preview.py CLEAN_GUI_EXPORT DISTRIBUTION_ROOT NEW_SHORT_RESTORE_PATH
~~~

Keep an untouched source export for replay because PyInstaller can add bytecode caches. The 495 non-cache source files matched the clean export for tree 3937d80e113e56620744bf365d85f639ecafc3b9. Eight plain and annotated image pairs decoded at 1920 by 1080. All 356 manifest entries matched on extraction. This does not certify binary reproducibility or native LinuxCNC operation.

### Portable Windows preview 83

Extract the local Mill-Offline-83.zip to a short path such as `C:\Mill`. A long nested extraction failed on a bundled pyqtgraph license filename. Before opening the preview, compare the ZIP SHA-256 with `db21e3d49653624ee8d14522161121666385facf47c23502b2f8faf7462c10c8`. Run `python -B tools/verify_preview.py C:\Mill\Mill-Offline-83` from the repository if Python 3.11 is available. The internal manifest checks file integrity only. Open **Open Offline.cmd** and follow Start here.txt.

Queue from main 20e750c, GUI 06cd0a2 plus proposals 77 through 83, tree 89f1162167165792ab3e02e20157b3a0597446c0. All 495 extracted paths and digests matched before packaging with the GUI PyInstaller spec. Both offscreen demo and inspection runs exited zero. Eight distinct 1920 by 1080 plain and annotated pairs decoded. Clean short-path extraction matched all 356 manifest entries. The archive is local and includes pending review changes. No native SIM or hardware qualification.

### Windows offline preview 81

From main `8e95f2f`, use `python -B tools/replay_gui.py --verify-copy <extracted-tree>` against tree `2cfac493cb5fa1832e82f2feba3b02f6332c9e50` (GUI 06cd0a2 plus proposals 77 through 81). All 495 source paths and digests matched. Built with PyInstaller using packaging/industry_mill.spec.

Local `Mill-Offline-81/Industry Mill 3040/Industry Mill 3040.exe` SHA-256 is `e8df8e80e817f04250a7c8facaa5ddcb3c43f730b5d97145aa279004d46f4fab`. Keep the whole folder together. Launch via Open Offline.cmd. F12 identifies controls for feedback.

Both offscreen packaged invocations exited zero with `--mode offline --demo` and either `--inspect-sheet shots` or `--screenshot demo.png`. Eight plain and annotated pairs decoded at 1920 by 1080 and each pair differed. The widget index includes OFFLINE MOCK. This checks rendering and packaging only. No native SIM or hardware results.

### MVP 79 source recovery

Use main `f255d4ee34d3475044aa39882ae85e3f530a16b5` and GUI `913a49bb458a7985e118e2aebb30c648882f5a89` in the archive procedure below. GUI includes proposals 77–79 pending adoption. The review inventory links file digests to these two revisions. See the [evidence index](#evidence-index) for the physical release gaps. No installed firmware or approved parameters are included.

| Local file | SHA-256 |
| --- | --- |
| Mill-MVP79-Recovery.zip | `c9b76137cf4d5c8ebc2804e052c7a09dee7f8107c44c72868e264722232f3fc8` |
| inventory.json | `0af982a1e01818b9479875d3a322f37f0dadee429552810313f7344ca17c84dc` |
| Mill-Offline-79 / Industry Mill 3040 / Industry Mill 3040.exe | `0b8689d23b633da811e82fd7b1732a2431a12a43c35fc7289a8c19560fd622c4` |

Verify the ZIP digest independently, extract into a new short path and use Restore.cmd with Python 3.11. The Windows rehearsal used the equivalent Python command. All 565 main and 491 GUI files matched before and after testing. Static SIM checks covered 20 modules, 228 endpoints, 25 GUI pins, shared limits and 21 wheel entries. Ten offline tests passed across test_absent_setup, test_manual_setup, test_manual_states and test_window_recovery. PyInstaller built the desktop preview from the restored GUI. The packaged executable exited successfully with `--mode offline --demo --screenshot demo.png`. The executable digest covers only that file. Keep the entire preview directory together. The [setup card](offline-setup.md) was added beside the preview after archiving.

### MVP 75 source recovery

Use main `23519a064386d2973c07310e70dc64a654d2a061` for Review J and GUI `6881a1f5aa3c5864bb4e8fb302a823db2935d279` for proposals through 75. These are review sources. The GUI includes unadopted changes. Preserve the two directories separately.

| Local artifact | SHA-256 |
| --- | --- |
| Mill-MVP75-Recovery.zip | `1c6145c5fbfd42dfbdd6a42e7d801f075042c7ef0c89d6c6ba2c79908508aab2` |
| inventory.json | `22a6e2f8853c3f895524f2ce88e71b57a890fb9d2efb3cedae2aea211bc3499f` |

Check the outer digest with `Get-FileHash .\Mill-MVP75-Recovery.zip` before extracting into a short new path. Leave main.zip and gui.zip intact. Run Restore.cmd with the Python 3.11 launcher. The restore itself uses only the standard library. The included README provides the Linux command. There is no installed runtime or private controller backup.

To rebuild, use the two revisions above in the archive and inventory commands below. From a checkout containing [package_recovery.py](../tools/package_recovery.py), run `python -B tools/package_recovery.py "$out" Mill-MVP75-Recovery.zip` with a new output filename. This also checks that the GUI tree matches the final review checkpoint in archived main. A rebuilt container can have a different digest across Git versions. Verify the inventory independently.

The Windows rehearsal ran the Python command from Restore.cmd on a fresh extraction. All 552 main and 488 GUI files matched before and after checks. The restored static SIM audit covered 20 modules, 228 net pins, 25 GUI pins, shared positive limits and 21 wheel lookup entries. QET and PDF checks matched all 16 sheets, 96 conductors and 234 annotations. With the separate offline environment, 25 launch, no-probe setup, editor layout and log-detail tests passed. Native SIM and target installation remain open.

### MVP 62 source recovery

Use main `002feb8a15a5b4571f4f0dc4348e035549932259` and combined GUI `e76b60bc4a3452a01cd26a20ff01207f4d156027` in the PowerShell example below. The verified inventory SHA-256 is `a4746b5ab5ee31ce759b32d1bf9928221657b2b7d63e3cd3a2458cbb7ca37275`. Use main for Review H, the three scales and wiring records. GUI includes proposals through 62.

The local Windows package `Mill-MVP62-Recovery.zip` has SHA-256 `9c000f46ed4844f74e025b15b8fb4148f67f0088e9873ce3e052b09a584c0f4c`. Check the outer digest before running bundled scripts. Extract once to a short new path and run Restore.cmd with the Python 3.11 launcher. Keep the inner ZIPs intact. The restore needs neither Git nor network access.

A fresh package extraction and Windows restore matched 548 main and 487 GUI files. The restored static SIM check covered 20 modules, 237 net pins, shared limits and wheel routing. All files matched again afterward. No target dependencies, private operator data or machine approval are included. The earlier baseline below has separate regression evidence.

### Published source restore at 463e9a8 and 5fb0848

The restored GUI passed 1,026 offline tests in 702.80 seconds. Both ordered collections matched the execution journal. After testing, all 508 main and 472 GUI files still matched the inventory.

On Windows, two inventories verified the same archive pair and returned SHA-256 `9b009d0193789cb9a5c9138b9d0c07dade795162e35637e9a33bc5133a117934`. Main 463e9a85e9ecd768daf44a765d7c56fecd7461c2 supplied 508 files. GUI 5fb08489098f32647819c69e2d1287ff0b9c596f supplied 472 files through proposal 43. The later GUI review queue and the new [maintenance checklist](maintenance-guide.md) are outside this archive pair.

The restore verified all 980 files. A fresh Python 3.11.9 environment installed from the local wheel cache with hashes required and no package index. The dependency check passed. Main ran 136 tests with 135 passes and one POSIX mode skip. All seven offline diagnostic checks passed. Git Bash parsed the five entry scripts. All 980 files still matched at this checkpoint. This records a source rehearsal only. Target permissions, installed firmware, private backups and physical release remain unverified.

The main inventory cross-checks the committed [Mesa checksum list](../reference/mesa/SHA256SUMS) against the Git bytes of both 7i95T firmware and pin-file pairs and all three manuals. Every additional file under reference/mesa also needs one matching checksum. Missing, empty, duplicate or mismatched entries stop report creation. This checks internal consistency only. Vendor provenance, installed firmware and board identity require separate evidence.

On Windows, main 5e4a1ab and GUI 3d4ec76 passed paired archive verification for 503 and 461 files respectively. The resulting inventory SHA-256 was `a48b9b7df25e75726500fb1d3b1d6b842c77a4b183572b371ce8d1c248119a22`. The historical 404/390-file example below also reproduced its original digest with the check enabled. Neither pair includes the ten pending GUI proposals.

The inventory now checks the current GUI script contract before writing a report. The five entry points below must have Git mode 100755, the current `#!/usr/bin/env bash` header, LF line endings and no NUL bytes. Review intentional interpreter changes with the runtime requirements. After [paired extraction](offline-recovery.md#maintainer-rehearsal), run the following from the restored GUI root on the isolated Linux host.

```bash
for file in launch_gui.sh config/sim/display.sh run_tests.sh tools/run_sim_tests.sh tools/setup_mill_venv.sh
do
    test -x "$file" && bash --noprofile --norc -n "$file" || exit 1
done
```

On POSIX, check_restore.py also compares each regular file's full permission mask against the restore helper's 0644 or 0755. A group or other execute bit alone cannot establish owner execution. Run the offline regression separately to check actual behavior.

Windows replay on 15 December 2026 reproduced inventory SHA-256 `bd2bbb4d918e96ca9f8ef1fc86f1feba1beb5a42b0e34056d35b8ce5c2afbabd` for main d2ffd95 and GUI f40797b. All 896 files matched and Git Bash parsed all five scripts. The permission comparisons were tested with synthetic masks. Native Linux filesystem checks remain outstanding.

From the repository root, with both commits available, use a fresh empty output directory outside the checkout. The example uses PowerShell. Substitute the intended full commit IDs for a new review. The generator reads committed Git objects only. Uncommitted changes, local runtime data and unmerged review branches are excluded.

~~~powershell
$main = '1ddfcc3394aee7790336186cfc62a543b7fc64bd'
$gui = 'a536b671d3877aaae9a8ad2e5695d79b07eacfc8'
$out = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
git -c core.autocrlf=false archive -o "$out/main.zip" $main
git -c core.autocrlf=false archive -o "$out/gui.zip" $gui
python -B tools/release_inventory.py $main $gui --archives "$out/main.zip" "$out/gui.zip" --output "$out/inventory.json"
Get-FileHash "$out/inventory.json"
~~~

Two runs against these commits returned the same inventory SHA-256, `6b73524df6d9c5a16842826a1c25879682c86292adcdf56352cbb58b9146f3b3`. Main contained 404 files and GUI 390. The verifier compared names, sizes and SHA-256 of uncompressed file bytes. Git modes are recorded. Extraction permissions, empty directories, executable behavior and dependency availability are outside this check. Omitting both archives leaves archive_bytes_verified false. Output must be a new file. On any error, discard incomplete output and repeat in a new directory.

## Six-patch restore

Repeat the inventory commands with main d55febb124279b07631e4b043a26de2a04849838 and GUI bef6ef13295358fa7387a1634b8ce92703a66679. The inventory SHA-256 was `1de9ed3d61ef1288fe2ebf4af50fe484d7e0d7c21173633724f1d6c2c882c905`. A default Windows archive failed the PROJECT_PLAN.md size check. With core.autocrlf=false both archives passed. After extraction, check_restore.py verified all 441 main and 405 GUI files before tests.

Using the existing isolated Windows mock environment, main passed 43 tests with one platform skip. The restored pair passed static SIM checks, four diagnostics, three display, one interruption, five arc and three editor tests. The restored GUI passed 505 tests in 436.71 seconds across tests/logic, tests/backend and tests/gui with extended temporary paths. These results cover a source restore using an existing interpreter. Target installation and owner approval remain outstanding.

## Nineteen-proposal source restore

The Windows trial used main `472d3874253ad4459f4ff123c23c33bb5faf8d3a` and [GUI 356d90f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/356d90fd9300982fd9fb2af0a6c19f6b3c39e845). The inventory digest was `4fdfd74390cc54c4c0e68f32967a5b65a5bcb51c5602b18b31b80ef0edce15cc`. Run [the recovery procedure](offline-recovery.md#maintainer-rehearsal) from a trusted main checkout containing restore_sources.py. This helper was developed after the archived main revision.

Both the initial extraction and an independent restore using the helper matched 446 main and 421 GUI files. A fresh CPython 3.11.9 environment installed the restored Windows lock from a local wheel cache with hashes required and no index. Dependency checks passed. The restored main suite passed 52 tests with one POSIX skip. Both tool restart cases, three display, three editor, one mock shift, four diagnostics and five arc tests passed. Static SIM comparison covered 19 modules, 191 net pins and 25 GUI declarations. All 867 source files still matched afterward. This Windows trial leaves POSIX permission recovery and native startup open.

The initial extraction also passed all 692 GUI logic, backend and widget tests in 462.14 seconds using the existing isolated Windows mock environment, extended temporary paths and pytest cache disabled. All 867 source files matched again after pytest. The separate fresh environment above ran the targeted checks. The [full-window unit comparison](software-interface.md#p84-running-and-paused-display-units) passed on both the clean GUI base and combined review.

## Twenty-four-proposal source recovery

An independent full GitHub clone at main c8d26f9 reproduced the [review queue](gui-integration.md#reproduce-the-combined-changes) through tree `b9dfd9bd5c582ab838b1bcf88600df2787447e2f`. The clone stayed clean. Its archive matched all 426 relative file names and SHA-256 digests in the original archive and the extracted Windows test directory during the offline run.

From main, use `python -B tools/replay_gui.py --verify-copy PATH_TO_EXTRACTED_GUI` before and after the tests. Use the matching historical queue if more reviews have since been added. Keep virtual environments and logs outside the extraction. Use Python `-B` and pytest `-p no:cacheprovider` to avoid new cache files. Missing files, extra files, linked paths and changed bytes require investigation. The check does not compare empty directories, executable permissions or the installed runtime. It cannot verify recovery of machine data.

An independent extraction of that clone's archive passed the following checks from main 9378c72 using the existing Windows test environment. The replay verifier still matched all 426 files afterward.

| Check | Offline result |
| --- | --- |
| Tool data across process restart | Exact dimensions and notes persisted after acknowledgment and timeout |
| Display, diagnostics and arc bounds | 3 display, 4 diagnostics and 5 arc tests passed |
| CAM, Run and shift | 4 editor tests, the Run unit matrix and the shift with single-block recovery passed |
| Static SIM contract | 25 GUI declarations, 19 modules and 191 unique net pins checked without starting LinuxCNC |

## Evidence index

| Item | Evidence to retain | Acceptance boundary |
| --- | --- | --- |
| Electrical | [QElectroTech](hardware/schematics/qet/3040.qet), [legend](hardware/schematics/legend.md), [paths](hardware/schematics/paths.csv), [register](hardware/io-register.md) | Reconcile actual revisions, terminal numbering and point checks at P5 |
| Firmware | [Candidate routing](hardware/firmware.md) and [reference checksums](../reference/mesa/SHA256SUMS) | Record observed installed identity and pin report independently |
| Software | Both commit IDs and file inventories, [runtime constraints](../runtime/README.md), [GUI handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a536b67/agent-sync/claude-gui.md) | Identify integrated commit, target package versions and actual load list before approval |
| Parameters | [Survey](hardware/survey.md) and approved parameter export held privately | SIM configuration and tool table are fixtures only. Record reviewer and approved export digest |
| Tests and limitations | [Status](../STATUS.md), [handoff](../agent-sync/HANDOFF.md), [commissioning checklist](../commissioning/README.md) | Link each run to exact commits, mode, date, environment, results, exceptions and reviewer. Never credit an overlay run to an unmodified branch |

See the [offline recovery and incident guide](offline-recovery.md) for post-extraction checks and escalation.

## P10.3 change ownership and retest

Proposed roles pending owner confirmation. Jacob controls machine release and rollback. The change author records affected IDs, old and new digests, rationale and evidence. A reviewer checks the diff and verifies the affected gates before sign-off. For changes spanning categories, combine rows.

| Change | Responsible reviewer | Minimum evidence to renew |
| --- | --- | --- |
| Firmware or pin allocation | Controls reviewer | P2 pin ownership and resource review, P4 signal audit, P5 physical point record, P6 affected axis checks |
| Electrical, panel or supply | Qualified electrical reviewer | P3 drawing, legend and load review, P5 point and inhibit records, affected P6/P7 checks |
| Motion, units, homing or limits | Motion reviewer | P4 unit and travel fixtures, P6 axis records, P8 display checks and P9 reference comparison |
| Launcher, UI or backend | Software reviewer | P4 mode isolation, fault, reconnect, command lockouts and SIM regressions, P8 operator workflow |
| Tooling, offsets or CAM post | Setup reviewer | P4 revision and subset checks, P8 tool persistence and cancellation, P9 exact program digest and measurement comparison |
| Runtime or packaging | Maintainer | Isolated restore, dependency report, executable permissions, offline suite, SIM startup and shutdown |

For each proposed release, retrieve both copies independently into isolated locations. Verify against trusted commit IDs, run the documented offline and SIM suites from clean environments and compare results to the recorded baseline. Keep private backups separate. Escalate mismatches to the owner and retain the last accepted revision. A matching inventory alone cannot release a machine.
