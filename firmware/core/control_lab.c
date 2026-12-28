/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The lab (3.1.0, F20; command 67). CT-41.
 *
 * The owner's order after flight 7: "a run in which it goes through the settings by itself, each at least twice and mixed, standing, turning and
 * driving; it measures its own shake, sway and rolling, and keeps the best", and "small known pushes on every axis, so that the next model is
 * fitted to the real robot". The simulation said 1.1 seconds in 100 would shake where 5 flew: so the robot decides, in flight.
 *
 * One order (67 00 01) and the robot does the rest, standing where it is: for each set of the standing wheel's hold (control.c, HOLDS), in an order
 * that is its own mirror, so that a battery that sinks and wheels that warm count against no set: a second to settle, four seconds of standing, a
 * quarter turn and 21 cm of driving (to the left and then forward in one slot, back and then to the right in the next: every set has both, and every
 * second slot ends where the lab began, facing as it began). It counts what the owner saw (how often the drive's command flips, as jagged.py counts it in a flown run; how fast
 * the body tips front to back and sideways; how far the standing wheel rolls; how far it goes in a turn; how long the moves take), tells each
 * slot's figures (notes 15 to 18), and at the end chooses the set with the least score and keeps it until it is switched off (note 19). Then, under
 * that set, twelve small pushes of its own, two sizes each way on each axis, a note for each (20): on the drive's command, on A - B and on A + B,
 * beside what the law asks for in those ticks. Every stop holds throughout; a direction, "come home", a lost link or 67 00 00 end it, and then the
 * set it had before the lab is the set again.
 *
 * The random orders (67 00 04, and after the pushes in 67 00 02; the chief of staff's advice, as the data set of a small wheeled balancer was made:
 * "random small orders for lean, speed and turn, each held 0.2 to 2 s, for 5 s, then 5 s of calm to settle and to score"). Six rounds of ten seconds:
 * the lean alone, the speed alone, the turn alone, then all three together three times. An order is a target of the law itself, not a push beside it:
 * so many degrees of lean sideways, so many counts a tick of speed, so many degrees a second of turn; each is told as it begins (note 23), and each
 * calm is scored as a slot's stand is (notes 15 to 17, slot 20 and up). The sizes are drawn by a generator that begins the same in every lab: a run
 * can be flown again with the same orders.
 */
#include "control_parts.h"

#include <string.h>

#define SETTLES        200      /* ticks it must stand idle before a slot's stand is measured ... */
#define SETTLE_MOST    800      /* ... and before an order is given, at most: then the slot goes on as it is */
#define STANDS         800      /* ticks of standing measured: 4 s */
#define MOVE_MOST      1400     /* ticks a turn or a short drive may take: 7 s */
#define MOVE_LEAST     40       /* ticks before an order's own flag is looked at */
#define QUARTER        900      /* tenths of a degree */
#define SHORT_GO       4        /* quarter turns of the drive wheel: 21 cm */
#define FLIP_PWM       300.0f   /* a flip: the drive's command, the mean of 40 ms, has changed by more than this from the 40 ms before ... */
#define FLIP_TICKS     8        /* ... the other way than the last such change (as jagged.py reads a flown run's 25 rows a second) */
#define LAB_MOST       60000u   /* ticks: 300 s, and the sets are over: it chooses among those it has measured, if it has measured each */
#define MM_A_COUNT     0.06652f
/* the score: the less the better */
#define W_FLIPS        1.0f     /* for each flip a second while it stands */
#define W_RATE         0.5f     /* for each deg/s of the body's rate front to back */
#define W_SWAY         0.3f     /* for each deg/s sideways */
#define W_ROCKS        0.2f     /* for each mm a second the standing wheel rolls */
#define W_WAY          0.1f     /* for each mm the wheel goes in the quarter turn */
#define W_TIME         0.4f     /* for each second the turn and the short drive take */

