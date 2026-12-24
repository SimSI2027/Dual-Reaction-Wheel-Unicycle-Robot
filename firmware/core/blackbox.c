/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The black box (2.3.0, 02-protocol PR-22): every tick of the interesting
 * moments of a run, 200 a second, in RAM that nothing else uses. A run begins
 * it afresh; after the run an app fetches it over Bluetooth with command 62,
 * which only reads. Nothing here acts on the robot.
 *
 * A record is 16 bytes (the rates are the angles' differences from tick to tick):
 *   0-1   roll, 0.01 deg            2-3  pitch, 0.01 deg        4-5  heading, 0.01 deg modulo 655.36
 *   6-8   reaction wheels A and B, encoder counts of the tick, 12 bits each, signed
 *   9     drive wheel, counts of the tick
 *   10-12 commands A, B (28 PWM a step) and drive (48), as written to the pins
 *   13    low 4 bits: the turning law's phase; bits 4 to 7: a bump is felt, it rolls back, the law is the firm one, Running
 *   14    even ticks: the change of A + B the law asked for; odd ticks: of A - B (12 units/s2 a step)
 *   15    even ticks: the drive's planned speed (0.25 counts a tick); odd ticks: the heading still to go (deg)
 *
 * Six slots: the end (a ring: the last 2.5 s before the motors went off and
 * 0.5 s after), the start (the first 2 s), and four moments of 1.5 s each, a
 * third of it before what set them off: the catch, a sweep, a bump, a drive's beginning.
 * A new moment takes the slot of the last one of its own kind and variant, a
 * free slot, or the oldest slot of the kind that has most: so a run that
 * compares four variants keeps one of each.
 */
#include <string.h>

#include "crc.h"
#include "modules.h"

#define EVENT_FIRST 2u
#define TAIL_TICKS  100u
#define DUMP_NONE   0xFFu

static const uint16_t CAPACITY[BB_SLOTS] = {BB_END_TICKS, BB_START_TICKS, BB_EVENT_TICKS, BB_EVENT_TICKS, BB_EVENT_TICKS, BB_EVENT_TICKS};

typedef struct {
    uint16_t count;      /* records */
    uint16_t head;       /* the ring's next place; others: unused */
    uint16_t trigger;    /* records before the one that set it off */
    uint32_t last_tick;  /* of its newest record */
    uint8_t  kind, sub;
    uint8_t  order;      /* the higher the newer */
} slot_t;

static uint8_t store[BB_BYTES]; /* apart from the bookkeeping: a new run clears that, never these 35 KB (a tick has no time for it) */

static struct {
    slot_t   slot[BB_SLOTS];
    bool     was_on;
    uint8_t  tail, active, order, run, reason, turn_variant, drive_variant;
    /* the fetch */
    uint8_t  dump_slot, dump_last;
    bool     have;       /* 2.4.0: the app has said that it holds this run's box (command 62, BB_FETCH_HAVE) */
    bool     dump_header;
    uint16_t dump_at, dump_seq;  /* bytes of the slot sent; frames */
    uint16_t dump_crc;
} b;

static uint8_t *place(uint8_t slot)
{
    uint32_t at = 0;
    for (uint8_t i = 0; i < slot; i++) { at += (uint32_t)CAPACITY[i] * BB_RECORD; }
    return &store[at];
}

void bb_init(void)
{
    memset(&b, 0, sizeof b);
    b.active = DUMP_NONE;
    b.dump_slot = DUMP_NONE;
}

static int32_t limited(int32_t x, int32_t most) { return x > most ? most : x < -most ? -most : x; }

static int32_t stepped(int32_t x, int32_t step) { return limited(x >= 0 ? (x + step / 2) / step : -((-x + step / 2) / step), 127); }

static void pack(const bb_in_t *in, uint8_t *r)
{
    const int32_t roll = limited(in->roll_cd, 32767), pitch = limited(in->pitch_cd, 32767);
    const uint32_t a = (uint32_t)limited(in->enc_fly_a, 2047) & 0xFFFu, bb = (uint32_t)limited(in->enc_fly_b, 2047) & 0xFFFu;
    const bool odd = (in->tick & 1u) != 0u;
    r[0] = (uint8_t)((uint32_t)roll >> 8); r[1] = (uint8_t)roll;
    r[2] = (uint8_t)((uint32_t)pitch >> 8); r[3] = (uint8_t)pitch;
    r[4] = (uint8_t)((uint32_t)in->heading_cd >> 8); r[5] = (uint8_t)in->heading_cd;
    r[6] = (uint8_t)(a >> 4); r[7] = (uint8_t)((a << 4) | (bb >> 8)); r[8] = (uint8_t)bb;
    r[9] = (uint8_t)limited(in->enc_drive, 127);
    r[10] = (uint8_t)stepped(in->cmd_a, 28); r[11] = (uint8_t)stepped(in->cmd_b, 28); r[12] = (uint8_t)stepped(in->cmd_drive, 48);
    r[13] = (uint8_t)((in->law.phase & 15u) | (in->law.bumped ? 16u : 0u) | (in->law.retreats ? 32u : 0u) | (in->law.firm ? 64u : 0u) | (in->running ? 128u : 0u));
    r[14] = (uint8_t)stepped(odd ? in->law.want_opposed : in->law.want_common, 12);
    r[15] = (uint8_t)limited(odd ? in->law.to_go_deg : in->law.plan_speed_q, 127);
}

/* The slot for a new moment of this kind and variant. */
static uint8_t slot_for(uint8_t kind, uint8_t sub)
{
    uint8_t n[8] = {0}, most = 0, oldest = EVENT_FIRST;
    for (uint8_t i = EVENT_FIRST; i < BB_SLOTS; i++) {
        if (b.slot[i].kind == kind && b.slot[i].sub == sub) { return i; }
    }
    for (uint8_t i = EVENT_FIRST; i < BB_SLOTS; i++) {
        if (b.slot[i].kind == 0u) { return i; }
        n[b.slot[i].kind & 7u]++;
    }
    for (uint8_t k = 1; k < 8u; k++) { if (n[k] > n[most]) { most = k; } }
    for (uint8_t i = EVENT_FIRST; i < BB_SLOTS; i++) {
        if ((b.slot[i].kind & 7u) == most && (b.slot[oldest].kind & 7u) != most) { oldest = i; }
        if ((b.slot[i].kind & 7u) == most && b.slot[i].order < b.slot[oldest].order) { oldest = i; }
    }
    return oldest;
}

static void begin_moment(uint8_t kind, uint8_t sub, uint32_t tick)
{
    const uint8_t i = slot_for(kind, sub);
    slot_t *s = &b.slot[i], *ring = &b.slot[BB_END];
    uint16_t n = ring->count < BB_PRE_TICKS ? ring->count : BB_PRE_TICKS; /* with the record of this tick, which is in the ring already */
    uint8_t *to = place(i);
    const uint8_t *from = place(BB_END);
    for (uint16_t k = 0; k < n; k++) {
        const uint16_t at = (uint16_t)((ring->head + BB_END_TICKS - n + k) % BB_END_TICKS);
        memcpy(&to[(uint32_t)k * BB_RECORD], &from[(uint32_t)at * BB_RECORD], BB_RECORD);
    }
    s->count = n;
    s->trigger = (uint16_t)(n - 1u);
    s->last_tick = tick;
    s->kind = kind;
    s->sub = sub;
    s->order = ++b.order;
    b.active = i;
}

void bb_tick(const bb_in_t *in)
{
    uint8_t record[BB_RECORD];
    slot_t *ring = &b.slot[BB_END], *start = &b.slot[BB_START];

    if (in->motors_on && !b.was_on) { /* a new run: the box begins afresh, and a fetch that was under way ends */
        const uint8_t run = (uint8_t)(b.run + 1u);
        bb_init();
        b.run = run;
        ring->kind = BB_KIND_END;
        start->kind = BB_KIND_START;
    }
    if (!in->motors_on && b.was_on) { b.tail = TAIL_TICKS; }
    b.was_on = in->motors_on;
    if (in->motors_on) { b.reason = 0; b.turn_variant = in->law.turn_variant; b.drive_variant = in->law.drive_variant; }
    else { if (b.tail == 0u) { return; } b.tail--; b.reason = in->reason; }

    pack(in, record);
    memcpy(&place(BB_END)[(uint32_t)ring->head * BB_RECORD], record, BB_RECORD);
    ring->head = (uint16_t)((ring->head + 1u) % BB_END_TICKS);
    if (ring->count < BB_END_TICKS) { ring->count++; }
    ring->last_tick = in->tick;
    if (start->count < BB_START_TICKS) {
        memcpy(&place(BB_START)[(uint32_t)start->count * BB_RECORD], record, BB_RECORD);
        start->count++;
        start->last_tick = in->tick;
    }
    if (b.active != DUMP_NONE) {
        slot_t *s = &b.slot[b.active];
        memcpy(&place(b.active)[(uint32_t)s->count * BB_RECORD], record, BB_RECORD);
        s->count++;
        s->last_tick = in->tick;
        if (s->count >= CAPACITY[b.active]) { b.active = DUMP_NONE; }
    } else if (in->law.moment != 0u && in->motors_on
               /* 2.4.0: a catch whose second after it the start's slot holds anyway is not kept twice (flight 1: every catch was; 4.8 KB and 7 s of each fetch) */
               && !(in->law.moment == BB_KIND_CATCH && start->count + (BB_EVENT_TICKS - BB_PRE_TICKS) <= BB_START_TICKS)) {
        begin_moment(in->law.moment, in->law.moment_sub, in->tick);
    }
}

bool bb_recording(void) { return b.was_on || b.tail != 0u; }
bool bb_fetching(void) { return b.dump_slot != DUMP_NONE; }
/* 2.4.0: a run's box that no app has said it holds. It stays as it is until the next run begins: over a lost link, a refused start, a new connection. */
bool bb_waits(void) { return b.run != 0u && !bb_recording() && !b.have; }

/* ---- the fetch (command 62): frames of 13 bytes, as the fast data's, with start bytes that no fast data has ---- */

bool bb_fetch(uint16_t which)
{
    if (which == BB_FETCH_STOP) { b.dump_slot = DUMP_NONE; return true; }
    if (which == BB_FETCH_HAVE) { if (!bb_recording()) { b.have = true; } return !bb_recording(); }
    if (bb_recording() || (which != BB_FETCH_ALL && which >= BB_SLOTS)) { return false; }
    b.dump_slot = which == BB_FETCH_ALL ? 0u : (uint8_t)which;
    b.dump_last = which == BB_FETCH_ALL ? (uint8_t)(BB_SLOTS - 1u) : (uint8_t)which;
    b.dump_header = true;
    return true;
}

static void put(uint8_t *f, uint16_t *at, uint32_t value, uint8_t bits)
{
    for (uint8_t i = bits; i > 0u; i--, (*at)++) {
        if ((value >> (i - 1u)) & 1u) { f[*at >> 3] |= (uint8_t)(0x80u >> (*at & 7u)); }
    }
}

/* Byte `at` of a slot, oldest record first. */
static uint8_t byte_of(uint8_t slot, uint16_t at)
{
    const slot_t *s = &b.slot[slot];
    uint16_t record = (uint16_t)(at / BB_RECORD);
    if (slot == BB_END) { record = (uint16_t)((s->head + BB_END_TICKS - s->count + record) % BB_END_TICKS); }
    return place(slot)[(uint32_t)record * BB_RECORD + at % BB_RECORD];
}

uint16_t bb_fetch_take(uint8_t *dst, uint16_t max)
{
    uint16_t n = 0;
    while (b.dump_slot != DUMP_NONE && n + BB_FRAME_SIZE <= max) {
        const slot_t *s = &b.slot[b.dump_slot];
        const uint16_t bytes = (uint16_t)(s->count * BB_RECORD);
        uint8_t *f = &dst[n];
        uint16_t at = 8;
        memset(f, 0, BB_FRAME_SIZE);
        if (b.dump_header) { /* what the slot is */
            f[0] = BB_FRAME_SLOT;
            put(f, &at, b.dump_slot, 4);
            put(f, &at, s->kind, 4);
            put(f, &at, s->sub, 4);
            put(f, &at, s->count, 12);
            put(f, &at, s->last_tick, 24);
            put(f, &at, s->trigger, 12);
            put(f, &at, b.reason > 63u ? 63u : b.reason, 6);
            put(f, &at, b.run, 8);
            put(f, &at, b.turn_variant, 4);
            put(f, &at, b.drive_variant, 4);
            b.dump_header = false;
            b.dump_at = 0;
            b.dump_seq = 0;
            b.dump_crc = 0xFFFFu;
        } else if (b.dump_at < bytes) { /* ten of its bytes */
            f[0] = BB_FRAME_DATA;
            f[1] = (uint8_t)b.dump_seq++;
            for (uint8_t k = 0; k < BB_FRAME_BYTES && b.dump_at < bytes; k++, b.dump_at++) { f[2u + k] = byte_of(b.dump_slot, b.dump_at); }
            /* the sum over the frames' ten bytes as they went out, the last one's padding too */
            for (uint8_t k = 0; k < BB_FRAME_BYTES; k++) {
                b.dump_crc ^= (uint16_t)((uint16_t)f[2u + k] << 8);
                for (uint8_t bit = 0; bit < 8u; bit++) {
                    const uint32_t shifted = (uint32_t)b.dump_crc << 1;
                    b.dump_crc = (uint16_t)((b.dump_crc & 0x8000u) != 0u ? shifted ^ 0x1021u : shifted);
                }
            }
        } else { /* its end; then the next slot, or the fetch is over */
            const bool last = b.dump_slot >= b.dump_last;
            f[0] = BB_FRAME_END;
            put(f, &at, b.dump_slot, 4);
            put(f, &at, last ? 1u : 0u, 4);
            put(f, &at, b.dump_seq, 16);
            put(f, &at, b.dump_crc, 16);
            put(f, &at, bytes, 16);
            if (last) { b.dump_slot = DUMP_NONE; }
            else { b.dump_slot++; b.dump_header = true; }
        }
        f[BB_FRAME_SIZE - 1u] = crc8_smbus(f, BB_FRAME_SIZE - 1u);
        n = (uint16_t)(n + BB_FRAME_SIZE);
    }
    return n;
}
