# LinuxCNC 2.9.6 packages

**Archive only.** These Bookworm packages are for reproducing old evidence. Do not use them for the [Trixie target](../runtime-deps.md).

The version this project is pinned to, held here so the mill PC can be built
without depending on what the upstream repository happens to be serving.

| File | Size | Published SHA-256 |
| --- | ---: | --- |
| `linuxcnc-uspace_2.9.6_amd64.deb` | 25 659 808 | `224773cb6fbbe2085507c0f724f42578da1d0b480c5f8a804357aac3479349ed` |
| `linuxcnc-uspace-dev_2.9.6_amd64.deb` | 273 648 | `5a129bd5a587ca63d76ba20bd176bdda573614f3c42536022483d38a6c2873c0` |

Downloaded from
`https://www.linuxcnc.org/dists/bookworm/2.9-uspace/binary-amd64/` on
16 December 2026 and verified against the `Packages` index published at that path.
The digest of the main package also matches the one recorded independently during
[binding rehearsal 208](../../../runtime/README.md#bookworm-binding-rehearsal-208).

~~~sh
sha256sum -c SHA256SUMS
~~~

## Why the version is fixed

LinuxCNC 2.9.6 is what the production lathe runs, and its `linuxcnc` and `hal`
Python modules are compiled for Debian 12's Python 3.11 — the package declares
`python3 (<< 3.12)`. The [runtime agreement](../../../runtime/README.md) holds the
mill to the same version so the two machines can be compared and so SIM evidence
recorded on one applies to the other.

The upstream bookworm repository has since published 2.9.7, 2.9.8, 2.9.9 and
2.9.10. An unpinned `apt install linuxcnc-uspace` will take the newest one. Install
[files/00-linuxcnc-pin.pref](../files/00-linuxcnc-pin.pref) before `apt update`.

Moving off 2.9.6 is a reviewed decision, not a maintenance step: it means
re-checking the bindings, the SIM evidence and the lathe parity claim.

## Preferred: install from the repository, pinned

The normal path, which resolves the forty-odd dependencies for you. See
[section 7 of the installation guide](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/cb1d7ab/commissioning/pc/install-guide.md#7-linuxcnc-296).

## Offline: install these files

`apt` still has to satisfy the dependencies, so the Debian installation media or a
working Debian mirror must be reachable even when these two files are local.

~~~sh
sha256sum -c SHA256SUMS
sudo apt install ./linuxcnc-uspace_2.9.6_amd64.deb ./linuxcnc-uspace-dev_2.9.6_amd64.deb
~~~

Use `apt install ./file.deb`, not `dpkg -i`. `dpkg` will leave the package
unpacked but unconfigured when a dependency is missing, and an unpacked package is
not an installation — the runtime checker rejects exactly that state, after a
guest trial produced it.

Two problems seen in the isolated guest trials, worth avoiding here:

- An offline bundle assembled from older files tried to **downgrade** `liblzma5`
  and `libpcre2-8-0`, and APT refused. Keep Debian security updates in the mix:
  the trial completed with `5.4.1-1+deb12u2` and `10.42-1+deb12u2`.
- The guest **ran out of disk space** part-way through. Check free space on `/`
  and on the temporary filesystem first.

## Verify the installation

~~~sh
dpkg-query -W -f='${Status} ${Version}\n' linuxcnc-uspace
sudo dpkg --audit
/usr/bin/python3 -c 'import linuxcnc, hal; print(linuxcnc.version)'
~~~

The first must print `install ok installed 1:2.9.6` exactly. Unpacked,
half-configured and reinstall-required are all failures.

## Not included here

- **Documentation.** `linuxcnc-doc-en_2.9.6_all.deb` is another 27 MB; install it
  from the repository with the pin in place. Its published digest is
  `6ebdb496a918011e5aaf25715fa34b6f19dd5020b8d45fe33318c4291191e2e9`.
- **Dependencies.** About forty Debian packages, all from bookworm itself.
- **Source.** Available as `deb-src` from the same repository.
- **A Debian installer image.** See
  [section 1 of the installation guide](../install-guide.md#1-media-and-groundwork).
