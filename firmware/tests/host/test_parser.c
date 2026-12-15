/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H5 (08-acceptance), SF-15, PR-3 to PR-8: every valid frame; every
 * truncation, every single-byte change and every inserted byte, each followed
 * by a valid frame; the time limit; 10^7 random bytes (run under the address
 * and undefined-behaviour sanitizers in CI).
 */
#include <string.h>

#include "proto_parser.h"
#include "t.h"

typedef struct { uint8_t len; uint8_t b[PP_MAX_FRAME]; } raw_t;

/* What the app sends today (its 1.x interface), then the frames new in version 2. */
static const raw_t FRAMES[] = {
    {5, {0x79, 0x62, 0x02, 0x0A, 0x0D}},                   /* 0 stop */
    {5, {0x79, 0x62, 0x01, 0x0A, 0x0D}},                   /* 1 start */
    {6, {0x79, 0x64, 0xFF, 0xFF, 0x0A, 0x0D}},             /* 2 released stick */
    {6, {0x79, 0x64, 0xFF, 0x0F, 0x0A, 0x0D}},             /* 3 forward */
    {5, {0x79, 0x76, 0xC1, 0x0A, 0x0D}},                   /* 4 calibrate */
    {8, {0x79, 0x78, 0x10, 0x03, 0x84, 0x08, 0x0A, 0x0D}}, /* 5 turn left 90 */
    {18, {0xAA, 0xAF, 3, 1, 2, 1, 2, '7', '0', '0', '3', '3', '3', '5', '1', '3', 0x0A, 0x0D}}, /* 6 page: 700 3 33 5 13 */
    {5, {0x79, 0x62, 0x08, 0x0A, 0x0D}},                   /* next page */
    {6, {0x79, 0x64, 0x5A, 0x00, 0x0A, 0x0D}},             /* back */
    {6, {0x79, 0x64, 0xB4, 0x00, 0x0A, 0x0D}},             /* spin left */
    {6, {0x79, 0x64, 0x01, 0x00, 0x0A, 0x0D}},             /* spin right */
    {6, {0x79, 0x64, 0xDF, 0x00, 0x0A, 0x0D}},
    {6, {0x79, 0x64, 0xFF, 0x3B, 0x0A, 0x0D}},
    {6, {0x79, 0x64, 0x86, 0x00, 0x0A, 0x0D}},
    {6, {0x79, 0x64, 0x2B, 0x00, 0x0A, 0x0D}},
    {5, {0x79, 0x76, 0xC2, 0x0A, 0x0D}},                   /* factory zeros */
    {18, {0xAA, 0xAF, 2, 1, 1, 4, 1, '3', '2', '9', '3', '1', '4', '0', '0', '3', 0x0A, 0x0D}},           /* 32 9 3 1400 3 */
    {20, {0xAA, 0xAF, 2, 3, 2, 2, 2, '4', '0', '3', '9', '0', '6', '4', '2', '5', '3', '0', 0x0A, 0x0D}}, /* 40 390 64 25 30 */
    {8, {0x79, 0x78, 0x10, 0xFC, 0x7C, 0x39, 0x0A, 0x0D}}, /* turn right 90 */
    {8, {0x79, 0x78, 0x10, 0x0E, 0x10, 0x04, 0x0A, 0x0D}}, /* turn left 360 */
    {8, {0x79, 0x78, 0x11, 0x00, 0x00, 0xC9, 0x0A, 0x0D}}, /* end the turn */
    {8, {0x79, 0x78, 0x20, 0x00, 0x00, 0x43, 0x0A, 0x0D}},
    {8, {0x79, 0x78, 0x22, 0x01, 0x2C, 0x44, 0x0A, 0x0D}}, /* roll zero 3.00 */
    {8, {0x79, 0x78, 0x23, 0x00, 0x64, 0xC5, 0x0A, 0x0D}},
    {8, {0x79, 0x78, 0x30, 0x53, 0x56, 0x77, 0x0A, 0x0D}}, /* save */
    {8, {0x79, 0x78, 0x50, 0x55, 0x50, 0xDE, 0x0A, 0x0D}}, /* update bootloader */
    {34, {0xAA, 0xAF, 5, 5, 5, 5, 5, '9', '9', '9', '9', '9', '1', '2', '3', '4', '5', '0', '0', '0', '0', '0',
          '5', '4', '3', '2', '1', '9', '9', '9', '9', '8', 0x0A, 0x0D}}, /* the longest frame */
    {9, {0xAA, 0xAF, 0, 0, 0, 0, 0, 0x0A, 0x0D}},          /* a settings frame that changes nothing */
};
#define N_FRAMES ((int)(sizeof FRAMES / sizeof FRAMES[0]))
#define N_FOLLOW 7 /* the first seven follow every damaged frame */
#define STOP 0

