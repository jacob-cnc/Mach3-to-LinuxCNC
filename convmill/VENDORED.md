# Vendored: convmill.link

The live link between Conversational Mill (CAM) and this mill GUI. The CAM owns the contract, and the mill vendors it pinned (Conversational-Mill `docs/review-decisions.md`, "Shared components": "Mill GUI vendors a pinned pure-Python contract package").

- **Source** - https://github.com/jacob-cnc/Conversational-Mill
- **Commit** - `73ed34d76f0ca2b86c294c2d972a594cea814364` (branch claude/project-thread-yn7n9i)
- **Path** - `convmill/link/` copied unchanged to `convmill/link/`. `convmill/__init__.py` here is a stub, not the CAM's.
- **Design** - Q9 in the CAM repo's `agent-sync/claude-cam.md` (open for Jacob and Codex review).

| File | sha256 |
| --- | --- |
| `link/__init__.py` | `a75c4560aa1b42778eff631668c8357718015c7bed86f245728c2db06e5d019b` |
| `link/peer.py` | `f5707cbe76e287a9b2019c038e300deb45e09461ba90b88a00c8f440b8059fc1` |
| `link/protocol.py` | `bb08fa44df8f5f5751f7d114218fec5ef5e3be07e0de05d3baf0ad469d164c2c` |
| `link/testmill.py` | `1d5f0c0cb24d4542d073cec72b9092eb1d8c76e17d0873413631c849fb610645` |
| `link/transport.py` | `374d121a182bcb7321bdb3afe30b40490786f54fc00bbc7315cf0e68e1ff2634` |

`tests/logic/test_vendored_link.py` fails if any file differs from this table. To update: copy the folder from a new CAM commit, then update the commit and hashes here in the same change.
