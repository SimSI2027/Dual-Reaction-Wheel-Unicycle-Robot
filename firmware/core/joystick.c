/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "joystick.h"

joy_cmd_t joy_map(uint16_t angle)
{
    joy_cmd_t c = {0, 0, false};
    if (angle <= 20u) { c.turn = -1; }                                   /* spin right */
    else if (angle <= 69u) { c.drive_target = -JOY_SPEED_DIAGONAL; c.turn = 1; }
    else if (angle <= 110u) { c.drive_target = -JOY_SPEED_STRAIGHT; }
    else if (angle <= 159u) { c.drive_target = -JOY_SPEED_DIAGONAL; c.turn = -1; }
    else if (angle <= 200u) { c.turn = 1; }                              /* spin left */
    else if (angle <= 249u) { c.drive_target = JOY_SPEED_DIAGONAL; c.turn = 1; }
    else if (angle <= 290u) { c.drive_target = JOY_SPEED_STRAIGHT; }
    else if (angle <= 339u) { c.drive_target = JOY_SPEED_DIAGONAL; c.turn = -1; }
    else if (angle <= 359u) { c.turn = -1; }                             /* spin right */
    /* 360 to 509, 510 and anything above: released */
    c.released = c.drive_target == 0 && c.turn == 0;
    return c;
}
