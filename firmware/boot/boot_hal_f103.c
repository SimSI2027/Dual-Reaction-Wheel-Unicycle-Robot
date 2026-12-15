/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* boot_hal.h for the STM32F103RC, on the parts shared with the firmware (hal/stm32f1/chip.c, serial.c). */
#include "boot_hal.h"

#include "board_config.h"
#include "stm32f1/chip.h"
#include "stm32f1/regs.h"
#include "stm32f1/serial.h"

#define WATCHDOG_MS  2000u
#define BUTTON_MS    3000u
#define SEND_WAIT_US 200000u

static chip_reset_cause_t cause;
static uint32_t millis, last_cycles;

void boot_hal_safe_state(void) { chip_safe_state(); }

void boot_hal_init(void)
{
    chip_clock_internal();
    cause = chip_take_reset_cause();
    chip_backup_open();
    chip_watchdog(WATCHDOG_MS);
    last_cycles = chip_cycles();
    serial_bt_start();
    chip_pin_write(BOARD_LED_PIN, false);
    chip_pin_mode(BOARD_LED_PIN, PIN_OUT_2MHZ);
    chip_pin_write(BOARD_BUTTON_PIN, BOARD_BUTTON_PRESSED == 0);
    chip_pin_mode(BOARD_BUTTON_PIN, PIN_INPUT_PULL);
    chip_wait_us(100);
}

uint16_t boot_hal_take_request(void)
{
    const uint16_t request = chip_backup_read(1);
    chip_backup_write(1, BL_REQUEST_NONE);
    return request;
}

bool boot_hal_reset_by_watchdog(void) { return cause.watchdog; }
bool boot_hal_reset_by_power_on(void) { return cause.power_on; }
void boot_hal_note_for_firmware(uint16_t info) { chip_backup_write(2, info); }
void boot_hal_feed(void) { chip_watchdog_feed(); }
void boot_hal_led(bool on) { chip_pin_write(BOARD_LED_PIN, on); }
void boot_hal_reset(void) { chip_reset(); }
uint32_t boot_hal_chip_id(void) { return rd32(DBG_IDCODE); }
uint16_t boot_hal_flash_kb(void) { return (uint16_t)rd32(FLASH_SIZE_KB); }

bool boot_hal_button_held_3s(void)
{
    const uint32_t from = boot_hal_millis();
    while (chip_pin_read(BOARD_BUTTON_PIN) == (BOARD_BUTTON_PRESSED != 0)) {
        chip_watchdog_feed();
        if (boot_hal_millis() - from >= BUTTON_MS) { return true; }
    }
    return false;
}

uint32_t boot_hal_millis(void)
{
    const uint32_t per_ms = chip_clock_hz() / 1000u, whole = (chip_cycles() - last_cycles) / per_ms;
    last_cycles += whole * per_ms;
    millis += whole;
    return millis;
}

uint16_t boot_hal_receive(void *ctx, uint8_t *dst, uint16_t max) { (void)ctx; return serial_bt_receive(dst, max); }

void boot_hal_send(void *ctx, const uint8_t *data, uint16_t len)
{
    (void)ctx;
    for (uint32_t waited = 0; !serial_bt_send(data, len) && waited < SEND_WAIT_US; waited += 100u) { chip_wait_us(100); }
}

void boot_hal_start_image(uint32_t vector_address)
{
    const uint32_t stack = *(const volatile uint32_t *)(uintptr_t)vector_address;
    const uint32_t start = *(const volatile uint32_t *)(uintptr_t)(vector_address + 4u);

    /* Everything this program switched on goes back, except the ports: the enables stay driven to "off" all the way (HW-9). */
    wr32(DMA1_CCR(6), 0);
    wr32(DMA1_CCR(7), 0);
    wr32(RCC_APB1RSTR, APB1_USART2);
    wr32(RCC_APB1RSTR, 0);
    clr32(RCC_APB1ENR, APB1_USART2);
    wr32(RCC_AHBENR, AHB_AFTER_RESET);
    chip_clock_as_after_reset();
    chip_watchdog_feed();
    wr32(SCB_VTOR, vector_address);
#ifndef FW_SIM_REGS
    __asm volatile("msr msp, %0\n dsb\n isb\n bx %1" : : "r"(stack), "r"(start) : "memory");
    __builtin_unreachable();
#else
    (void)stack;
    (void)start;
#endif
}
