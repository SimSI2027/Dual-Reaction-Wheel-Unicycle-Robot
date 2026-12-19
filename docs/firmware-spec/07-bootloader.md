# 7. Bluetooth update bootloader

A small bootloader that can replace the firmware over the Bluetooth link, check what it received, try the new firmware once and go
back to the old one if it does not confirm itself. The STM32's own ROM loader over USB stays the permanent way back.

> **Using any of this is flashing.** Under the project's [safety rules](../guides/safety.md) nothing may be written to the robot's flash
> without the owner's explicit approval, each time. Installing the bootloader the first time needs the ROM loader and a write tool,
> which the project does not have unlocked. This chapter specifies the design so that S2 can build it and S3 can test it on the host.

## Flash layout

256 KB in 128 pages of 2 KB.

| Region | Addresses | Size |
|---|---|---|
| Bootloader | 0x0800 0000 to 0x0800 7FFF | 32 KB (16 pages) |
| Boot state, two pages | 0x0800 8000 to 0x0800 8FFF | 4 KB (2 pages) |
| Slot A | 0x0800 9000 to 0x0802 47FF | 110 KB (55 pages) |
| Slot B | 0x0802 4800 to 0x0803 FFFF | 110 KB (55 pages) |

- **BL-1** Each slot starts with a 512-byte image header; the firmware's vector table follows at slot start + 0x200 (512-byte aligned,
  as the vector table of this chip needs). A firmware image runs **in place** from the slot it was built for: each release is linked
  twice, once for each slot, and the updater sends the build for the slot that is not running. Nothing is ever copied between slots.
- **BL-2** The bootloader runs from the internal oscillator, needs neither the angle sensor nor the EEPROM, and contains no code that
  switches a motor on (SF-19). Its first action is HW-9.

## Image header

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic: ASCII `UBL2` |
| 4 | 2 | header version: 1 |
| 6 | 2 | header size: 512 |
| 8 | 4 | image size in bytes (after the header), a multiple of 4, at most 112 128 |
| 12 | 4 | address of the image's vector table: slot start + 0x200 |
| 16 | 4 | version: major, minor, patch, 0 |
| 20 | 4 | build number |
| 24 | 32 | SHA-256 of the image |
| 56 | 64 | Ed25519 signature of bytes 0 to 55 |
| 120 | 4 | key id: the first 4 bytes of SHA-256 of the public key |
| 124 | 384 | 0 |
| 508 | 4 | CRC-32 (IEEE 802.3: reflected, polynomial 0x04C11DB7, initial and final XOR 0xFFFFFFFF; check value 0xCBF43926) of bytes 0 to 507 |

Little-endian. The owner's private signing key is never in the repository; its public key is built into the bootloader.

## Boot state

- **BL-3** The boot state is a journal of 16-byte records written one after another into a boot-state page (erased flash reads all
  ones). The last record with a correct CRC is the state. When a page is full, the other page is erased, the present state is written as
  its first record, and only then is the full page erased. A power cut at any point leaves a readable state.
- A record holds: magic, sequence, the confirmed slot, the slot on trial (or none), how often the trial slot was started, per-slot flags
  (bad, never confirmed), a CRC-16. Only the bootloader writes records and erases pages (SF-16). The firmware asks for its
  confirmation with a request word in the backup register and a reset (BL-4). *(Changed in S2: the firmware no longer writes flash.)*

## At every reset

1. HW-9 (motors off), internal oscillator.
   - **Confirmation** *(added in S2)*: if the confirm word is in the backup register and a slot is on trial and was started, write
     "confirmed" for it and clear the word; then go on with this list.
2. **Update mode** if: the request word is in the backup register (set by the firmware for command `50`; cleared at once), or the user
   button is held for 3 s from power-on, or no slot holds a valid image.
