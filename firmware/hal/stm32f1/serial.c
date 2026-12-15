/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* RM0008: USART and DMA chapters. DMA 1 channels: 4 = USART1 out, 6 = USART2 in, 7 = USART2 out. */
#include "serial.h"

#include <string.h>

#include "board_config.h"
#include "chip.h"
#include "regs.h"

#define BT_BAUD   9600u
#define USB_BAUD  115200u
#define CH_USB_TX 4u
#define CH_BT_RX  6u
#define CH_BT_TX  7u

#ifdef FW_SIM_REGS
uint8_t serial_bt_in[SERIAL_BT_RX_SIZE]; /* the test plays DMA */
#else
static uint8_t serial_bt_in[SERIAL_BT_RX_SIZE];
#endif
static uint8_t bt_out[SERIAL_TX_MAX], usb_out[SERIAL_TX_MAX];
static uint16_t bt_read;

static uint32_t divider(uint32_t clock, uint32_t baud) { return (clock + baud / 2u) / baud; }

static bool send(uint32_t channel, uint8_t *buffer, const uint8_t *data, uint16_t len)
{
    if (len == 0u || len > SERIAL_TX_MAX || rd32(DMA1_CNDTR(channel)) != 0u) { return false; }
    memcpy(buffer, data, len);
    wr32(DMA1_CCR(channel), 0);
    wr32(DMA1_IFCR, DMA_ALL(channel));
    wr32(DMA1_CMAR(channel), dma_address(buffer));
    wr32(DMA1_CNDTR(channel), len);
    wr32(DMA1_CCR(channel), DMA_MINC | DMA_DIR_OUT | DMA_EN);
    return true;
}

void serial_bt_start(void)
{
    set32(RCC_AHBENR, AHB_DMA1);
    set32(RCC_APB1ENR, APB1_USART2);
    chip_pin_write(BOARD_BT_TX_PIN, true);
    chip_pin_mode(BOARD_BT_TX_PIN, PIN_ALT_2MHZ);
    chip_pin_write(BOARD_BT_RX_PIN, true); /* pulled up: silence if no module is fitted */
    chip_pin_mode(BOARD_BT_RX_PIN, PIN_INPUT_PULL);
    wr32(USART_BRR(USART2_BASE), divider(chip_clock_hz() / 2u, BT_BAUD));
    wr32(USART_CR3(USART2_BASE), USART_DMAR | USART_DMAT);
    wr32(USART_CR1(USART2_BASE), USART_UE | USART_TE | USART_RE);

    bt_read = 0;
    wr32(DMA1_CCR(CH_BT_RX), 0);
    wr32(DMA1_CPAR(CH_BT_RX), USART_DR(USART2_BASE));
    wr32(DMA1_CMAR(CH_BT_RX), dma_address(serial_bt_in));
    wr32(DMA1_CNDTR(CH_BT_RX), SERIAL_BT_RX_SIZE);
    wr32(DMA1_CCR(CH_BT_RX), DMA_MINC | DMA_CIRC | DMA_EN);
    wr32(DMA1_CCR(CH_BT_TX), 0);
    wr32(DMA1_CNDTR(CH_BT_TX), 0);
    wr32(DMA1_CPAR(CH_BT_TX), USART_DR(USART2_BASE));
}

uint16_t serial_bt_receive(uint8_t *dst, uint16_t max)
{
    const uint16_t written = (uint16_t)((SERIAL_BT_RX_SIZE - (rd32(DMA1_CNDTR(CH_BT_RX)) & 0xFFFFu)) % SERIAL_BT_RX_SIZE);
    uint16_t n = 0;
    while (n < max && bt_read != written) {
        dst[n++] = ((volatile const uint8_t *)serial_bt_in)[bt_read];
        bt_read = (uint16_t)((bt_read + 1u) % SERIAL_BT_RX_SIZE);
    }
    return n;
}

bool serial_bt_send(const uint8_t *data, uint16_t len) { return send(CH_BT_TX, bt_out, data, len); }

void serial_usb_start(void)
{
    set32(RCC_AHBENR, AHB_DMA1);
    set32(RCC_APB2ENR, APB2_USART1);
    chip_pin_write(BOARD_USB_TX_PIN, true);
    chip_pin_mode(BOARD_USB_TX_PIN, PIN_ALT_2MHZ);
    wr32(USART_BRR(USART1_BASE), divider(chip_clock_hz(), USB_BAUD));
    wr32(USART_CR3(USART1_BASE), USART_DMAT);
    wr32(USART_CR1(USART1_BASE), USART_UE | USART_TE); /* PR-2: no receiver */
    wr32(DMA1_CCR(CH_USB_TX), 0);
    wr32(DMA1_CNDTR(CH_USB_TX), 0);
    wr32(DMA1_CPAR(CH_USB_TX), USART_DR(USART1_BASE));
}

bool serial_usb_send(const uint8_t *data, uint16_t len) { return send(CH_USB_TX, usb_out, data, len); }