static pp_t pp;
static uint32_t now;
static pp_frame_t last;      /* the newest frame out */
static int n_out;            /* frames out since reset() */
static int last_at;          /* index (within the last feed) of the byte that completed it */

static void reset(void)
{
    pp_init(&pp);
    n_out = 0;
    last_at = -1;
}

static void feed(const uint8_t *b, int n)
{
    last_at = -1;
    for (int i = 0; i < n; i++) {
        pp_push(&pp, b[i], now);
        while (pp_next(&pp, now, &last)) {
            n_out++;
            last_at = i;
        }
        CHECK(pp.len < PP_MAX_FRAME); /* PR-5: stored bytes are always an unfinished frame */
    }
}

static pp_frame_t decoded(const raw_t *f)
{
    pp_t one;
    pp_frame_t out;
    pp_init(&one);
    for (int i = 0; i < f->len; i++) { pp_push(&one, f->b[i], 0); }
    memset(&out, 0, sizeof out);
    CHECK(pp_next(&one, 0, &out));
    CHECK(!pp_next(&one, 0, &out) && one.len == 0 && one.link_errors == 0);
    return out;
}

static void test_valid_frames(void)
{
    pp_frame_t f;
    for (int i = 0; i < N_FRAMES; i++) { (void)decoded(&FRAMES[i]); }

    f = decoded(&FRAMES[0]); CHECK(f.kind == PP_FRAME_KEY && f.key == 2);
    f = decoded(&FRAMES[2]); CHECK(f.kind == PP_FRAME_JOYSTICK && f.angle == 510);
    f = decoded(&FRAMES[3]); CHECK(f.kind == PP_FRAME_JOYSTICK && f.angle == 270);
    f = decoded(&FRAMES[4]); CHECK(f.kind == PP_FRAME_SHORT && f.value == 0xC1);
    f = decoded(&FRAMES[5]); CHECK(f.kind == PP_FRAME_COMMAND && f.command == 0x10 && f.argument == 900);
    f = decoded(&FRAMES[18]); CHECK(f.command == 0x10 && f.argument == -900);
    f = decoded(&FRAMES[19]); CHECK(f.argument == 3600);
    f = decoded(&FRAMES[24]); CHECK(f.command == 0x30 && f.argument == 0x5356);
    f = decoded(&FRAMES[6]);
    CHECK(f.kind == PP_FRAME_SETTINGS && f.values[0] == 700 && f.values[1] == 3 && f.values[2] == 33 && f.values[3] == 5 && f.values[4] == 13);
    CHECK(f.present[0] && f.present[1] && f.present[2] && f.present[3] && f.present[4]);
    f = decoded(&FRAMES[17]); CHECK(f.values[0] == 40 && f.values[1] == 390 && f.values[2] == 64 && f.values[3] == 25 && f.values[4] == 30);
    f = decoded(&FRAMES[26]); CHECK(f.values[0] == 99999 && f.values[1] == 12345 && f.values[2] == 0 && f.values[3] == 54321 && f.values[4] == 99998);
    f = decoded(&FRAMES[27]); CHECK(!f.present[0] && !f.present[4] && f.values[2] == 0);

    /* frames back to back, and the six FF the app sends on connecting (PR-7): no link error */
    reset();
    feed((const uint8_t[]){0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}, 6);
    for (int i = 0; i < N_FRAMES; i++) { feed(FRAMES[i].b, FRAMES[i].len); }
    CHECK_EQ(n_out, N_FRAMES); CHECK_EQ(pp.valid_frames, N_FRAMES); CHECK_EQ(pp.link_errors, 0);
    CHECK(pp_take_raw_stop(&pp)); CHECK(!pp_take_raw_stop(&pp));
}

