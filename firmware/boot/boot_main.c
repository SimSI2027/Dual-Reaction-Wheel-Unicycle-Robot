/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The update bootloader's reset path (07-bootloader, "At every reset").
 * Skeleton: the decision and its order are complete; the hardware calls
 * (boot_hal_*) and update mode (the protocol of BL-5) are WORKPLAN tasks.
 *
 * This program holds no code that switches a motor on (BL-2, SF-19): it never
 * includes hal.h or supervisor.h, and boot_hal has no motor function except
 * the safe state.
 */
#include "bl_decide.h"
#include "bl_image.h"
#include "bl_journal.h"

/* boot_hal.h, to be written with the hardware layer (WORKPLAN T12). */
void     boot_hal_safe_state(void);           /* HW-9: first action */
void     boot_hal_init(void);                 /* internal oscillator, Bluetooth serial, LED; no sensor, no EEPROM */
uint16_t boot_hal_take_request(void);         /* reads the request word and clears it at once */
bool     boot_hal_reset_by_watchdog(void);    /* from the reset flags, which it then clears; see boot info */
bool     boot_hal_button_held_3s(void);       /* BOARD_BUTTON_PRESSED for 3 s from power-on */
bool     boot_hal_reset_by_power_on(void);    /* from the reset flags; read before they are cleared */
void     boot_hal_note_for_firmware(uint16_t info); /* backup register 2 (core/boot_info.h) */
void     boot_hal_start_image(uint32_t vector_address); /* peripherals to reset state, vector table, stack, jump */
void     boot_update_mode(bl_journal_t *journal, bl_why_t why); /* BL-5 to BL-8; ends in a reset */
extern const bl_flash_t BOOT_FLASH;           /* writes only inside the boot-state pages and the slot being updated (BL-6) */

static bool slot_ok(void *ctx, uint8_t slot)
{
    bl_header_t header;
    (void)ctx;
    return bl_slot_check(BOOT_FLASH.read, BOOT_FLASH.ctx, slot, &header) == BL_IMG_OK;
}

int main(void)
{
    bl_journal_t journal;
    bl_decide_in_t in;
    bl_decision_t d;
    bool power_on;

    boot_hal_safe_state();
    boot_hal_init();

    in.journal_valid = bl_journal_scan(&BOOT_FLASH, &journal) == 0 && journal.valid;
    in.state = journal.state;
    in.request = boot_hal_take_request();
    in.button_held = boot_hal_button_held_3s();
    power_on = boot_hal_reset_by_power_on();
    in.reset_by_watchdog = boot_hal_reset_by_watchdog();
    in.slot_ok = slot_ok;
    in.ctx = 0;
    bl_decide(&in, &d);

    /* The new state is on flash before anything is started: a trial counts as started even if power fails now. */
    if (d.state_changed && bl_journal_append(&BOOT_FLASH, &journal, &d.state) != 0) {
        boot_update_mode(&journal, BL_WHY_NO_IMAGE); /* the journal cannot be written: start nothing */
    }
    (void)bl_journal_tidy(&BOOT_FLASH, &journal);

    if (d.action == BL_ACT_START) {
        const boot_info_t note = {d.slot, d.trial, d.rolled_back, in.reset_by_watchdog, power_on};
        boot_hal_note_for_firmware(boot_info_encode(&note));
        boot_hal_start_image(bl_slot_base(d.slot) + BL_HEADER_SIZE);
    }
    boot_update_mode(&journal, d.why);
    for (;;) { }
}