static const uint8_t ORDER[] = {0, 3, 5, 1, 4, 6, 2, 2, 6, 4, 1, 5, 3, 0}; /* 3.1.1: seven sets */
#define SLOTS ((uint8_t)(sizeof ORDER / sizeof ORDER[0]))

/* The pushes: the axis (1 front to back, PWM; 2 sideways, units/s2 of A - B; 3 about the vertical, units/s2 of A + B), the size, the ticks. */
typedef struct { uint8_t axis; int16_t size; uint8_t ticks; } push_t;
static const push_t PUSHES[] = {
    {1, 700, 16}, {2, 500, 12}, {3, 400, 20}, {1, -700, 16}, {2, -500, 12}, {3, -400, 20},
    {1, 1200, 16}, {2, 900, 12}, {3, 800, 20}, {1, -1200, 16}, {2, -900, 12}, {3, -800, 20},
};
#define N_PUSHES ((uint8_t)(sizeof PUSHES / sizeof PUSHES[0]))
#define PUSH_RESTS     240      /* ticks between two pushes: 1.2 s */

#define ORDER_TICKS    1000     /* 5 s of orders ... */
#define CALM_TICKS     1000     /* ... and 5 s of calm, of which the last CALM_SCORED are scored */
#define CALM_SCORED    800
#define ORDER_LEAST    40       /* ticks an order is held: 0.2 s ... */
#define ORDER_MOST     400      /* ... to 2 s */
#define ORDER_LEAN     0.5f     /* deg, either way */
#define ORDER_SPEED    5.0f     /* counts a tick: 7 cm/s */
#define ORDER_TURN     25.0f    /* deg/s */
static const uint8_t ROUNDS[] = {1u, 2u, 4u, 7u, 7u, 7u}; /* which orders a round has: 1 the lean, 2 the speed, 4 the turn */
#define N_ROUNDS ((uint8_t)(sizeof ROUNDS / sizeof ROUNDS[0]))

enum { OFF = 0, SETTLE, STAND, TURN, GO, SCORE, CHOOSE, PUSH_WAITS, PUSHING, ORDERS, CALM };

static struct {
    uint8_t state, program, slot, push;
    uint16_t ticks, idle;
    uint32_t all;
    bool asked, seen;
    /* this slot */
    float flips, rate, sway, rocks;
    float way, place, low, high;
    uint16_t moved;
    /* the drive's command: the sum of this 40 ms, the mean of the 40 ms before, and which way it last jumped */
    float sum, mean, jumped;
    uint8_t at, before;         /* (before: the set it had when the lab began) */
    /* every set */
    float score[HOLD_SETS];
    uint8_t rounds[HOLD_SETS];
    struct { uint8_t what; int16_t a, b; } notes[8];
    uint8_t n_notes, first, gap;  /* (gap: ticks since it last told one: the link takes a note every 40 ms from here) */
    uint8_t pushes_left;
    const push_t *now;
    /* the random orders */
    uint8_t round;
    uint32_t seed;
    float order[3];
    uint16_t order_ticks[3];
} lab;

static const float ORDER_SIZE[3] = {ORDER_LEAN, ORDER_SPEED, ORDER_TURN}, ORDER_TOLD[3] = {100.0f, 10.0f, 10.0f};

static uint32_t drawn(void) { lab.seed = lab.seed * 1664525u + 1013904223u; return lab.seed >> 8; }

float lab_order(uint8_t what) { return lab.state == ORDERS && what >= 1u && what <= 3u ? lab.order[what - 1u] : 0.0f; }

static int16_t rounded(float x) { return (int16_t)fw_round(clampf(x, 32000.0f)); }

#define NOTE_GAP 8u   /* ticks between two of its notes: a note that finds the link's queue full waits in one place, and the next one would take it */