static long n_streams, n_swallowed;

/*
 * `damaged` (a broken or changed frame) is followed by a good frame. The good
 * frame must come out at its last byte. The one exception a parser cannot
 * avoid: the damaged bytes together with the start of the good frame are
 * themselves a complete valid frame. Then that frame comes out instead, the
 * parser is not stuck, and the good frame sent once more is understood. The
 * stop key is immune to this as well: its bytes always stop.
 */
static void followed_by_good(const uint8_t *damaged, int n)
{
    for (int k = 0; k < N_FOLLOW; k++) {
        const raw_t *good = &FRAMES[k];
        pp_frame_t want = decoded(good);
        int before;
        reset();
        feed(damaged, n);
        (void)pp_take_raw_stop(&pp);
        before = n_out;
        feed(good->b, good->len);
        n_streams++;
        if (k == STOP) { CHECK(pp_take_raw_stop(&pp)); }
        if (last_at == good->len - 1 && memcmp(&last, &want, sizeof want) == 0) { continue; }
        n_swallowed++;
        CHECK(n_out > before); /* some valid frame did end inside the good one: nothing is stuck */
        feed(good->b, good->len);
        CHECK(last_at == good->len - 1 && memcmp(&last, &want, sizeof want) == 0);
    }
}

static void test_damaged_frames(void)
{
    uint8_t m[PP_MAX_FRAME + 1];
    for (int i = 0; i < N_FRAMES; i++) {
        const raw_t *f = &FRAMES[i];
        for (int cut = 1; cut < f->len; cut++) { followed_by_good(f->b, cut); } /* every truncation */
        for (int pos = 0; pos < f->len; pos++) {                                  /* every single-byte change */
            memcpy(m, f->b, f->len);
            for (int v = 1; v < 256; v++) {
                m[pos] = (uint8_t)(f->b[pos] ^ v);
                followed_by_good(m, f->len);
            }
        }
        for (int pos = 0; pos <= f->len; pos++) {                                 /* every inserted byte */
            memcpy(m, f->b, (size_t)pos);
            memcpy(m + pos + 1, f->b + pos, (size_t)(f->len - pos));
            for (int v = 0; v < 256; v++) {
                m[pos] = (uint8_t)v;
                followed_by_good(m, f->len + 1);
            }
        }
    }
    printf("  damaged frame, then a good one: %ld streams; in %ld the damage and the start of the good frame\n"
           "  formed another valid frame (unavoidable); every one recovered at the next frame, every stop stopped\n",
           n_streams, n_swallowed);
    CHECK(n_swallowed * 1000 < n_streams); /* rare */
}

