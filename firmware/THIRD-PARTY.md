# Third-party code in the firmware

Everything under `firmware/` is this project's own work except what is listed here.

| Part | Version | Source | Licence | Files (unchanged) | For |
|---|---|---|---|---|---|
| Monocypher (Ed25519 with its SHA-512) | 4.0.2 | `https://monocypher.org/download/monocypher-4.0.2.tar.gz` (fetched 2026-12-14; archive SHA-256 `38d07179738c0c90677dba3ceb7a7b8496bcfea758ba1a53e803fed30ae0879c`) | BSD-2-Clause or CC0-1.0, at choice; text in `boot/ed25519/LICENCE.md` | `boot/ed25519/monocypher.{c,h}`, `monocypher-ed25519.{c,h}` | the bootloader's signature check (BL-7) |

The test run compares these files with their recorded SHA-256, so a change cannot slip in unnoticed.

The hardware layer needs no header of Arm or ST: the registers it uses are listed in our own `hal/stm32f1/regs.h`.

Not allowed in: ST's Standard Peripheral Library or HAL, the MPU6050's motion-processor image, anything of the robot's vendor.

Build tools are not part of the firmware: the host tests compile with gcc, clang or `zig cc`. The programs for the chip are linked by
`zig cc` without a C library; the compiler's own support routines (soft-float arithmetic, memory copies: Zig's `compiler_rt`, MIT) go
into the binary, as with any compiler.