static void tell(uint8_t what, float a, float b)
{
    if (lab.n_notes >= 8u) { return; }
    const uint8_t i = (uint8_t)((lab.first + lab.n_notes) & 7u);
    lab.notes[i].what = what;
    lab.notes[i].a = rounded(a);
    lab.notes[i].b = rounded(b);
    lab.n_notes++;
}

bool lab_note(uint8_t *what, int16_t *a, int16_t *b)
{
    if (lab.gap < NOTE_GAP) { lab.gap++; return false; }
    if (lab.n_notes == 0u) { return false; }
    lab.gap = 0;
    *what = lab.notes[lab.first].what;
    *a = lab.notes[lab.first].a;
    *b = lab.notes[lab.first].b;
    lab.first = (uint8_t)((lab.first + 1u) & 7u);
    lab.n_notes--;
    return true;
}

void lab_init(void) { memset(&lab, 0, sizeof lab); }

bool lab_on(void) { return lab.state != OFF; }

static void enter(uint8_t state)
{
    lab.state = state;
    lab.ticks = lab.idle = 0;
    lab.asked = lab.seen = false;
}

static void slot_begins(void)
{
    lab.flips = lab.rate = lab.sway = lab.rocks = lab.way = 0.0f;
    lab.moved = 0;
    hold_try(ORDER[lab.slot]);
    tell(NOTE_HOLD, (float)ORDER[lab.slot], 1.0f + (float)lab.slot); /* 3.1.1: which set begins, for the owner's eye: the app says its number */
    enter(SETTLE);
}

bool lab_begin(uint8_t program)
{
    memset(&lab, 0, sizeof lab); /* (and the notes of a lab before, if any are still to be told) */
    lab.program = program;
    lab.before = control_hold();
    lab.seed = 20261228u;
    if (program == LAB_PUSHES) { lab.pushes_left = N_PUSHES; enter(PUSH_WAITS); }
    else if (program == LAB_ORDERS) { enter(CALM); lab.ticks = CALM_TICKS - 200u; }
    else { slot_begins(); }
    return true;
}

void lab_end(void)
{
    if (lab.state == OFF) { return; }
    if (lab.state != PUSH_WAITS && lab.state != PUSHING && lab.state != ORDERS && lab.state != CALM) { /* it ended before it could choose: the set it had before */
        hold_try(lab.before);
        tell(NOTE_LAB_BEST, -1.0f, 0.0f);
    }
    lab.state = OFF;
    lab.now = NULL;
}

void lab_push(float *drive_pwm, float *opposed_acc, float *common_acc)
{
    if (lab.state != PUSHING || lab.now == NULL) { return; }
    if (lab.now->axis == 1u) { *drive_pwm = (float)lab.now->size; }
    else if (lab.now->axis == 2u) { *opposed_acc = (float)lab.now->size; }
    else { *common_acc = (float)lab.now->size; }
}

/* A move of a slot: the order is given once the robot stands idle, and it is over when its own flag has come and gone. */
static bool move(const lab_in_t *in, bool turn, int16_t arg)
{
    lab.ticks++;
    if (!lab.asked) {
        lab.idle = in->idle ? (uint16_t)(lab.idle + 1u) : 0u;
        if (lab.idle >= 20u || lab.ticks > SETTLE_MOST) {
            lab.asked = turn ? control_turn_by(arg) : control_go(arg);
            if (!lab.asked && lab.ticks > SETTLE_MOST) { return true; } /* not taken, and not for 8 s: this move is left out */
            if (lab.asked) { lab.ticks = 0; lab.place = lab.low = lab.high = 0.0f; }
        }
        return false;
    }
    lab.moved++;
    const bool under_way = turn ? in->turning : in->going;
    lab.seen = lab.seen || under_way;
    if (turn) { /* how far the wheel goes to and fro in the turn */
        lab.place += in->wheel;
        lab.low = fminf(lab.low, lab.place);
        lab.high = fmaxf(lab.high, lab.place);
    }
    if ((lab.ticks > MOVE_LEAST && !under_way) || lab.ticks > MOVE_MOST) {
        if (turn) { lab.way += MM_A_COUNT * (lab.high - lab.low); }
        return true;
    }
    return false;
}

