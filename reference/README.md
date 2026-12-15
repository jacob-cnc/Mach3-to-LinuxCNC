# Mill reference library

[LinuxCNC documentation](https://www.linuxcnc.org/docs/html/) · [LinuxCNC 2.9 documentation](https://linuxcnc.org/docs/2.9/html/) · [MesaFlash](https://github.com/LinuxCNC/mesaflash) · [Mill runtime agreement](../runtime/README.md)

## Mesa Electronics manuals

Original PDFs collected 2026-12-14. Local links work offline after cloning.

| Manual | Version | Pages | Manufacturer |
| --- | --- | ---: | --- |
| [7I95T Ethernet motion controller](mesa/manuals/7i95tman.pdf) | 1.2 | 49 | [Mesa](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) |
| [7I73 operator panel](mesa/manuals/7i73man.pdf) | 1.13 | 57 | [Mesa](https://www.mesanet.com/pdf/parallel/7i73man.pdf) |
| [SPINX1A spindle interface](mesa/manuals/spinx1aman.pdf) | 1.1 | 10 | [Mesa](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf) |

## 7I95T firmware

Extracted unchanged from the owner-supplied [Mesa distribution](https://www.mesanet.com/software/parallel/7i95t.zip). See [archive identity and verification gates](../docs/hardware/firmware.md). No hardware has been flashed. These files are for the T model only.

| Purpose | Pin report | Image |
| --- | --- | --- |
| Mill candidate, five routed step generators plus PWM and direction | [7i95t_1pwmd.pin](mesa/7i95t/7i95t_1pwmd.pin) | [7i95t_1pwmd.bin](mesa/7i95t/7i95t_1pwmd.bin) |
| Vendor default for comparison, six routed step generators without spindle PWM | [7i95t_d.pin](mesa/7i95t/7i95t_d.pin) | [7i95t_d.bin](mesa/7i95t/7i95t_d.bin) |

The default is not a backup of the installed board. Verify actual board identity and readback first. The panel firmware revision has not been established. Do not assume a 7I73 update is needed.

Check the seven files with [SHA256SUMS](mesa/SHA256SUMS) by running sha256sum -c SHA256SUMS inside reference/mesa. Preserve source attribution and update the manifest on replacement.
