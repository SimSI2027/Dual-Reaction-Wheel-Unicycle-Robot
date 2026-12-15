/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * A simulated STM32F103 register map for the hardware layer (H4): remembers
 * every write in order, and answers where the code waits for an answer:
 * oscillators, PLL, clock switch, cycle counter, real-time clock, pins with
 * the sensor and the EEPROM on their wires. After RM0008.
 */
#ifndef SIM_CHIP_H
#define SIM_CHIP_H

#include <stdio.h>
#include <string.h>

#include "board_config.h"
#include "sim_i2c.h"
#include "stm32f1/regs.h"

typedef struct { uint32_t address, value; } write_t;
#define LOG_MAX 400000
static write_t log_[LOG_MAX];
static int n_log;

static struct { uint32_t address, value; } regs[512];
static int n_regs;
static uint64_t cycles;            /* since power-on, of the core */
static double   seconds;           /* real time, for the crystal */
static double   core_hz = 8e6;

static struct {                    /* what is wrong with this chip */
    bool crystal_dead, pll_dead, rtc_dead;
    double crystal_hz, internal_hz;
} chip;
static device_t sensor, eeprom;
static uint32_t pulled_low[4];     /* pins somebody outside holds low */

static uint32_t *reg(uint32_t address)
{
    for (int i = 0; i < n_regs; i++) {
        if (regs[i].address == address) { return &regs[i].value; }
    }
    if (n_regs == 512) { printf("sim_chip: too many registers\n"); n_regs = 0; }
    regs[n_regs].address = address;
    regs[n_regs].value = 0;
    return &regs[n_regs++].value;
}

static void sim_power_on(void)
{
    n_log = n_regs = 0;
    cycles = 0;
    seconds = 0.0;
    core_hz = 8e6;
    memset(&chip, 0, sizeof chip);
    chip.crystal_hz = 8e6;
    chip.internal_hz = 8e6;
    memset(pulled_low, 0, sizeof pulled_low);
    for (uint32_t port = 0; port < 4u; port++) { *reg(GPIO_CRL(port)) = *reg(GPIO_CRH(port)) = 0x44444444u; }
    *reg(RCC_CR) = CR_HSION | CR_HSIRDY;
    *reg(RCC_CSR) = CSR_PORRSTF;
    device_init(&sensor, 0x68, 1);
    sensor.mem[0x75] = 0x68;
    device_init(&eeprom, BOARD_EEPROM_ADDRESS, 2);
    memset(eeprom.mem, 0xFF, sizeof eeprom.mem);
}

static uint32_t port_of(uint32_t address) { return (address - 0x40010800u) / 0x400u; }
static uint32_t pin_mode(int pin)
{
    const uint32_t port = (uint32_t)pin >> 4, n = (uint32_t)pin & 15u;
    return (*reg(n < 8u ? GPIO_CRL(port) : GPIO_CRH(port)) >> (4u * (n & 7u))) & 15u;
}
#define ODR(port) (GPIO_BASE(port) + 0x0Cu)
static bool pin_latch(int pin) { return (*reg(ODR((uint32_t)pin >> 4)) >> ((uint32_t)pin & 15u)) & 1u; }
/* The level this chip puts on the pin: 1, 0, or -1 if it does not drive it. */
static int pin_driven(int pin)
{
    switch (pin_mode(pin)) {
    case PIN_OUT_2MHZ: return pin_latch(pin);
    case PIN_OUT_OPEN_DRAIN: return pin_latch(pin) ? -1 : 0;
    case PIN_ALT_2MHZ: case PIN_ALT_50MHZ: return 2; /* a timer or a serial port */
    default: return -1;
    }
}

static bool level(int pin)
{
    if (pin == BOARD_IMU_SDA_PIN) { return device_sda(&sensor); }
    if (pin == BOARD_IMU_SCL_PIN) { return sensor.master_scl && !sensor.stretch_forever; }
    if (pin == BOARD_EEPROM_SDA_PIN) { return device_sda(&eeprom); }
    if (pin == BOARD_EEPROM_SCL_PIN) { return eeprom.master_scl; }
    if ((pulled_low[(uint32_t)pin >> 4] >> ((uint32_t)pin & 15u)) & 1u) { return false; }
    return pin_driven(pin) != 0;
}

static void wires(void)
{
    /* a data change and a clock change never come in the same register write here: one pin a write */
    device_set_scl(&sensor, pin_driven(BOARD_IMU_SCL_PIN) != 0);
    device_set_sda(&sensor, pin_driven(BOARD_IMU_SDA_PIN) != 0);
    device_set_scl(&eeprom, pin_driven(BOARD_EEPROM_SCL_PIN) != 0);
    device_set_sda(&eeprom, pin_driven(BOARD_EEPROM_SDA_PIN) != 0);
}