void lab_step(const lab_in_t *in)
{
    if (lab.state == OFF) { return; }
    if (!in->may) { lab_end(); return; } /* he drives, or the run is over */
    if (++lab.all > LAB_MOST && lab.state >= SETTLE && lab.state <= SCORE) {
        bool each = true;
        for (uint8_t i = 0; i < HOLD_SETS; i++) { each = each && lab.rounds[i] != 0u; }
        if (!each) { lab_end(); return; }
        lab.program = LAB_SETS; /* no pushes after so long */
        enter(CHOOSE);
    }
    /* the drive's command: a flip is a jump one way after a jump the other way */
    bool flip = false;
    lab.sum += in->drive_cmd;
    if (++lab.at >= FLIP_TICKS) {
        const float mean = lab.sum / (float)FLIP_TICKS, jump = mean - lab.mean;
        lab.mean = mean;
        lab.sum = 0.0f;
        lab.at = 0;
        if (fabsf(jump) > FLIP_PWM) {
            const float way = jump > 0.0f ? 1.0f : -1.0f;
            flip = lab.jumped * way < 0.0f;
            lab.jumped = way;
        }
    }
    switch (lab.state) {
    case SETTLE:
        lab.idle = in->idle ? (uint16_t)(lab.idle + 1u) : 0u;
        if (lab.idle >= SETTLES || ++lab.ticks > SETTLE_MOST) { enter(STAND); }
        break;
    case STAND:
        lab.flips += flip ? 1.0f : 0.0f;
        lab.rate += fabsf(in->pitch_rate);
        lab.sway += fabsf(in->roll_rate);
        lab.rocks += fabsf(in->wheel);
        if (++lab.ticks >= STANDS) { enter((lab.slot & 1u) != 0u ? GO : TURN); } /* the second slot of two undoes the first: back along the same line, then the turn back */
        break;
    case TURN:
        if (move(in, true, (int16_t)((lab.slot & 1u) != 0u ? -QUARTER : QUARTER))) { enter((lab.slot & 1u) != 0u ? SCORE : GO); }
        break;
    case GO:
        if (move(in, false, (int16_t)((lab.slot & 1u) != 0u ? -SHORT_GO : SHORT_GO))) { enter((lab.slot & 1u) != 0u ? TURN : SCORE); }
        break;
    case SCORE: {
        const uint8_t set = ORDER[lab.slot];
        const float seconds = (float)STANDS * DT, flips = lab.flips / seconds, rate = lab.rate / (float)STANDS, sway = lab.sway / (float)STANDS;
        const float rocks = MM_A_COUNT * lab.rocks / seconds, took = (float)lab.moved * DT;
        const float score = W_FLIPS * flips + W_RATE * rate + W_SWAY * sway + W_ROCKS * rocks + W_WAY * lab.way + W_TIME * took;
        lab.score[set] += score;
        lab.rounds[set]++;
        tell(NOTE_LAB, 100.0f * (float)lab.slot + (float)set, 10.0f * score);
        tell(NOTE_LAB_STAND, 10.0f * flips, 10.0f * rate);
        tell(NOTE_LAB_SWAY, 10.0f * sway, 10.0f * rocks);
        tell(NOTE_LAB_MOVES, lab.way, 10.0f * took);
        if (++lab.slot < SLOTS) { slot_begins(); } else { enter(CHOOSE); }
        break;
    }
    case CHOOSE: {
        uint8_t best = 0;
        float least = 1e9f;
        for (uint8_t i = 0; i < HOLD_SETS; i++) {
            if (lab.rounds[i] != 0u && lab.score[i] / (float)lab.rounds[i] < least) { least = lab.score[i] / (float)lab.rounds[i]; best = i; }
        }
        hold_try(best);
        tell(NOTE_LAB_BEST, (float)best, 10.0f * least);
        if (lab.program == LAB_ALL) { lab.pushes_left = N_PUSHES; enter(PUSH_WAITS); } else { lab.state = OFF; }
        break;
    }
    case PUSH_WAITS:
        lab.idle = in->idle ? (uint16_t)(lab.idle + 1u) : 0u;
        if (++lab.ticks >= PUSH_RESTS && (lab.idle >= 60u || lab.ticks > SETTLE_MOST)) {
            lab.now = &PUSHES[N_PUSHES - lab.pushes_left];
            tell(NOTE_PUSH, (float)lab.now->axis, (float)lab.now->size);
            enter(PUSHING);
        }
        break;
    case PUSHING:
        if (++lab.ticks >= lab.now->ticks) {
            lab.now = NULL;
            if (--lab.pushes_left != 0u) { enter(PUSH_WAITS); }
            else if (lab.program == LAB_PUSHES) { enter(CALM); lab.ticks = CALM_TICKS - 400u; } /* two seconds, then the random orders */
            else { lab.state = OFF; } /* (the last push's answer is in the stand that follows) */
        }
        break;
    case ORDERS:
        for (uint8_t i = 0; i < 3u; i++) {
            if ((ROUNDS[lab.round] & (1u << i)) == 0u) { continue; }
            if (lab.order_ticks[i] == 0u) { /* the next order of this kind: its size either way, and how long it is held */
                lab.order[i] = ORDER_SIZE[i] * ((float)(drawn() % 2001u) / 1000.0f - 1.0f);
                lab.order_ticks[i] = (uint16_t)(ORDER_LEAST + drawn() % (ORDER_MOST - ORDER_LEAST + 1u));
                tell(NOTE_ORDER, (float)(i + 1u), ORDER_TOLD[i] * lab.order[i]);
            }
            lab.order_ticks[i]--;
        }
        if (++lab.ticks >= ORDER_TICKS) {
            for (uint8_t i = 0; i < 3u; i++) { lab.order[i] = 0.0f; lab.order_ticks[i] = 0; }
            tell(NOTE_ORDER, 0.0f, 0.0f);
            lab.flips = lab.rate = lab.sway = lab.rocks = 0.0f;
            enter(CALM);
            lab.order_ticks[0] = 1u; /* (marks the calm that is scored) */
        }
        break;
    case CALM:
        if (lab.ticks >= CALM_TICKS - CALM_SCORED) {
            lab.flips += flip ? 1.0f : 0.0f;
            lab.rate += fabsf(in->pitch_rate);
            lab.sway += fabsf(in->roll_rate);
            lab.rocks += fabsf(in->wheel);
        }
        if (++lab.ticks >= CALM_TICKS) {
            if (lab.order_ticks[0] == 1u) { /* (a calm after orders, not the one before the first) */
                const float seconds = (float)CALM_SCORED * DT, flips = lab.flips / seconds, rate = lab.rate / (float)CALM_SCORED, sway = lab.sway / (float)CALM_SCORED;
                const float rocks = MM_A_COUNT * lab.rocks / seconds;
                tell(NOTE_LAB, 100.0f * (float)(20u + lab.round) + (float)control_hold(), 10.0f * (W_FLIPS * flips + W_RATE * rate + W_SWAY * sway + W_ROCKS * rocks));
                tell(NOTE_LAB_STAND, 10.0f * flips, 10.0f * rate);
                tell(NOTE_LAB_SWAY, 10.0f * sway, 10.0f * rocks);
                lab.round++;
            }
            if (lab.round >= N_ROUNDS) { lab.state = OFF; break; }
            lab.order_ticks[0] = lab.order_ticks[1] = lab.order_ticks[2] = 0;
            enter(ORDERS);
        }
        break;
    default:
        lab.state = OFF;
        break;
    }
}
