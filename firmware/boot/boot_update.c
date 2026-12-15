/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* Update mode: the protocol (bl_proto.c) on the real link, flash and clock, and the LED twice a second (BL-8). */
#include "bl_proto.h"
#include "bl_verify.h"
#include "boot_hal.h"

void boot_update_mode(bl_journal_t *journal, bool rolled_back)
{
    static bl_proto_t proto;
    const bl_proto_config_t config = {
        .flash = &BOOT_FLASH, .open_slot = boot_flash_open_slot, .receive = boot_hal_receive, .send = boot_hal_send,
        .public_key = bl_public_key, .verify = bl_verify_ed25519,
        .chip_id = boot_hal_chip_id(), .flash_kb = boot_hal_flash_kb(), .rolled_back = rolled_back,
    };

    bl_proto_init(&proto, &config, journal, boot_hal_millis());
    for (;;) {
        const uint32_t now = boot_hal_millis();
        boot_hal_feed();
        boot_hal_led(now % 500u < 250u);
        if (bl_proto_poll(&proto, now) == BL_RESET) { break; }
    }
    boot_hal_reset();
}
