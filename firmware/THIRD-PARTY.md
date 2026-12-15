# Third-party code in the firmware

**None yet.** Everything under `firmware/` so far is this project's own work.

Planned, each to be recorded here with its version, source and licence when it comes in (CLEANROOM.md, "What you may read"):

| Part | For | Licence wanted | Task |
|---|---|---|---|
| Arm CMSIS core headers, ST device header for the STM32F103 | register names for the hardware layer | Apache-2.0 / BSD-3-Clause | WORKPLAN T10 |
| A small Ed25519 verification (with its SHA-512) | the bootloader's signature check (BL-7) | public domain, BSD or MIT | WORKPLAN T9 |

Not allowed in: ST's Standard Peripheral Library or HAL, the MPU6050's motion-processor image, anything of the robot's vendor.

Build tools are not part of the firmware: the host tests compile with gcc, clang or `zig cc`.
