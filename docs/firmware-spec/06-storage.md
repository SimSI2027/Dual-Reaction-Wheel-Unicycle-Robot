# 6. Storage

The robot keeps its settings in a small I2C EEPROM at device address 0xA0 ([protocol notes](../devices/unicycle/protocol.md)), on
PB4 (SCL) and PD2 (SDA) with two address bytes ([01-hardware.md](01-hardware.md#pins)). The
open firmware uses its own layout, in a part of the chip the robot's original program does not use, so that the original program, if it
is ever written back, finds its own settings untouched.

## Where

- **ST-1** The original program uses bytes 1 to 34 and byte 255 (protocol notes). The open firmware must never write bytes 0 to 95
  or 224 to 255, and must not interpret them.
- **ST-2** The open firmware keeps two slots of 64 bytes: **slot A at 96 to 159, slot B at 160 to 223**. The chip is addressed with two
  address bytes, high byte first; writes go in 8-byte chunks aligned to 8 bytes, which suits every page size of the family.

## Record

Little-endian, 64 bytes.

| Offset | Size | Field |
|---|---|---|
| 0 | 2 | magic: the ASCII bytes `U2` |
| 2 | 1 | layout version: 2 *(S5, 2026-12-15; was 1, which no robot ever held)* |
| 3 | 1 | length: 64 |
| 4 | 2 | sequence number, one higher at each save (wrapping: a is newer than b when the 16-bit difference a − b, read as signed, is positive) |
| 6 | 45 | the 15 gains, 3 bytes each, unsigned |
| 51 | 2 | roll zero × 100, signed |
| 53 | 2 | pitch zero × 100, signed |
| 55 | 2 | features |
| 57 | 2 | slack of the drive belt, 0.1 counts, unsigned ([CT-18](03-control.md#the-drive-belt)) |
| 59 | 2 | largest change of the drive command per tick, PWM, unsigned |
| 61 | 1 | reserved, 0 |
| 62 | 2 | CRC-16/CCITT-FALSE (polynomial 0x1021, initial 0xFFFF, no reflection, no final XOR; check value 0x29B1 for the ASCII bytes `123456789`) over bytes 0 to 61 |

## Reading, at power-on

- **ST-3** Read both slots. A slot is valid when magic, layout version, length and CRC match and every value lies within its bounds
  (gains and belt: [03-control.md](03-control.md#gains); roll zero 0.00 to 6.00; pitch zero −2.00 to 4.00). Use the valid slot with the newer
  sequence number (flag 1). No valid slot: built-in gains and factory zeros (roll 3.00, pitch 1.00), flag 2. An EEPROM that does not
  answer is treated as no valid slot, plus flag 256. It blocks no start: the built-in settings apply and the two flags are the
  warning *(owner's decision Q5, 2026-12-14)*.
- Reading never writes. Unlike the original program, the open firmware writes nothing to an empty chip by itself.

## Writing

- **ST-4** Only command `30`, only with the motors off and the robot lying still for 2 s (SF-16), at most once in 10 s. The firmware
  writes the slot that is not in use (or the invalid one), with sequence number + 1, reads it back and compares. Only a slot that read
  back correctly becomes the one in use. A failed write leaves the other slot in use, reports event F3 settings 4 and keeps flag 4.
- **ST-5** A power cut at any moment of a save leaves at least one valid slot: the old one until the new one is complete.
- Starts are refused while a save is under way (reason 25).

## What is not stored

The balance-point estimate (it becomes stored only through command `24`, then `30`), counters, the last reason and the watchdog count.
The watchdog count and the request to enter the bootloader live in the MCU's backup registers, which survive a reset but not a power cut.
