/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The black box (02-protocol PR-22): what it keeps of a run, which moments, and the frames of a fetch byte by byte. Every frame made
 * here is also printed with the prefix "BBOX " and read again by host_tests.py with the reader that the data pack uses
 * (prep/fast_frames.py): what that reads must be what went in.
 */
#include <string.h>

#include "crc.h"
#include "modules.h"
#include "t.h"

static bb_in_t in;
static uint8_t got[40 * BB_FRAME_SIZE];
static uint8_t slot_bytes[BB_END_TICKS * BB_RECORD + 16];
static struct { unsigned slot, kind, sub, count, last_tick, trigger, reason, run, tv, dv, frames, crc, bytes, last; int got; } seen[BB_SLOTS + 2];
static int slots_seen;

static uint32_t bits(const uint8_t *f, int from, int n)
{
    uint32_t v = 0;
    for (int i = from; i < from + n; i++) { v = (v << 1) | ((f[i >> 3] >> (7 - (i & 7))) & 1u); }
    return v;
}

static int signed_bits(const uint8_t *f, int from, int n) { const int v = (int)bits(f, from, n); return v >= 1 << (n - 1) ? v - (1 << n) : v; }
static int within(int x, int most) { return x > most ? most : x < -most ? -most : x; }

static uint16_t crc16(const uint8_t *d, unsigned n)
{
    uint16_t c = 0xFFFFu;
    for (unsigned i = 0; i < n; i++) {
        c ^= (uint16_t)((uint16_t)d[i] << 8);
        for (int b = 0; b < 8; b++) { const uint32_t shifted = (uint32_t)c << 1; c = (uint16_t)((c & 0x8000u) != 0u ? shifted ^ 0x1021u : shifted); }
    }
    return c;
}

/* A tick of a run: every value is told from the tick, so that a record says which tick it is. */
static void tick_of(uint32_t t, bool on, bool running, uint8_t moment, uint8_t sub)
{
    memset(&in, 0, sizeof in);
    in.tick = t;
    in.roll_cd = (int32_t)(t % 2000u) - 1000;
    in.pitch_cd = -(int32_t)(t % 700u);
    in.heading_cd = (int32_t)(t * 7u);
    in.enc_fly_a = (int16_t)((int32_t)(t % 4001u) - 2000);
    in.enc_fly_b = (int16_t)(1500 - (int32_t)(t % 3001u));
    in.enc_drive = (int16_t)((int32_t)(t % 61u) - 30);
    in.cmd_a = (int16_t)((int32_t)(t % 7001u) - 3500);
    in.cmd_b = (int16_t)(3500 - (int32_t)(t % 7001u));
    in.cmd_drive = (int16_t)((int32_t)(t % 12001u) - 6000);
    in.motors_on = on;
    in.running = running;
    in.reason = on ? 0 : 7;
    in.law.phase = (uint8_t)(t % 11u);
    in.law.bumped = t % 5u == 0u;
    in.law.retreats = t % 3u == 0u;
    in.law.firm = t % 2u == 0u;
    in.law.want_a = (int16_t)((int32_t)(t % 9001u) - 4500);
    in.law.want_b = (int16_t)(4500 - (int32_t)(t % 9001u));
    in.roll_rate = (int16_t)((int32_t)(t % 9003u) - 4501);
    in.pitch_rate = (int16_t)(4501 - (int32_t)(t % 9003u));
    in.turn_rate = (int16_t)((int32_t)(t % 9007u) - 4503);
    in.law.plan_speed_q = (int16_t)((int32_t)(t % 201u) - 100);
    in.law.to_go_deg = (int16_t)((int32_t)(t % 181u) - 90);
    in.law.turn_variant = 2;
    in.law.drive_variant = 3;
    in.law.moment = moment;
    in.law.moment_sub = sub;
    bb_tick(&in);
}

