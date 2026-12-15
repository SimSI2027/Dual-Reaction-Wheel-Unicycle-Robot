/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "wiring.h"

#include "board_config.h"
#include "chip.h"
#include "regs.h"

#define ADC_SAMPLES       16u
#define REFERENCE_MV      3300u
#define SENSOR_THIRD_NS   840u   /* a third of a bit: 400 kHz, clock low for two of them */
#define EEPROM_THIRD_NS   3400u  /* 100 kHz */

#ifdef FW_SIM_REGS
uint16_t hal_adc_samples[ADC_SAMPLES]; /* the test plays the converter */
#else
static uint16_t hal_adc_samples[ADC_SAMPLES];
#endif

/* ---- the two bit-banged buses ---- */

/*
 * Short paths on purpose: the sensor is read in every tick, and at 400 kHz a
 * third of a bit is 60 cycles. Addresses, masks and the wait in cycles are
 * worked out once, in bus_start(), after the clock is set.
 */
typedef struct { int scl_pin, sda_pin; uint32_t third_ns, scl_port, scl, sda_port, sda, third, from; } wires_t;
static wires_t sensor_wires = {.scl_pin = BOARD_IMU_SCL_PIN, .sda_pin = BOARD_IMU_SDA_PIN, .third_ns = SENSOR_THIRD_NS};
static wires_t eeprom_wires = {.scl_pin = BOARD_EEPROM_SCL_PIN, .sda_pin = BOARD_EEPROM_SDA_PIN, .third_ns = EEPROM_THIRD_NS};

static void wire_scl(void *c, bool high) { const wires_t *w = c; wr32(w->scl_port + GPIO_BSRR(0) - GPIO_BASE(0), high ? w->scl : w->scl << 16); }
static void wire_sda(void *c, bool high) { const wires_t *w = c; wr32(w->sda_port + GPIO_BSRR(0) - GPIO_BASE(0), high ? w->sda : w->sda << 16); }
static bool wire_scl_in(void *c) { const wires_t *w = c; return (rd32(w->scl_port + GPIO_IDR(0) - GPIO_BASE(0)) & w->scl) != 0u; }
static bool wire_sda_in(void *c) { const wires_t *w = c; return (rd32(w->sda_port + GPIO_IDR(0) - GPIO_BASE(0)) & w->sda) != 0u; }

/* Counted from the end of the last wait, so that the code in between is part of the time; after a pause, from now. */
static void wire_wait(void *c)
{
    wires_t *w = c;
    const uint32_t third = w->third, now = rd32(DWT_CYCCNT);
    uint32_t from = w->from;
    if (now - from > third) { from = now - third / 2u; } /* late already: at least half a third from here */
    while (rd32(DWT_CYCCNT) - from < third) { }
    w->from = from + third;
}

static softi2c_pins_t sensor_pins = {wire_scl, wire_sda, wire_scl_in, wire_sda_in, wire_wait, &sensor_wires};
static softi2c_pins_t eeprom_pins = {wire_scl, wire_sda, wire_scl_in, wire_sda_in, wire_wait, &eeprom_wires};
const i2c_bus_t SENSOR_BUS = {softi2c_xfer, &sensor_pins};
const i2c_bus_t EEPROM_BUS = {softi2c_xfer, &eeprom_pins};

static void bus_start(softi2c_pins_t *pins)
{
    wires_t *w = pins->ctx;
    w->scl_port = GPIO_BASE(w->scl_pin >> 4);
    w->sda_port = GPIO_BASE(w->sda_pin >> 4);
    w->scl = BIT((uint32_t)w->scl_pin & 15u);
    w->sda = BIT((uint32_t)w->sda_pin & 15u);
    w->third = w->third_ns * (chip_clock_hz() / 1000000u) / 1000u;
    chip_pin_write(w->scl_pin, true);
    chip_pin_write(w->sda_pin, true);
    chip_pin_mode(w->scl_pin, PIN_OUT_OPEN_DRAIN);
    chip_pin_mode(w->sda_pin, PIN_OUT_OPEN_DRAIN);
    chip_wait_us(10);
    softi2c_recover(pins); /* a reset may have caught the device in the middle of a byte */
}

