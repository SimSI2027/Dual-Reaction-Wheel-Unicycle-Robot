/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "wiring.h"

#include "board_config.h"
#include "chip.h"
#include "i2c_bits.h"
#include "regs.h"

#define ADC_SAMPLES       16u
#define REFERENCE_MV      3300u
/* A third of a bit; the clock is low for two of them. A bit takes 2.8 thirds at least, however fast the code runs (sensor_scl: high for
   four fifths, then two whole waits): 64 cycles a third are 2.5 us a bit, the 400 kHz the bus is made for and never more (question Q35). */
#define SENSOR_THIRD_NS   900u
#define EEPROM_THIRD_NS   3400u  /* 100 kHz */

#ifdef FW_SIM_REGS
uint16_t hal_adc_samples[ADC_SAMPLES]; /* the test plays the converter */
#else
static uint16_t hal_adc_samples[ADC_SAMPLES];
#endif

/* ---- the two bit-banged buses ---- */

/* Counted from the end of the last wait, so that the code in between is part of the time; after a pause, from now. */
typedef struct { uint32_t third, from; } pace_t; /* cycles; worked out in bus_start(), after the clock is set */

BITS void wait_third(pace_t *t)
{
    const uint32_t third = t->third, now = rd32(DWT_CYCCNT);
    uint32_t from = t->from;
    if (now - from > third) { from = now - third / 2u; } /* late already: at least half a third from here */
    while (rd32(DWT_CYCCNT) - from < third) { }
    t->from = from + third;
}

#define WIRE_PORT(pin)      GPIO_BASE((uint32_t)(pin) >> 4)
#define WIRE_MASK(pin)      BIT((uint32_t)(pin) & 15u)
#define WIRE_SET(pin, high) wr32(WIRE_PORT(pin) + GPIO_BSRR(0) - GPIO_BASE(0), (high) ? WIRE_MASK(pin) : WIRE_MASK(pin) << 16)
#define WIRE_GET(pin)       ((rd32(WIRE_PORT(pin) + GPIO_IDR(0) - GPIO_BASE(0)) & WIRE_MASK(pin)) != 0u)

/* The sensor's wires are read in every tick: all constants, so that nothing of this is left but the accesses. */
static pace_t sensor_pace;
/* The clock's high time counts from the moment it really rises: however much code the compiler puts before that edge, it stays high
   for four fifths of a third, 0.72 us (0.6 is the least). The low time, two thirds, has 0.48 us in hand for a late edge. */
BITS void sensor_scl(void *c, bool high)
{
    (void)c;
    WIRE_SET(BOARD_IMU_SCL_PIN, high);
    if (high) { sensor_pace.from = rd32(DWT_CYCCNT) - sensor_pace.third / 5u; }
}
BITS void sensor_sda(void *c, bool high) { (void)c; WIRE_SET(BOARD_IMU_SDA_PIN, high); }
BITS bool sensor_scl_in(void *c) { (void)c; return WIRE_GET(BOARD_IMU_SCL_PIN); }
BITS bool sensor_sda_in(void *c) { (void)c; return WIRE_GET(BOARD_IMU_SDA_PIN); }
BITS void sensor_wait(void *c) { (void)c; wait_third(&sensor_pace); }
static const softi2c_pins_t sensor_pins = {sensor_scl, sensor_sda, sensor_scl_in, sensor_sda_in, sensor_wait, 0};
static int sensor_xfer(void *ctx, uint8_t address, const uint8_t *w, uint16_t wn, uint8_t *r, uint16_t rn)
{
    (void)ctx;
    return i2c_transfer(&sensor_pins, address, w, wn, r, rn);
}

static pace_t eeprom_pace;
static void eeprom_scl(void *c, bool high) { (void)c; WIRE_SET(BOARD_EEPROM_SCL_PIN, high); }
static void eeprom_sda(void *c, bool high) { (void)c; WIRE_SET(BOARD_EEPROM_SDA_PIN, high); }
static bool eeprom_scl_in(void *c) { (void)c; return WIRE_GET(BOARD_EEPROM_SCL_PIN); }
static bool eeprom_sda_in(void *c) { (void)c; return WIRE_GET(BOARD_EEPROM_SDA_PIN); }
static void eeprom_wait(void *c) { (void)c; wait_third(&eeprom_pace); }
static softi2c_pins_t eeprom_pins = {eeprom_scl, eeprom_sda, eeprom_scl_in, eeprom_sda_in, eeprom_wait, 0};

const i2c_bus_t SENSOR_BUS = {sensor_xfer, 0};
const i2c_bus_t EEPROM_BUS = {softi2c_xfer, &eeprom_pins};

static void bus_start(const softi2c_pins_t *pins, pace_t *pace, uint32_t third_ns, int scl, int sda)
{
    pace->third = third_ns * (chip_clock_hz() / 1000000u) / 1000u;
    chip_pin_write(scl, true);
    chip_pin_write(sda, true);
    chip_pin_mode(scl, PIN_OUT_OPEN_DRAIN);
    chip_pin_mode(sda, PIN_OUT_OPEN_DRAIN);
    chip_wait_us(10);
    softi2c_recover(pins); /* a reset may have caught the device in the middle of a byte */
}

void wiring_buses_start(void)
{
    bus_start(&sensor_pins, &sensor_pace, SENSOR_THIRD_NS, BOARD_IMU_SCL_PIN, BOARD_IMU_SDA_PIN);
    bus_start(&eeprom_pins, &eeprom_pace, EEPROM_THIRD_NS, BOARD_EEPROM_SCL_PIN, BOARD_EEPROM_SDA_PIN);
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