/* What a record of tick t must be, by 02-protocol's table. */
static void check_record(const uint8_t *r, uint32_t t, bool running)
{
    const int roll = (int)(t % 2000u) - 1000, pitch = -(int)(t % 700u);
    int a = (int)(t % 4001u) - 2000, b = 1500 - (int)(t % 3001u);
    const bool odd = (t & 1u) != 0u;
    CHECK_EQ((int16_t)((r[0] << 8) | r[1]), roll);
    CHECK_EQ((int16_t)((r[2] << 8) | r[3]), pitch);
    CHECK_EQ((unsigned)((r[4] << 8) | r[5]), (t * 7u) & 0xFFFFu);
    a = a > 2047 ? 2047 : a < -2047 ? -2047 : a; b = b > 2047 ? 2047 : b < -2047 ? -2047 : b;
    CHECK_EQ((r[6] << 4) | (r[7] >> 4), a & 0xFFF);
    CHECK_EQ(((r[7] & 15) << 8) | r[8], b & 0xFFF);
    CHECK_EQ((int8_t)r[9], (int)(t % 61u) - 30);
    CHECK_EQ(r[12] & 15u, t % 11u);
    CHECK_EQ((r[12] >> 4) & 1u, t % 5u == 0u);
    CHECK_EQ((r[12] >> 5) & 1u, t % 3u == 0u);
    CHECK_EQ((r[12] >> 6) & 1u, t % 2u == 0u);
    CHECK_EQ(r[12] >> 7, running);
    CHECK_EQ(signed_bits(r, 104, 13), within((int)(t % 9003u) - 4501, 4095));      /* 3.3.0: the three rates, every tick ... */
    CHECK_EQ(signed_bits(r, 117, 13), within(4501 - (int)(t % 9003u), 4095));
    CHECK_EQ(signed_bits(r, 130, 13), within((int)(t % 9007u) - 4503, 4095));
    CHECK_EQ(bits(r, 143, 1), odd);
    CHECK_EQ(signed_bits(r, 144, 13), within((int)(t % 9001u) - 4500, 4095));      /* ... and what was asked of the reaction wheels and the drive, exactly */
    CHECK_EQ(signed_bits(r, 157, 13), within(4500 - (int)(t % 9001u), 4095));
    CHECK_EQ(signed_bits(r, 170, 14), (int)(t % 12001u) - 6000);
    CHECK_EQ((int8_t)r[23], within(odd ? (int)(t % 181u) - 90 : (int)(t % 201u) - 100, 127));
}

/* Takes the whole fetch; keeps each slot's header and end, and the bytes of slot `keep`. Returns the frames. */
static int fetch_all(unsigned keep)
{
    int frames = 0, at = 0;
    unsigned n, seq = 0;
    slots_seen = 0;
    memset(seen, 0, sizeof seen);
    while ((n = bb_fetch_take(got, sizeof got)) != 0u) {
        CHECK_EQ(n % BB_FRAME_SIZE, 0);
        for (unsigned i = 0; i < n; i += BB_FRAME_SIZE, frames++) {
            const uint8_t *f = &got[i];
            CHECK_EQ(crc8_smbus(f, BB_FRAME_SIZE - 1u), f[BB_FRAME_SIZE - 1u]);
            CHECK(f[0] == BB_FRAME_SLOT || f[0] == BB_FRAME_DATA || f[0] == BB_FRAME_END);
            printf("BBOX ");
            for (unsigned k = 0; k < BB_FRAME_SIZE; k++) { printf("%02x", f[k]); }
            printf("\n");
            if (f[0] == BB_FRAME_SLOT) {
                seen[slots_seen].slot = bits(f, 8, 4); seen[slots_seen].kind = bits(f, 12, 4); seen[slots_seen].sub = bits(f, 16, 4);
                seen[slots_seen].count = bits(f, 20, 12); seen[slots_seen].last_tick = bits(f, 32, 24); seen[slots_seen].trigger = bits(f, 56, 12);
                seen[slots_seen].reason = bits(f, 68, 6); seen[slots_seen].run = bits(f, 74, 8); seen[slots_seen].tv = bits(f, 82, 4); seen[slots_seen].dv = bits(f, 86, 4);
                seq = 0; at = 0;
            } else if (f[0] == BB_FRAME_DATA) {
                CHECK_EQ(f[1], seq & 255u); seq++;
                if (seen[slots_seen].slot == keep && at + 10 <= (int)sizeof slot_bytes) { memcpy(&slot_bytes[at], &f[2], 10); at += 10; }
                seen[slots_seen].got += 10;
            } else {
                CHECK_EQ(bits(f, 8, 4), seen[slots_seen].slot);
                seen[slots_seen].last = bits(f, 12, 4); seen[slots_seen].frames = bits(f, 16, 16); seen[slots_seen].crc = bits(f, 32, 16); seen[slots_seen].bytes = bits(f, 48, 16);
                CHECK_EQ(seen[slots_seen].frames, seq);
                CHECK_EQ(seen[slots_seen].bytes, seen[slots_seen].count * BB_RECORD);
                CHECK_EQ((unsigned)seen[slots_seen].got, (seen[slots_seen].bytes + 9u) / 10u * 10u);
                if (seen[slots_seen].slot == keep) { CHECK_EQ(seen[slots_seen].crc, crc16(slot_bytes, (unsigned)at)); }
                if (slots_seen < (int)BB_SLOTS) { slots_seen++; }
            }
        }
    }
    return frames;
}