void wiring_buses_start(void)
{
    bus_start(&sensor_pins);
    bus_start(&eeprom_pins);
}

/* ---- encoders ---- */

static void encoder_start(uint32_t t, int first_pin, int second_pin)
{
    chip_pin_write(first_pin, true); /* pulled up: an encoder may have open-collector outputs */
    chip_pin_write(second_pin, true);
    chip_pin_mode(first_pin, PIN_INPUT_PULL);
    chip_pin_mode(second_pin, PIN_INPUT_PULL);
    wr32(TIM_CR1(t), 0);
    wr32(TIM_PSC(t), 0);
    wr32(TIM_ARR(t), 0xFFFFu);
    wr32(TIM_CCMR1(t), CCMR_ENCODER_INPUTS);
    wr32(TIM_CCER(t), 0);
    wr32(TIM_SMCR(t), TIM_ENCODER_BOTH);
    wr32(TIM_CNT(t), 0);
    wr32(TIM_CR1(t), TIM_CEN);
}

void wiring_encoders_start(void)
{
    encoder_start(TIM4_BASE, BOARD_ENC_TIM4_PINS, BOARD_ENC_TIM4_PINS + 1);
    encoder_start(TIM5_BASE, BOARD_ENC_TIM5_PINS, BOARD_ENC_TIM5_PINS + 1);
    encoder_start(TIM2_BASE, BOARD_ENC_DRIVE_PINS, BOARD_PIN(PORT_B, 3));
}

uint16_t wiring_count(int encoder)
{
    static const uint32_t TIMER[3] = {TIM4_BASE, TIM5_BASE, TIM2_BASE};
    return (uint16_t)rd32(TIM_CNT(TIMER[encoder]));
}

/* ---- battery ---- */

void wiring_battery_start(void)
{
    set32(RCC_AHBENR, AHB_DMA1);
    set32(RCC_APB2ENR, APB2_ADC1);
    wr32(ADC1_CR2, ADC_ADON);
    chip_wait_us(10);
    set32(ADC1_CR2, ADC_RSTCAL);
    for (int i = 0; i < 1000 && (rd32(ADC1_CR2) & ADC_RSTCAL) != 0u; i++) { }
    set32(ADC1_CR2, ADC_CAL);
    for (int i = 0; i < 1000 && (rd32(ADC1_CR2) & ADC_CAL) != 0u; i++) { }
    wr32(DMA1_CCR(1), 0);
    wr32(DMA1_CPAR(1), ADC1_DR);
    wr32(DMA1_CMAR(1), dma_address(hal_adc_samples));
    wr32(DMA1_CNDTR(1), ADC_SAMPLES);
    wr32(DMA1_CCR(1), DMA_MINC | DMA_CIRC | DMA_PSIZE_16 | DMA_MSIZE_16 | DMA_EN);
    wr32(ADC1_SMPR1, 7u << (3u * (BOARD_BATTERY_ADC_CHANNEL - 10u))); /* the longest sampling time: the divider is high-ohmic */
    wr32(ADC1_SQR1, 0);
    wr32(ADC1_SQR3, BOARD_BATTERY_ADC_CHANNEL);
    wr32(ADC1_CR2, ADC_ADON | ADC_CONT | ADC_DMA | ADC_EXTSEL_SW | ADC_EXTTRIG);
    set32(ADC1_CR2, ADC_SWSTART);
}

uint16_t wiring_battery_mv(void)
{
    uint32_t sum = 0;
    for (uint32_t i = 0; i < ADC_SAMPLES; i++) { sum += ((volatile uint16_t *)hal_adc_samples)[i] & 0xFFFu; }
    return (uint16_t)(sum * REFERENCE_MV / (4095u * ADC_SAMPLES) * BOARD_BATTERY_DIVIDER);
}
