/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Parser for the Bluetooth command stream (02-protocol PR-3 to PR-8, SF-15).
 *
 * The frame kinds have no common length field, so the parser keeps the bytes
 * of the frame it is in and checks them again from the first one each time a
 * byte arrives. There is no state that can get stuck: a frame that turns out
 * wrong loses its first byte and the rest is read again (PR-3, PR-6). Before a
 * byte is taken in, the stored bytes are always a frame that is still
 * possible and not yet complete, so they never exceed PP_MAX_FRAME - 1 (PR-5).
 *
 * The stop key has a second, independent matcher over the raw bytes: its five
 * bytes in a row stop the robot whatever state the frames are in (SF-17).
 *
 * Use, once per tick:
 *     for each received byte:  pp_push(&pp, byte, tick);
 *                              while (pp_next(&pp, tick, &frame)) handle(frame);
 *     then once:               while (pp_next(&pp, tick, &frame)) handle(frame);   // the time limit (PR-4)
 *                              if (pp_take_raw_stop(&pp)) stop();
 */
#ifndef PROTO_PARSER_H
#define PROTO_PARSER_H

#include <stdbool.h>
#include <stdint.h>

#define PP_MAX_FRAME      34u   /* a settings frame with five values of five digits */
#define PP_GAP_TICKS      40u   /* PR-4: 0.2 s between two bytes of a frame */
#define PP_FRAME_TICKS    300u  /* PR-4: 1.5 s from a frame's first byte */

typedef enum {
    PP_FRAME_KEY = 1,      /* 79 62 KK 0A 0D */
    PP_FRAME_JOYSTICK,     /* 79 64 A B 0A 0D */
    PP_FRAME_SHORT,        /* 79 76 VV 0A 0D */
    PP_FRAME_COMMAND,      /* 79 78 CC HI LO CRC 0A 0D */
    PP_FRAME_SETTINGS      /* AA AF L1..L5 digits 0A 0D */
} pp_kind_t;

typedef struct {
    pp_kind_t kind;
    uint8_t   key;         /* KEY */
    uint16_t  angle;       /* JOYSTICK: A + B, 0 to 510 */
    uint8_t   value;       /* SHORT: VV */
    uint8_t   command;     /* COMMAND: CC */
    int16_t   argument;    /* COMMAND: HI LO, signed */
    bool      present[5];  /* SETTINGS: slot given (its length was not 0) */
    uint32_t  values[5];   /* SETTINGS: 0 to 99999 */
} pp_frame_t;

typedef struct {
    uint8_t  buf[PP_MAX_FRAME];
    uint16_t at[PP_MAX_FRAME];  /* arrival tick of each byte, low 16 bits */
    uint8_t  len;
    uint8_t  stop_progress;     /* raw stop matcher */
    bool     raw_stop;
    bool     settings_refused;  /* a damaged settings frame was dropped (PR-11: flag 128) */
    uint32_t valid_frames;
    uint32_t link_errors;       /* broken frames (PR-3) and bytes that found no room */
} pp_t;

void pp_init(pp_t *pp);
void pp_push(pp_t *pp, uint8_t byte, uint32_t now_tick);
bool pp_next(pp_t *pp, uint32_t now_tick, pp_frame_t *out);
bool pp_take_raw_stop(pp_t *pp);
bool pp_take_settings_refused(pp_t *pp);

#endif
