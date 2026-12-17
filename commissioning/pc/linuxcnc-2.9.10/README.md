# LinuxCNC 2.9.10 packages for Debian 13

The version the mill is commissioned on. The packages are kept here so the mill PC
can be built without depending on what the upstream repository is serving that day.

| File | Size | Published SHA-256 |
| --- | ---: | --- |
| `linuxcnc-uspace_2.9.10_amd64.deb` | 25 671 832 | `8c71102765ca0df4d4e7b0a342848195f51f2d713e434500ff09c1a324f9d771` |
| `linuxcnc-uspace-dev_2.9.10_amd64.deb` | 276 952 | `21185f7ce02bf59dfe6ace4b064f6787d41b184f902444c2d96aa89f010af50d` |

Downloaded from
`https://www.linuxcnc.org/dists/trixie/2.9-uspace/binary-amd64/` on
17 December 2026. The chain was checked end to end:

1. `dists/trixie/InRelease` has a good signature from
   `0CE3 E444 25B1 1F87 1BBC  C6F5 E43B 5A8E 78CC 2927` (LinuxCNC Archive Signing
   Key, [files/linuxcnc-archive-2025.gpg](../files/linuxcnc-archive-2025.gpg)).
2. The SHA-256 of `2.9-uspace/binary-amd64/Packages` matches the one in that release file.
3. Both files above match the digests in that `Packages` index.

~~~sh
sha256sum -c SHA256SUMS
~~~

## Why this version

Jacob decided on 17 December 2026 to move both controller PCs to Debian 13: the mill
first, the lathe later from a disk image that can be rolled back. 2.9.10 is the
current 2.9 release with Debian 13 packages. Its `linuxcnc` and `hal` Python modules
are compiled for Debian 13's Python 3.13, and the package declares
`python3 (>= 3.13~), python3 (<< 3.14)`.

The lathe stays on 2.9.6 under Debian 12 until its own upgrade. Until then, results
from the mill do not automatically apply to the lathe, and the other way round.

The upstream `trixie` repository also serves 2.9.5 through 2.9.9 and will serve
later releases. Install [files/00-linuxcnc-pin.pref](../files/00-linuxcnc-pin.pref)
before `apt update`. Moving off 2.9.10 is a reviewed decision, not a maintenance
step.

## Preferred: install from the repository, pinned

This is the normal path, and apt resolves the dependencies for you. See
[section 7 of the installation guide](../install-guide.md#7-linuxcnc-2910).

## Offline: install these files

`apt` still has to satisfy the dependencies, so the Debian 13 installation media or
a working Debian mirror must be reachable even when these two files are local.

~~~sh
sha256sum -c SHA256SUMS
sudo apt install ./linuxcnc-uspace_2.9.10_amd64.deb ./linuxcnc-uspace-dev_2.9.10_amd64.deb
~~~

Use `apt install ./file.deb`, not `dpkg -i`. When a dependency is missing, `dpkg`
leaves the package unpacked but unconfigured, and an unpacked package is not an
installation. The runtime checker rejects exactly that state, after a Debian 12
guest trial produced it.

Keep Debian security updates available while installing offline. A Debian 12 trial
of an offline bundle built from older files tried to downgrade libraries, and APT
refused. Check free space on `/` and on the temporary filesystem first: the same
trial ran out of space.

## Verify the installation

~~~sh
dpkg-query -W -f='${Status} ${Version}\n' linuxcnc-uspace
sudo dpkg --audit
/usr/bin/python3 -c 'import linuxcnc, hal; print(linuxcnc.version)'
~~~

The first must print exactly `install ok installed 1:2.9.10`. Unpacked,
half-configured and reinstall-required are all failures.

## Not included here

- **Documentation.** `linuxcnc-doc-en_2.9.10_all.deb` is another 28 MB. Install it
  from the repository with the pin in place, or fetch it with
  [files/fetch-linuxcnc-2.9.10.sh](../files/fetch-linuxcnc-2.9.10.sh). Its
  published digest is
  `d34c81bcafa1588bcb53c94e74f9d9bf00c7121b17c33f420a8707fc73f6f2ad`.
- **Dependencies.** All from Debian 13 itself, including `libboost-python1.83.0-py313`.
- **Source.** Available as `deb-src` from the same repository.
- **A Debian installer image.** See
  [section 1 of the installation guide](../install-guide.md#1-media-and-groundwork).
