# Third-party code in the firmware

Everything under `firmware/` is this project's own work except what is listed here.

| Part | Version | Source | Licence | Files (unchanged) | For |
|---|---|---|---|---|---|
| Monocypher (Ed25519 with its SHA-512) | 4.0.2 | `https://monocypher.org/download/monocypher-4.0.2.tar.gz` (fetched 2026-12-14; archive SHA-256 `38d07179738c0c90677dba3ceb7a7b8496bcfea758ba1a53e803fed30ae0879c`) | BSD-2-Clause or CC0-1.0, at choice; text in `boot/ed25519/LICENCE.md` | `boot/ed25519/monocypher.{c,h}`, `monocypher-ed25519.{c,h}` | the bootloader's signature check (BL-7) |

The test run compares these files with their recorded SHA-256, so a change cannot slip in unnoticed.

Planned, to be recorded here when it comes in (CLEANROOM.md, "What you may read"):

| Part | For | Licence wanted | Task |
|---|---|---|---|
| Arm CMSIS core headers, ST device header for the STM32F103 | register names for the hardware layer | Apache-2.0 / BSD-3-Clause | WORKPLAN T10 |

Not allowed in: ST's Standard Peripheral Library or HAL, the MPU6050's motion-processor image, anything of the robot's vendor.

Build tools are not part of the firmware: the host tests compile with gcc, clang or `zig cc`.