static void pass(uint32_t n) { cycles += n; seconds += n / core_hz; }

uint32_t rd32(uint32_t address)
{
    pass(6);
    uint32_t v = *reg(address);
    if (address == DWT_CYCCNT) { return (uint32_t)cycles; }
    if (address == RTC_DIVL) {
        const uint32_t bdcr = *reg(RCC_BDCR);
        if (chip.rtc_dead || (bdcr & BDCR_RTCEN) == 0u || (bdcr & BDCR_RTCSEL_MASK) != BDCR_RTCSEL_HSE) { return 0x7FFF; }
        return 0x7FFFu - (uint32_t)((uint64_t)(seconds * chip.crystal_hz / 128.0) % 0x8000u);
    }
    if (address == RTC_CRL) { return v | RTC_RSF; }
    if (address >= GPIO_BASE(0) && address < GPIO_BASE(4) && (address & 0x3FFu) == 8u) {
        uint32_t in = 0;
        for (int n = 0; n < 16; n++) { in |= level((int)(port_of(address) << 4) | n) ? 1u << n : 0u; }
        return in;
    }
    return v;
}

void wr32(uint32_t address, uint32_t value)
{
    pass(4);
    if (n_log < LOG_MAX) { log_[n_log].address = address; log_[n_log++].value = value; }
    if (address >= GPIO_BASE(0) && address < GPIO_BASE(4) && (address & 0x3FFu) == 0x10u) {
        uint32_t *odr = reg(ODR(port_of(address)));
        *odr = (*odr & ~(value >> 16)) | (value & 0xFFFFu);
        wires();
        return;
    }
    if (address == RCC_CSR && (value & CSR_RMVF) != 0u) { *reg(RCC_CSR) = 0; return; }
    if (address == RCC_BDCR && (value & BDCR_BDRST) != 0u) { /* takes the backup registers with it */
        for (uint32_t i = 1; i <= 10u; i++) { *reg(BKP_DR(i)) = 0; }
        *reg(RCC_BDCR) = BDCR_BDRST;
        return;
    }
    if (address == RCC_BDCR && (*reg(RCC_BDCR) & BDCR_RTCSEL_MASK) != 0u) { /* the choice is made once */
        value = (value & ~BDCR_RTCSEL_MASK) | (*reg(RCC_BDCR) & BDCR_RTCSEL_MASK);
    }
    if (address >= 0x40006C00u && address < 0x40006C40u && (*reg(PWR_CR) & PWR_DBP) == 0u) { return; } /* write-protected */
    if (address == ADC1_CR2) { value &= ~(ADC_CAL | ADC_RSTCAL); } /* done at once */
    if (address == NVIC_ISER(0) || address == NVIC_ISER(1)) { value |= *reg(address); } /* writing 0 does nothing */
    if (address == EXTI_PR) { value = *reg(EXTI_PR) & ~value; }
    *reg(address) = value;
    if (address >= GPIO_BASE(0) && address < GPIO_BASE(4)) { wires(); }
    if (address == RCC_CR) {
        uint32_t cr = value & ~(CR_HSIRDY | CR_HSERDY | CR_PLLRDY);
        if (value & CR_HSION) { cr |= CR_HSIRDY; }
        if ((value & CR_HSEON) && !chip.crystal_dead) { cr |= CR_HSERDY; }
        if ((value & CR_PLLON) && !chip.pll_dead) { cr |= CR_PLLRDY; }
        *reg(RCC_CR) = cr;
    }
    if (address == RCC_CFGR) {
        const uint32_t sw = value & CFGR_SW_MASK, factor = ((value >> 18) & 15u) + 2u;
        const bool pll = sw == CFGR_SW_PLL && (*reg(RCC_CR) & CR_PLLRDY) != 0u;
        *reg(RCC_CFGR) = (value & ~CFGR_SWS_MASK) | (pll ? CFGR_SWS_PLL : 0u);
        core_hz = !pll ? chip.internal_hz : (value & CFGR_PLLSRC_HSE) != 0u ? chip.crystal_hz * factor : chip.internal_hz / 2.0 * factor;
    }
}

static int first_write(uint32_t address)
{
    for (int i = 0; i < n_log; i++) {
        if (log_[i].address == address) { return i; }
    }
    return -1;
}
static uint32_t now_in(uint32_t address) { return *reg(address); }

#endif
