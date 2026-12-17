/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The two serial links, by DMA: Bluetooth (USART2, both ways) and USB
 * (USART1, sending only: PR-2, the receiver is never switched on). Shared by
 * the firmware and the bootloader. Nothing here waits.
 */
#ifndef FW_SERIAL_H
#define FW_SERIAL_H

#include <stdbool.h>
#include <stdint.h>

#define SERIAL_BT_RX_SIZE 512u /* at 9600 baud half a second */
#define SERIAL_TX_MAX     128u

void serial_bt_start(void);
uint16_t serial_bt_receive(uint8_t *dst, uint16_t max);
bool serial_bt_send(const uint8_t *data, uint16_t len); /* false: the last one is still going, or too long */

void serial_usb_start(void);
bool serial_usb_send(const uint8_t *data, uint16_t len);

#endif
