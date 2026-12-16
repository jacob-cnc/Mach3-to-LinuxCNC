# Mill SIM transfer 213

**Engineering review only.** Keep physical startup inhibited. Both coolant pumps remain manual.

| Source | Git object |
|---|---|
| Main | `57952bd8a43345e470d217366d5bce7a10b75237` |
| Adopted GUI | `e10dd62a438128f8c346dc34d9b8a8d05320ada7` |
| Combined tree | `bc8e2e48c500868c94165036c5a278761f62590e` |

## Restore the transfer in one command

Use Python 3.11 and the [standalone restore script](../tools/restore_bundle.py) from a trusted checkout. Place the script beside Mill-SIM-213.zip. From that folder, choose a new destination under a short path.

~~~sh
python -I restore_bundle.py Mill-SIM-213.zip Mill-source --sha256 d7628e14606ee4477541b65431a79c4d7f59f2f234ff39b5b21ff8b50195bc5a
~~~

Use the published digest above only with the original transfer. The script checks the entire ZIP before extracting the three expected files into a temporary folder and running the verified copy of restore.pyz. A successful Windows run verified 946 source files. A wrong digest and an existing destination both stopped without writing files to the target. The script does not install packages or start LinuxCNC.

## Rebuild and restore

From a clean clone with both histories and the updated builder, use new output paths.

~~~sh
python -B tools/integration_archive.py 57952bd e10dd62 ../Mill213 --bundle ../Mill-SIM-213.zip
~~~

Two builds produced identical inner files on Windows. The local transfer ZIP contains only these three files. Verify the outer digest before extracting to a new folder, then check the restore helper against this independent record before running it. From the extracted folder run the command below with a new destination.

~~~sh
python -I restore.pyz review.json Mill-review.zip Mill-source --sha256 55e4d0c3822977aac2bf5e108e25b109bb48cc348c43aa7ccd289cba07876a2f
~~~

| File | SHA-256 |
|---|---|
| Mill-SIM-213.zip | `d7628e14606ee4477541b65431a79c4d7f59f2f234ff39b5b21ff8b50195bc5a` |
| Mill-review.zip | `7def54c8b2148320db80efdc66ec63a02a4e86679cff3208961a1e3cf0b96b9c` |
| restore.pyz | `5876f42a12f10e8bb3e366ee6f339dffc0ec1318cae0b63881f8d45eb867d3df` |
| review.json | `55e4d0c3822977aac2bf5e108e25b109bb48cc348c43aa7ccd289cba07876a2f` |

The package includes sources and drawings. Obtain Debian dependencies separately. It predates this manifest and the new --bundle option. The optional restart test from 8a5a483 remains separate.

## Windows restore

The helper verified 946 files. From the restored root the following commands passed.

~~~sh
python -B docs/hardware/schematics/qet/check.py
python -B docs/hardware/schematics/legend.py --hal config/live/hm2-7i95t.hal
python -B tools/check_plate_cycles.py --feed-edits
~~~

The checks covered 16 folios, 274 symbols, 96 conductors, 68 open paths, 21 XYZ net endpoint sets, gate and scale bindings and four edited plate outputs. Open paths and physical commissioning remain unresolved.

## Restored Debian shift

[Selected serial output](../runtime/bookworm-213.txt) covers the same transfer files in a fresh Debian 12.15 guest running LinuxCNC 2.9.6. The restore verified 946 files and runtime setup passed. The [walkthrough](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/e10dd62/tools/sim_walkthrough.py) ran with MILL_SIM_SHIFT=1, Qt offscreen and a temporary SIM profile.

Start before Check was refused. The checked demo paused and resumed with one program dispatch. The walkthrough verified unchanged staged bytes and final work XYZ (0.25, 0, 0.25) inches, then switched Machine Off. LinuxCNC exited zero. Temporary screenshots were discarded with the guest. Visual review, physical inspection and part measurements remain open.