static void test_broken_counts(void)
{
    /* PR-3: each kind of damage is dropped whole and counted */
    static const raw_t BAD[] = {
        {5, {0x79, 0x63, 0x02, 0x0A, 0x0D}},                   /* wrong second byte */
        {5, {0x79, 0x62, 0x02, 0x0D, 0x0A}},                   /* wrong trailer */
        {8, {0x79, 0x78, 0x10, 0x03, 0x84, 0x09, 0x0A, 0x0D}}, /* wrong check */
        {9, {0xAA, 0xAF, 6, 0, 0, 0, 0, 0x0A, 0x0D}},          /* a length above 5 */
        {10, {0xAA, 0xAF, 1, 0, 0, 0, 0, 'x', 0x0A, 0x0D}},    /* not a digit */
        {10, {0xAA, 0xAF, 2, 0, 0, 0, 0, '7', 0x0A, 0x0D}},    /* digits do not match the lengths */
    };
    for (unsigned i = 0; i < sizeof BAD / sizeof BAD[0]; i++) {
        reset();
        feed(BAD[i].b, BAD[i].len);
        CHECK_EQ(n_out, 0); CHECK(pp.link_errors >= 1); CHECK(!pp_take_raw_stop(&pp));
        CHECK_EQ(pp_take_settings_refused(&pp), BAD[i].b[0] == 0xAA); /* PR-11: flag 128 */
        feed(FRAMES[1].b, FRAMES[1].len);
        CHECK(n_out == 1 && last.kind == PP_FRAME_KEY && last.key == 1);
    }
}

/* A settings frame of 34 bytes, the longest there is. */
static void longest_settings(uint8_t m[PP_MAX_FRAME])
{
    memset(m, '1', PP_MAX_FRAME);
    m[0] = 0xAA; m[1] = 0xAF;
    for (int i = 2; i < 7; i++) { m[i] = 5; }
    m[PP_MAX_FRAME - 2] = 0x0A; m[PP_MAX_FRAME - 1] = 0x0D;
}

/* Feeds the frame with the given gap before byte i; returns how many frames came out. */
static int feed_paced(const uint8_t *m, int len, uint32_t (*gap)(int i))
{
    reset(); now = 1000;
    for (int i = 0; i < len; i++) {
        if (i) { now += gap(i); }
        feed(&m[i], 1);
        while (pp_next(&pp, now, &last)) { n_out++; }
    }
    return n_out;
}

static uint32_t gap_31ms(int i) { return (uint32_t)(i * 31 / 5 - (i - 1) * 31 / 5); }
static uint32_t gap_total_300(int i) { return i <= 3 ? 10u : 9u; }
static uint32_t gap_total_301(int i) { return i <= 4 ? 10u : 9u; }

static void test_time_limit(void)
{
    pp_frame_t f;
    uint8_t longest[PP_MAX_FRAME];
    longest_settings(longest);

    /* PR-4 (Q13): 0.2 s between two bytes at most */
    CHECK_EQ(PP_GAP_TICKS, 40); CHECK_EQ(PP_FRAME_TICKS, 300);
    reset(); now = 1000;
    feed(FRAMES[1].b, 3);
    now = 1000 + PP_GAP_TICKS; CHECK(!pp_next(&pp, now, &f)); CHECK_EQ(pp.len, 3);
    feed(FRAMES[1].b + 3, 2); CHECK_EQ(n_out, 1);             /* a gap of 0.200 s: in time */
    feed(FRAMES[1].b, 3);
    now += PP_GAP_TICKS + 1; CHECK(!pp_next(&pp, now, &f));   /* 0.205 s: dropped */
    CHECK_EQ(pp.len, 0); CHECK_EQ(pp.link_errors, 1);
    feed(FRAMES[1].b + 3, 2); CHECK_EQ(n_out, 1);             /* its tail alone is nothing */
    feed(FRAMES[0].b, 5); CHECK(n_out == 2 && last.key == 2); /* and the next frame is understood */

    /* a caller that did not ask in between still does not get a late frame */
    reset(); pp_push(&pp, 0x79, now); pp_push(&pp, 0x62, now); now += PP_GAP_TICKS + 1;
    pp_push(&pp, 0x01, now); pp_push(&pp, 0x0A, now); pp_push(&pp, 0x0D, now);
    CHECK(!pp_next(&pp, now, &f));

    /* the longest frame at Windows' 31 ms a byte is understood (H5) */
    CHECK_EQ(feed_paced(longest, PP_MAX_FRAME, gap_31ms), 1);
    CHECK_EQ(last.kind, PP_FRAME_SETTINGS);
    CHECK_EQ(last.values[4], 11111);

    /* ... and 1.5 s from its first byte at most, however small the gaps */
    CHECK_EQ(feed_paced(longest, PP_MAX_FRAME, gap_total_300), 1);
    CHECK_EQ(feed_paced(longest, PP_MAX_FRAME, gap_total_301), 0);
    CHECK(pp.link_errors >= 1);
    CHECK(pp_take_settings_refused(&pp));

    /* the stop key stops even inside a frame that never ends and across any pause */
    reset(); feed((const uint8_t[]){0xAA, 0xAF, 5, 5, 5, 5, 5, '1', '2'}, 9);
    for (int i = 0; i < 5; i++) { now += 500; feed(&FRAMES[STOP].b[i], 1); }
    CHECK(pp_take_raw_stop(&pp));
    /* its bytes with anything between them do not */
    reset(); feed((const uint8_t[]){0x79, 0x62, 0x02, 0x00, 0x0A, 0x0D, 0x79, 0x62, 0x79, 0x02, 0x0A, 0x0D}, 12);
    CHECK(!pp_take_raw_stop(&pp));
    reset(); feed((const uint8_t[]){0x79, 0x79, 0x62, 0x02, 0x0A, 0x0D}, 6); CHECK(pp_take_raw_stop(&pp));
}