/* A run from tick 1000 to 2999, Running from 1100, with a sweep at 1700; stopped at 3000. */
static void test_a_run(void)
{
    bb_init();
    CHECK(!bb_recording()); CHECK(!bb_fetching());
    CHECK(bb_fetch(BB_FETCH_ALL));                      /* nothing yet: six empty slots */
    CHECK_EQ(fetch_all(99), 12); CHECK_EQ(slots_seen, 6); CHECK_EQ(seen[0].count, 0); CHECK_EQ(seen[5].last, 1);

    for (uint32_t t = 1000; t < 1500; t++) { tick_of(t, true, t >= 1100, 0, 0); }
    CHECK(bb_recording());
    CHECK(!bb_fetch(BB_FETCH_ALL)); CHECK(!bb_fetch(0)); CHECK(!bb_fetching());  /* in a run: never */
    CHECK_EQ(bb_fetch_take(got, sizeof got), 0);
    for (uint32_t t = 1500; t < 3000; t++) { tick_of(t, true, t >= 1100, t == 1700 ? BB_KIND_TURN : 0, 1); }
    tick_of(3000, false, false, 0, 0);
    CHECK(bb_recording()); CHECK(!bb_fetch(BB_FETCH_ALL));                        /* the half second after it too */
    for (uint32_t t = 3001; t < 3400; t++) { tick_of(t, false, false, 0, 0); }
    CHECK(!bb_recording());

    /* the end: the last 216 ticks of the run and the 100 after it, oldest first */
    CHECK(bb_fetch(BB_FETCH_ALL)); CHECK(bb_fetching());
    fetch_all(BB_END);
    CHECK(!bb_fetching());
    CHECK_EQ(slots_seen, 6);
    CHECK_EQ(seen[0].slot, BB_END); CHECK_EQ(seen[0].kind, BB_KIND_END); CHECK_EQ(seen[0].count, BB_END_TICKS); CHECK_EQ(seen[0].last_tick, 3099);
    CHECK_EQ(seen[0].reason, 7); CHECK_EQ(seen[0].run, 1); CHECK_EQ(seen[0].tv, 2); CHECK_EQ(seen[0].dv, 3); CHECK_EQ(seen[0].last, 0);
    for (unsigned k = 0; k < BB_END_TICKS; k++) { check_record(&slot_bytes[k * BB_RECORD], 2784u + k, k < 216u); }
    /* the sweep: 60 ticks up to the one that set it off, and 170 after (3.3.0: the start has no slot of its own any more) */
    CHECK(bb_fetch(1)); fetch_all(1); CHECK_EQ(slots_seen, 1); CHECK_EQ(seen[0].last, 1);
    CHECK_EQ(seen[0].kind, BB_KIND_TURN); CHECK_EQ(seen[0].sub, 1); CHECK_EQ(seen[0].count, BB_EVENT_TICKS); CHECK_EQ(seen[0].trigger, 59); CHECK_EQ(seen[0].last_tick, 1870);
    for (unsigned k = 0; k < BB_EVENT_TICKS; k++) { check_record(&slot_bytes[k * BB_RECORD], 1641u + k, true); }
    /* the others are empty; no such slot; enough */
    CHECK(bb_fetch(5)); fetch_all(5); CHECK_EQ(seen[0].count, 0); CHECK_EQ(seen[0].kind, 0);
    CHECK(!bb_fetch(6)); CHECK(!bb_fetching());
    CHECK(bb_fetch(BB_FETCH_ALL)); CHECK(bb_fetch_take(got, 3 * BB_FRAME_SIZE) == 3 * BB_FRAME_SIZE); CHECK(bb_fetching());
    CHECK(bb_fetch(BB_FETCH_STOP)); CHECK(!bb_fetching()); CHECK_EQ(bb_fetch_take(got, sizeof got), 0);
    CHECK_EQ(bb_fetch_take(got, BB_FRAME_SIZE - 1u), 0);  /* never part of a frame */

    /* the next run begins afresh, and ends a fetch that was under way */
    CHECK(bb_fetch(BB_FETCH_ALL));
    tick_of(5000, true, false, 0, 0);
    CHECK(!bb_fetching());
    for (uint32_t t = 5001; t < 5050; t++) { tick_of(t, true, false, 0, 0); }
    for (uint32_t t = 5050; t < 5200; t++) { tick_of(t, false, false, 0, 0); }
    CHECK(bb_fetch(BB_FETCH_ALL)); fetch_all(BB_END);
    CHECK_EQ(seen[0].count, 150); CHECK_EQ(seen[0].run, 2); CHECK_EQ(seen[0].last_tick, 5149);   /* a short run: all of it, and its tail */
    for (unsigned k = 0; k < 150u; k++) { check_record(&slot_bytes[k * BB_RECORD], 5000u + k, false); }
    CHECK_EQ(seen[1].count, 0); CHECK_EQ(seen[1].kind, 0);          /* the sweep of the run before is gone */
}

