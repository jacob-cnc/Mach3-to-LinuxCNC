# GUI integration queue

Reviewed against [Claude a536b67](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/a536b67). Each row is a separate proposal. Confirm equivalent changes on the target before applying. Main carries evidence and review links. No proposal below has been credited as integrated.

| Scope | Proposed delta | Replay on integrated GUI |
| --- | --- | --- |
| Tool feedback | [b9dec4e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b9dec4e) only | tests/gui/test_tool_feedback.py |
| Editor review | [d9b891b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d9b891b) | tests/gui/test_editor_revision.py and main tools/check_cam_editor.py |
| Single-block wait | [05fc771](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/05fc771) | tests/backend/test_active_load.py |
| Explicit launcher | [6eff936](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6eff936) | tests/gui/test_launch_contract.py |
| Fault without description | [0663317](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0663317) | tests/backend/test_fault_state.py and tests/gui/test_manual_states.py |
| Run spindle command | [b2850f4 then 5591cc8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/compare/a536b67...5591cc8) | tests/gui/test_run_spindle.py |
| Manual tool setup | [75424c8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/75424c8) | tests/backend/test_manual_setup.py, tests/backend/test_tool_file_guard.py and tests/gui/test_table_lock.py |

For the combined offline trial, the deltas applied in table order to a temporary Git index at a536b67 without conflict. Resulting tree 43bf78902f264eaebc0a245e39554bac21c6e692 contains 16 changed files. This tree identifies the test inputs only. Recheck behavior after any integration, particularly shared edits to machine/interface.py. A clean application alone proves no runtime behavior.
