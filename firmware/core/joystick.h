/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* The joystick angle table of 02-protocol (PR-9). */
#ifndef FW_JOYSTICK_H
#define FW_JOYSTICK_H

#include <stdbool.h>
#include <stdint.h>

#define JOY_RELEASED_ANGLE 510u
#define JOY_SPEED_STRAIGHT 12   /* drive units */
#define JOY_SPEED_DIAGONAL 10

typedef struct {
    int8_t drive_target; /* drive units: 0, +-12, +-10; positive = forward */
    int8_t turn;         /* +1 left (heading grows), -1 right, 0 none */
    bool   released;     /* no drive and no turn */
} joy_cmd_t;

joy_cmd_t joy_map(uint16_t angle);

#endif