/* Which moments are kept: one of each kind and variant; then the oldest of the kind that has most gives way. */
static void test_moments(void)
{
    uint32_t t = 1000;
    bb_init();
    #define RUN(n, moment, sub) do { tick_of(t++, true, true, moment, sub); for (int k_ = 1; k_ < (n); k_++) { tick_of(t++, true, true, 0, 0); } } while (0)
    RUN(400, 0, 0);
    RUN(400, BB_KIND_TURN, 0);       /* slot 1 */
    RUN(400, BB_KIND_TURN, 1);       /* 2 */
    RUN(400, BB_KIND_DRIVE, 2);      /* 3 */
    RUN(400, BB_KIND_CATCH, 0);      /* 4 */
    RUN(100, BB_KIND_BUMP, 2);       /* 5, and it is still being written ... */
    RUN(300, BB_KIND_TURN, 2);       /* ... so this one, 100 ticks later, is not kept: one moment at a time */
    RUN(400, BB_KIND_TURN, 1);       /* the same kind and variant again: takes its own slot, 2 */
    RUN(400, BB_KIND_TURN, 3);       /* a new one, no slot free: the turns have most, their oldest is slot 1 */
    for (int k = 0; k < 150; k++) { tick_of(t++, false, false, 0, 0); }
    CHECK(bb_fetch(BB_FETCH_ALL)); fetch_all(99);
    CHECK_EQ(seen[1].kind, BB_KIND_TURN); CHECK_EQ(seen[1].sub, 3);
    CHECK_EQ(seen[2].kind, BB_KIND_TURN); CHECK_EQ(seen[2].sub, 1);
    CHECK_EQ(seen[3].kind, BB_KIND_DRIVE); CHECK_EQ(seen[3].sub, 2);
    CHECK_EQ(seen[4].kind, BB_KIND_CATCH);
    CHECK_EQ(seen[5].kind, BB_KIND_BUMP); CHECK_EQ(seen[5].count, BB_EVENT_TICKS);
    for (int i = 1; i < 6; i++) { CHECK_EQ(seen[i].count, BB_EVENT_TICKS); CHECK_EQ(seen[i].trigger, BB_PRE_TICKS - 1u); }
    /* 3.3.0: a fast drive, an arc, a stop from speed and a push go first: they take the oldest of the others' slots, and none of the others takes theirs */
    bb_init(); t = 40000;
    RUN(400, BB_KIND_TURN, 0); RUN(400, BB_KIND_TURN, 1); RUN(400, BB_KIND_DRIVE, 0); RUN(400, BB_KIND_BUMP, 0);
    RUN(100, BB_KIND_CATCH, 0);      /* 5, still being written: ... */
    RUN(400, BB_KIND_FAST, 0);       /* ... cut short, and the oldest of the others, slot 1, is its */
    RUN(400, BB_KIND_ARC, 1);        /* 2 */
    RUN(100, BB_KIND_STOP, 0);       /* 3 */
    RUN(400, BB_KIND_PUSH, 0);       /* 4: a push in a stop is kept from its own tick on */
    RUN(400, BB_KIND_ARC, 0);        /* 5: the catch was the last of the others */
    RUN(400, BB_KIND_TURN, 2);       /* no slot for it */
    RUN(400, BB_KIND_PUSH, 1);       /* all five are of the four kinds: of those that have most (the arcs), the oldest, 2 */
    RUN(400, BB_KIND_FAST, 0);       /* its own again */
    for (int k = 0; k < 150; k++) { tick_of(t++, false, false, 0, 0); }
    #undef RUN
    CHECK(bb_fetch(BB_FETCH_ALL)); fetch_all(99);
    CHECK_EQ(seen[1].kind, BB_KIND_FAST); CHECK_EQ(seen[2].kind, BB_KIND_PUSH); CHECK_EQ(seen[2].sub, 1); CHECK_EQ(seen[3].kind, BB_KIND_STOP);
    CHECK_EQ(seen[3].count, BB_PRE_TICKS + 99u); CHECK_EQ(seen[4].kind, BB_KIND_PUSH); CHECK_EQ(seen[4].count, BB_EVENT_TICKS);
    CHECK_EQ(seen[5].kind, BB_KIND_ARC); CHECK_EQ(seen[5].sub, 0);
    /* a moment in the first ticks of a run has less before it */
    bb_init(); t = 9000;
    for (int k = 0; k < 30; k++) { tick_of(t++, true, false, 0, 0); }
    tick_of(t++, true, false, BB_KIND_TURN, 0);
    for (int k = 0; k < 400; k++) { tick_of(t++, true, true, 0, 0); }
    for (int k = 0; k < 150; k++) { tick_of(t++, false, false, 0, 0); }
    CHECK(bb_fetch(1)); fetch_all(1);
    CHECK_EQ(seen[0].kind, BB_KIND_TURN); CHECK_EQ(seen[0].trigger, 30); CHECK_EQ(seen[0].count, BB_EVENT_TICKS); CHECK_EQ(seen[0].last_tick, 9000u + 229u);
    for (unsigned k = 0; k < BB_EVENT_TICKS; k++) { check_record(&slot_bytes[k * BB_RECORD], 9000u + k, k > 30u); }
    /* 3.3.0: the start has no slot of its own, so its catch is kept as any; a later one takes the same slot */
    bb_init(); t = 20000;
    CHECK(!bb_waits());                                   /* nothing has run since power-on */
    for (int k = 0; k < 90; k++) { tick_of(t++, true, false, 0, 0); }
    tick_of(t++, true, false, BB_KIND_CATCH, 0);
    for (int k = 0; k < 200; k++) { tick_of(t++, true, true, 0, 0); }
    tick_of(t++, true, true, BB_KIND_CATCH, 0);           /* tick 291 */
    for (int k = 0; k < 400; k++) { tick_of(t++, true, true, 0, 0); }
    CHECK(!bb_waits());                                   /* a run is on */
    for (int k = 0; k < 150; k++) { tick_of(t++, false, false, 0, 0); }
    CHECK(bb_fetch(BB_FETCH_ALL)); fetch_all(99);
    CHECK_EQ(seen[1].kind, BB_KIND_CATCH); CHECK_EQ(seen[1].last_tick, 20000u + 291u + 170u); CHECK_EQ(seen[2].kind, 0);
    /* 2.4.0: the box waits, flag 8192, until an app says that it holds it; fetching alone does not say so, and a new run begins a new one */
    CHECK(bb_waits());
    CHECK(bb_fetch(BB_FETCH_HAVE)); CHECK(!bb_waits());
    CHECK(bb_fetch(1)); fetch_all(1); CHECK_EQ(seen[0].kind, BB_KIND_CATCH); /* still there, and still to be had */
    tick_of(t++, true, false, 0, 0); CHECK(!bb_waits()); CHECK(!bb_fetch(BB_FETCH_HAVE));
    for (int k = 0; k < 150; k++) { tick_of(t++, false, false, 0, 0); }
    CHECK(bb_waits());
}

int main(void)
{
    test_a_run();
    test_moments();
    return t_done("blackbox");
}