static uint32_t rng_state = 0x2545F491u;
static uint32_t rng(void)
{
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 17;
    rng_state ^= rng_state << 5;
    return rng_state;
}

static long fuzz_frames;

static void fuzz_push(uint8_t byte)
{
    pp_frame_t f;
    pp_push(&pp, byte, now);
    while (pp_next(&pp, now, &f)) {
        fuzz_frames++;
        if (f.kind < PP_FRAME_KEY || f.kind > PP_FRAME_SETTINGS || f.angle > 510u || f.values[0] > 99999u || f.values[4] > 99999u) { t_failed++; }
    }
    if (pp.len >= PP_MAX_FRAME) { t_failed++; }
}

static void test_random(void)
{
    /*
     * H5: 10^7 random bytes. Half of them come from the bytes frames are made of, and now and then a whole good
     * frame is put in, so that every state is reached and left again many times.
     */
    static const uint8_t LIKELY[] = {0x79, 0x62, 0x64, 0x76, 0x78, 0xAA, 0xAF, 0x0A, 0x0D, 0, 1, 2, 3, 4, 5, '0', '5', '9', 0x02, 0xFF};
    long good = 0;
    reset(); now = 0;
    for (long i = 0; i < 10000000L; i++) {
        uint32_t r = rng();
        if ((r & 0xF0u) == 0u) { now += (r >> 24); } /* now and then time passes, up to 1.3 s */
        if ((r & 0x3F00u) == 0u) {
            const raw_t *f = &FRAMES[(r >> 16) % (unsigned)N_FRAMES];
            for (int k = 0; k < f->len; k++) { fuzz_push(f->b[k]); }
            good++;
        }
        fuzz_push((r & 1u) ? LIKELY[(r >> 8) % sizeof LIKELY] : (uint8_t)(r >> 16));
    }
    t_checks++;
    printf("  10^7 random bytes with %ld good frames among them: %ld frames out, %lu link errors, no fault\n", good, fuzz_frames,
           (unsigned long)pp.link_errors);
    CHECK(fuzz_frames * 10 > good * 9); /* nearly every good frame comes out although it stands in noise */
    CHECK_EQ(pp.valid_frames, fuzz_frames);
}

int main(void)
{
    test_valid_frames();
    test_damaged_frames();
    test_broken_counts();
    test_time_limit();
    test_random();
    return t_done("parser");
}
