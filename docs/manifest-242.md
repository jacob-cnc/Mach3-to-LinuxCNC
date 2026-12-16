# Integrated SIM review 242

Windows source restoration and offline review only. Physical startup stays inhibited. Both pumps remain manual. This transfer includes the adopted finder, probe entry guard, jog help, compact wheel indicators and draft conflict script. It excludes the pending R15 mock patch and restart test 238.

| Input | Git object |
| --- | --- |
| Engineering | f6d5f5d6d74f1f8a848c668951e9f2dceb788393 |
| GUI | a8335e38c205d39adc9ec8826f95869682759426 |
| Combined tree | 26b1f30a73e943c7bb1bef78cb163a1368ab784f |

## Restore

Use Python 3.11 from a trusted main checkout with the transfer in the parent directory. Choose a fresh destination.

~~~sh
python -B tools/restore_bundle.py --sha256 c9293599cf63cd10e47c3d9d4046b474685177a1cc5cf48ae6109356622106d6 ../Mill-SIM-242.zip ../Restored242
~~~

| Transfer member | SHA-256 |
| --- | --- |
| review.json | ecd4a56b2eb30a00189d0624e295bc490401b70c5d1326a039294bed4d888c59 |
| restore.pyz | 5876f42a12f10e8bb3e366ee6f339dffc0ec1318cae0b63881f8d45eb867d3df |
| Mill-review.zip | 7a4b8013085daf3671dba1016d3d62c29b713d74877f45e86131694f1dddc2b7 |

## Windows evidence

All 970 inventoried files matched on restore and after the checks below. All configuration and reference files from review 228 retained their hashes and modes. The [controlled file list and outstanding approvals](manifest-228.md#p101-controlled-files) remain applicable. Controller results from earlier transfers remain tied to their own revisions.

- QET and legend checks matched 16 sheets, 274 symbols, 96 conductors, 68 open paths and 21 XYZ endpoint sets against the draft HAL.
- Edge ran a temporary instrumented copy of the restored [overhead map](hardware/schematics/overhead/README.md) at 1416 and 492 pixels wide. The toolbar remained visible after panning to maximum scroll at maximum zoom, selecting M01, I10 and O04, and resetting.
- 76 offline Qt checks passed in test_wheel_status, test_layout_batch1, test_probing_tab and test_diagnostics_tab.

This transfer is independent of Windows executable preview 239. No controller or machine was started by the restore.
