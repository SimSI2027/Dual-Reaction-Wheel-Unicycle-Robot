/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The USB frames (02-protocol F1, F2, F3; PR-15). Every frame: AA AA, a
 * function byte, a length byte, the payload, the low 8 bits of the sum of all
 * bytes before. Multi-byte values big-endian.
 *
 * One frame a tick. F1 is the usual one; F2 once a second and just after every
 * change of mode, and F3 events (at most five a second) take its place.
 */
#include <string.h>

#include "modules.h"

#define F2_PERIOD_TICKS  TICK_HZ
#define F2_CHANGE_TICKS  10u    /* 50 ms after a change of mode: the first steps of a start keep their F1, the event says when it was */

typedef struct {
    sup_event_t e;
    uint32_t tick;
} queued_t;

static struct {
    uint8_t  frame[TELEMETRY_F1_SIZE];
    queued_t queue[TELEMETRY_QUEUE];
    uint8_t  head, count;
    uint32_t window_start;       /* of the second in which events are counted */
    uint8_t  window_events;
    uint16_t step_max, step_max_since;
    uint16_t late;
    uint32_t valid_at_last_f2;
    bool     f2_owed;            /* it did not get out */
    uint8_t  mode_told;          /* in the last F2: a soft start is over in half a second, so a change is not left to the next one */
    uint8_t  mode_new;           /* ticks since it changed */
    uint8_t  built;              /* the last frame, and what to put back if it does not get out */
    uint16_t step_max_before;
    uint32_t valid_before;
} tm;

void telemetry_init(void) { memset(&tm, 0, sizeof tm); }

void telemetry_event(const sup_event_t *e, uint32_t tick)
{
    if (tm.count >= TELEMETRY_QUEUE) { return; }
    queued_t *q = &tm.queue[(tm.head + tm.count) % TELEMETRY_QUEUE];
    q->e = *e;
    q->tick = tick;
    tm.count++;
}

static uint8_t *put16(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v >> 8);
    p[1] = (uint8_t)v;
    return p + 2;
}

static uint8_t *put32(uint8_t *p, uint32_t v) { return put16(put16(p, v >> 16), v); }

static uint8_t *put_float(uint8_t *p, float value)
{
    uint32_t bits;
    memcpy(&bits, &value, sizeof bits);
    return put32(p, bits);
}

static uint16_t clamp_u16(uint32_t v) { return v > 0xFFFFu ? 0xFFFFu : (uint16_t)v; }

/* Header already written up to the payload's end: adds the sum and returns the length. */
static uint16_t finish(uint8_t function, uint8_t *end)
{
    uint8_t sum = 0;
    uint16_t len = (uint16_t)(end - tm.frame);
    tm.frame[0] = 0xAA;
    tm.frame[1] = 0xAA;
    tm.frame[2] = function;
    tm.frame[3] = (uint8_t)(len - 4u);
    for (uint16_t i = 0; i < len; i++) { sum = (uint8_t)(sum + tm.frame[i]); }
    tm.frame[len] = sum;
    tm.built = function;
    return (uint16_t)(len + 1u);
}

static uint16_t build_f1(const telemetry_in_t *in)
{
    uint8_t *p = tm.frame + 4;
    p = put_float(p, (float)in->att->roll_cd / 100.0f);
    p = put_float(p, (float)in->att->pitch_cd / 100.0f);
    p = put_float(p, (float)in->att->heading_cd / 100.0f);
    p = put_float(p, in->att->rate_roll);
    p = put_float(p, in->att->rate_pitch);
    p = put_float(p, in->att->rate_yaw);
    p = put_float(p, in->fly_a);
    p = put_float(p, in->fly_b);
    p = put_float(p, in->drive);
    p = put_float(p, in->motors.fly_a);
    p = put_float(p, in->motors.fly_b);
    p = put_float(p, in->motors.drive);
    return finish(0xF1, p);
}

static uint16_t build_f2(const telemetry_in_t *in)
{
    uint8_t *p = tm.frame + 4;
    p = put16(p, FW_VERSION);
    *p++ = in->mode;
    tm.mode_told = in->mode;
    tm.mode_new = 0;
    *p++ = in->reason;
    p = put16(p, in->flags);
    p = put16(p, (uint16_t)in->zero_roll_cd);
    p = put16(p, (uint16_t)in->zero_pitch_cd);
    p = put16(p, (uint16_t)in->balance_roll_cd);
    p = put16(p, (uint16_t)in->balance_pitch_cd);
    p = put16(p, in->features);
    p = put16(p, tm.step_max);
    p = put16(p, tm.step_max_since);
    p = put16(p, in->battery_mv);
    p = put32(p, in->tick);
    p = put16(p, tm.late);
    p = put16(p, clamp_u16(in->valid_frames - tm.valid_at_last_f2));
    p = put16(p, clamp_u16(in->link_errors));
    p = put16(p, in->watchdog_resets);
    tm.step_max_before = tm.step_max_since;
    tm.valid_before = tm.valid_at_last_f2;
    tm.step_max_since = 0;
    tm.valid_at_last_f2 = in->valid_frames;
    return finish(0xF2, p);
}

static uint16_t build_f3(void)
{
    const queued_t *q = &tm.queue[tm.head];
    uint8_t *p = tm.frame + 4;
    *p++ = q->e.id;
    p = put32(p, q->tick);
    p = put16(p, (uint16_t)q->e.a);
    p = put16(p, (uint16_t)q->e.b);
    p = put16(p, (uint16_t)q->e.c);
    tm.head = (uint8_t)((tm.head + 1u) % TELEMETRY_QUEUE);
    tm.count--;
    return finish(0xF3, p);
}

uint16_t telemetry_tick(const telemetry_in_t *in, const uint8_t **frame)
{
    if (in->step_us > tm.step_max) { tm.step_max = in->step_us; }
    if (in->step_us > tm.step_max_since) { tm.step_max_since = in->step_us; }
    if (in->sample_late && tm.late < 0xFFFFu) { tm.late++; }
    if (in->tick - tm.window_start >= TICK_HZ) {
        tm.window_start = in->tick;
        tm.window_events = 0;
    }

    *frame = tm.frame;
    if (in->tick % F2_PERIOD_TICKS == 0u || tm.f2_owed) {
        tm.f2_owed = false;
        return build_f2(in);
    }
    if (tm.count > 0u && tm.window_events < TELEMETRY_EVENTS_PER_SECOND) {
        tm.window_events++;
        return build_f3();
    }
    if (in->mode != tm.mode_told && tm.mode_new++ >= F2_CHANGE_TICKS) { return build_f2(in); }
    return build_f1(in);
}

/*
 * A step that is shorter than the one before comes to its frame while that one's is still on the way (an F1 takes 4.6 of
 * the 5 ms). The step that stops the motors is one: without this, the event that says why would be the one to get lost.
 */
void telemetry_not_sent(void)
{
    if (tm.built == 0xF3) {
        tm.head = (uint8_t)((tm.head + TELEMETRY_QUEUE - 1u) % TELEMETRY_QUEUE);
        tm.count++;
        tm.window_events--;
    } else if (tm.built == 0xF2) {
        tm.f2_owed = true;
        tm.step_max_since = tm.step_max_before;
        tm.valid_at_last_f2 = tm.valid_before;
    }
    tm.built = 0;
}