3. **Trial**: if a slot is on trial, has been started fewer than three times and this reset was not by the watchdog after such a
   start, count the start in the record and start it *(owner's decision Q10, 2026-12-14: was one start)*.
4. **Rollback**: if a slot is on trial and was started three times, or was started and this reset is the watchdog's, the firmware did
   not confirm itself: mark it bad, clear the trial, start the confirmed slot *(owner's decision Q10, 2026-12-14)*, and leave a "rolled back" note in a backup register for the firmware to report.
5. Otherwise start the confirmed slot.
6. Before starting a slot: header CRC, magic, vector-table address equal to this slot, image size, and the SHA-256 of the image
   (0.25 s for a full slot by the estimate of BUDGET.md *(S7: was "about 30 ms")*). A failure marks the slot bad and falls back to the other valid slot, or to update mode if there is none. Only a slot
   that was confirmed once counts as a fallback: an image that was merely uploaded is never started except through its trial
   *(S3: written down as built)*.
   - **No valid application installed** *(S3: written down as built)*: an empty or unreadable journal, or no slot that may be
     started and passes its check: the bootloader waits in update mode for an update. The 120 s limit of BL-5 then only leads
     back to the same waiting.
7. Start: peripherals back to their reset state, vector table address set, stack pointer loaded, jump to the reset handler.

- **BL-4** The firmware confirms itself once its self-test has passed: clock and angle sensor working, settings read, 30 s without a
  watchdog reset, **and at least one valid Bluetooth frame received** (so that the new firmware can itself be updated again). Then,
  with the motors off and the robot lying still for 2 s, it puts the confirm word into the backup register and resets; the
  bootloader writes the "confirmed" record and starts it again *(S2: the firmware used to write the record itself)*. Before it has
  confirmed, it refuses starts (reason 28, flag 1024).

## Update protocol

Over the Bluetooth serial stream at 9600 baud, the same for classic SPP and BLE (the host writes BLE in pieces of at most 20 bytes;
the module joins them into one stream). The host is a PC tool; the app does not need to support it.

Frame: `A5 5A`, type (1 byte), sequence (1 byte), payload length (2 bytes, at most 256), payload, CRC-16/CCITT-FALSE of type to payload
end (2 bytes). Little-endian.

| Type | From | Payload | Meaning |
|---|---|---|---|
| `01` hello | host | none | answered by info |
| `02` begin | host | slot, total length (header + image), CRC-32 of the header | the slot must be the one not confirmed; the bootloader erases it (about 1.5 s, sending busy every 0.5 s), then acks. *(S18)* Refused with code 10 while no key is built in |
| `03` data | host | offset (4 bytes), up to 248 bytes | written at that offset if it is the next one expected; a repeat of the last frame is acked again without writing; a gap is refused with the expected offset |
| `04` end | host | none | verify: header CRC, magic, slot address, size, SHA-256, signature. Answer verified or failed with a code |
| `05` activate | host | slot | put a verified slot on trial, answer, then reset |
| `06` abort | host | none | erase the slot's first page (its header is gone, so it is invalid) |
| `07` status | host | none | answered by info |
| `08` leave | host | none | reset, then start normally |
| `81` info | bootloader | bootloader version, chip id, flash size, per slot: valid, version, confirmed, bad; slot on trial; rolled-back note; key id | |
| `82` ack | bootloader | sequence, next expected offset | |
| `83` refused | bootloader | sequence, code, next expected offset | codes: 1 format, 2 slot, 3 size, 4 nothing begun, 5 offset, 6 incomplete, 7 flash, 8 not verified, 9 unknown frame, 10 no key built in |
| `84` verified, `85` failed | bootloader | code | |
| `86` busy | bootloader | progress | |

- **BL-5** Stop and wait: the bootloader answers each frame within 0.5 s (busy during erasing). The host repeats a frame after 1.0 s
  without an answer, at most 5 times, then gives up. The bootloader leaves update mode after 120 s without a valid frame and resets; a
  half-written slot is then invalid and the confirmed slot starts.
- **BL-6** Erasing and writing only ever touch the slot named in begin, never the bootloader, never the boot-state pages through this
  protocol, never the slot that is confirmed. *(S18)* While no key is built in, begin is refused before anything is erased: no update could succeed (BL-7), so it could only
  destroy a program, on a fresh trial the only one there is.
- **BL-7** Verification at `end` checks the signature; an image without a valid signature by the built-in key is never activated. Older
  versions are allowed (going back must stay possible).
- **BL-8** In update mode the LED blinks twice a second and the status line is not sent; the bootloader answers only update frames.
- A 60 KB image takes about 70 s at 9600 baud.

What this does not protect against *(S7, from REVIEW-S6, B3 and B4)*:

- **Every start checks the hash, not the signature.** The signature is checked once, at `end`; an image without one cannot become confirmed by way of Bluetooth. But whoever can write
  the flash over USB with the ROM loader can write an image, its hash and the journal. That needs the robot in hand, its case open and a jumper set.
- **In update mode anyone in Bluetooth range may erase the slot that is not confirmed**: `begin` needs no signature. The confirmed firmware stays and starts after 120 s; what is lost
  is the way back to the older one until the next update. The robot enters update mode only with the motors off, lying still, at a command or with its button.

## Recovery

- **BL-9** The ROM loader in the STM32's system memory, reached over USB (USART1, CH340) by holding BOOT0 high during a reset, cannot be
  erased. Neither the bootloader nor the firmware may ever set readout protection or write protection (HW-10), so the ROM loader can
  always read the whole chip (a backup) and, with the owner's approval and an approved write tool, write it again: the bootloader and a
  firmware, or the original program from its backup.
- The project's own ROM-loader client reads only (`stm32bc dump`). That it still answers is checked read-only (bench test B12).
