/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The lab (3.1.0, F20; command 67). CT-41.
 *
 * The owner's order after flight 7: "a run in which it goes through the settings by itself, each at least twice and mixed, standing, turning and
 * driving; it measures its own shake, sway and rolling, and keeps the best", and "small known pushes on every axis, so that the next model is
 * fitted to the real robot". The simulation said 1.1 seconds in 100 would shake where 5 flew: so the robot decides, in flight.
 *
 * 3.2.0 (F23, the owner's order: "THE LAB compares in pairs in one run: new, old, old, new, at least eight pairs, bad ones dropped early, then it tunes
 * the winner's three or four numbers. One slot scatters by 1.9 points, so say how sure the winner is"). CT-42.
 *
 * A slot is what it was: a second to settle, four seconds of standing, a quarter turn and 21 cm of driving (to the left and then forward in the first slot
 * of a pair, back and then to the right in the second: every pair ends where the lab began, facing as it began). It counts what the owner saw (how often
 * the drive's command flips, as jagged.py counts it in a flown run; how fast the body tips front to back and sideways; how far the standing wheel rolls;
 * how far it goes in a turn; how long the moves take) and tells each slot's figures (notes 15 to 18).
 *
 * **The duel (67 00 03)**: eight pairs, each one slot under the old law (set 1, what 3.1.2 stands with) and one under the algorithm (set 2 and, from 3.3.0 on, set 4
 * in turn: as 3.2.0 has it, and the one that always answers; 3.2.0 had set 3, with the hum), the new one first in pairs 1, 4, 5 and 8 and second in the others, so that a battery that sinks, wheels that warm and
 * the two kinds of slot count against neither. After each pair it tells the difference (note 26). A new set is dropped at once when the old law had to
 * take the robot back from it (control.c: ALG_LEAN_MOST, ALG_SHAKE_MOST), and after two pairs or more when it is worse by DROP points in the mean; its
 * pairs go to the other new set. At the end the new set with the larger mean lead wins if that lead is positive, else set 1 stays; the lab keeps the
 * winner until power-off (note 19) and says how sure it is (note 27): the mean lead, and that lead over its own scatter (the pairs' own, and no less than
 * half of what one slot is known to scatter by, 1.9 points, taken twice: 1.35).
 *
 * **The tuning (67 00 01)**, with the algorithm's set in force: for each of its numbers (the answer to lean and tipping front to back; to the wheel's speed
 * and place; to lean and tipping sideways; with set 3 the hum's size) two pairs with the number 15 % larger against the number as it is (as it is, larger,
 * larger, as it is: slots of standing and one quarter turn), kept if that is better by KEEPS points in the mean; if not, the same 15 % smaller. Every
 * number stays within 30 % of the computed one (the owner's bound; control_alg.c holds it) and what is kept stays until power-off (note 28).
 *
 * **One push in a drive (3.3.0, F24; 67 00 02 while the robot drives by distance)**: the next of the six small pushes, one for each order, told as ever
 * (NOTE_PUSH) and kept in the black box tick by tick. The owner's order: "most of the time into speeds above 0.3 m/s ... with small known pushes
 * mixed in". The push is over in 60 to 100 ms and the drive goes on.
 *
 * Every stop holds throughout; a direction, "come home", a lost link or 67 00 00 end it, and then the set and the numbers it had before the trial under
 * way are in force again.
 *
 * The random orders (67 00 04, and after the pushes in 67 00 02; the chief of staff's advice, as the data set of a small wheeled balancer was made:
 * "random small orders for lean, speed and turn, each held 0.2 to 2 s, for 5 s, then 5 s of calm to settle and to score"). Six rounds of ten seconds:
 * the lean alone, the speed alone, the turn alone, then all three together three times. An order is a target of the law itself, not a push beside it:
 * so many degrees of lean sideways, so many counts a tick of speed, so many degrees a second of turn; each is told as it begins (note 23), and each
 * calm is scored as a slot's stand is (notes 15 to 17, slot 20 and up). The sizes are drawn by a generator that begins the same in every lab: a run
 * can be flown again with the same orders.
 */
#include "control_parts.h"

#include "control_alg.h"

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
#define LAB_MOST       68000u   /* ticks: 340 s, and the pairs are over: it decides on those it has (the app waits 360 s for a lab) */
#define MM_A_COUNT     0.06652f
/* the score: the less the better */
#define W_FLIPS        1.0f     /* for each flip a second while it stands */
#define W_RATE         0.5f     /* for each deg/s of the body's rate front to back */
#define W_SWAY         0.3f     /* for each deg/s sideways */
#define W_ROCKS        0.2f     /* for each mm a second the standing wheel rolls */
#define W_WAY          0.1f     /* for each mm the wheel goes in the quarter turn */
#define W_TIME         0.4f     /* for each second the turn and the short drive take */

#define PAIRS          8u       /* of the duel */
#define NEW_FIRST      0x99u    /* bit p: in pair p the new set has the first slot (pairs 1, 4, 5, 8 of eight: new old, old new, old new, new old, ...) */
#define OLD_SET        1u       /* what the algorithm is held against: 3.1.2's own set */
static const uint8_t NEW_SETS[2] = {2u, 4u};
#define DROP           3.0f     /* points in the mean of two pairs or more by which a new set is worse, and it is dropped */
#define SCATTER_LEAST  1.35f    /* points: the least scatter of a pair's difference that is believed (half of 1.9 x root 2) */
#define TUNE_STEP      15       /* per cent of the computed value */
#define TUNE_PAIRS     2u
#define KEEPS          1.0f     /* points in the mean by which a changed number must be better to be kept */

/* The pushes: the axis (1 front to back, PWM; 2 sideways, units/s2 of A - B; 3 about the vertical, units/s2 of A + B), the size, the ticks. */
typedef struct { uint8_t axis; int16_t size; uint8_t ticks; } push_t;
static const push_t PUSHES[] = {
    {1, 700, 16}, {2, 500, 12}, {3, 400, 20}, {1, -700, 16}, {2, -500, 12}, {3, -400, 20},
    {1, 1200, 16}, {2, 900, 12}, {3, 800, 20}, {1, -1200, 16}, {2, -900, 12}, {3, -800, 20},
};
#define N_PUSHES ((uint8_t)(sizeof PUSHES / sizeof PUSHES[0]))
#define N_SMALL        6u       /* 3.3.0: a push in the middle of a drive is one of the first, small ones */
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
    /* the pairs: of the duel, for each new set (0: set 2, 1: set 4); of the tuning, for the change under trial (0) */
    uint8_t pair, in_pair;      /* which pair, and which of its two slots */
    bool tunes, new_now, failed;
    uint8_t cand, number, base; /* the new set of this pair; the number that is tuned and its value before the trial, per cent */
    int8_t dir;                 /* +1: larger is tried, -1: smaller */
    float first_score;          /* the first slot's score of this pair */
    struct { uint8_t n; bool dropped; float sum, squares; } duel[2];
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

static uint8_t push_next; /* the next push of a drive: over all runs since power-on, so that a day has every one of them */
void lab_init(void) { memset(&lab, 0, sizeof lab); push_next = 0u; }

bool lab_on(void) { return lab.state != OFF; }

static void enter(uint8_t state)
{
    lab.state = state;
    lab.ticks = lab.idle = 0;
    lab.asked = lab.seen = false;
}

static bool new_first(void) { return lab.tunes ? ((lab.pair & 1u) != 0u) : ((NEW_FIRST >> (lab.pair & 7u)) & 1u) != 0u; } /* (tuning: as it is, changed, changed, as it is) */

static void slot_begins(void)
{
    lab.flips = lab.rate = lab.sway = lab.rocks = lab.way = 0.0f;
    lab.moved = 0;
    lab.new_now = (lab.in_pair == 0u) == new_first();
    if (lab.tunes) {
        alg_tune(lab.number, lab.new_now ? (uint8_t)((int)lab.base + lab.dir * TUNE_STEP) : lab.base);
    } else {
        if (lab.in_pair == 0u) { /* the new set of this pair: 2 and 4 in turn, or the one that is left */
            lab.cand = (uint8_t)(lab.pair & 1u);
            if (lab.duel[lab.cand].dropped) { lab.cand ^= 1u; }
        }
        const uint8_t set = lab.new_now ? NEW_SETS[lab.cand] : OLD_SET;
        hold_try(set);
        tell(NOTE_HOLD, (float)set, 1.0f + 2.0f * (float)lab.pair + (float)lab.in_pair); /* which set begins, for the owner's eye: the app says its number */
    }
    (void)control_alg_failed();
    enter(SETTLE);
}

/* The tuning's next trial: the number as it is against the number a step larger (way +1) or smaller (-1). False: that would leave the owner's bound. */
static bool trial_begins(void)
{
    lab.base = alg_tuned(lab.number);
    const int tried = (int)lab.base + lab.dir * TUNE_STEP;
    if (!alg_tune(lab.number, (uint8_t)(tried < 0 ? 0 : tried))) { return false; }
    alg_tune(lab.number, lab.base);
    lab.pair = lab.in_pair = 0;
    lab.duel[0].n = 0;
    lab.duel[0].sum = lab.duel[0].squares = 0.0f;
    return true;
}

bool lab_begin(uint8_t program)
{
    memset(&lab, 0, sizeof lab); /* (and the notes of a lab before, if any are still to be told) */
    lab.program = program;
    lab.before = control_hold();
    lab.seed = 20261228u;
    if (program == LAB_PUSHES) { lab.pushes_left = N_PUSHES; enter(PUSH_WAITS); }
    else if (program == LAB_ORDERS) { enter(CALM); lab.ticks = CALM_TICKS - 200u; }
    else if (program == LAB_ALL) { /* the tuning */
        if (lab.before < 2u) { tell(NOTE_LAB_BEST, -1.0f, 0.0f); return true; } /* the old law has no numbers of this kind: nothing to do */
        lab.tunes = true;
        lab.number = ALG_TUNE_FIRM;
        lab.dir = 1;
        trial_begins();
        slot_begins();
    }
    else { slot_begins(); }
    return true;
}

void lab_end(void)
{
    if (lab.state == OFF) { return; }
    if (lab.state != PUSH_WAITS && lab.state != PUSHING && lab.state != ORDERS && lab.state != CALM) { /* it ended before it could decide: what it had before */
        if (lab.tunes) { alg_tune(lab.number, lab.base); } else { hold_try(lab.before); }
        tell(NOTE_LAB_BEST, -1.0f, 0.0f);
    }
    lab.state = OFF;
    lab.now = NULL;
}

/* One push, now, in the middle of a drive: the next of the list. */
bool lab_push_once(void)
{
    if (lab.state != OFF) { return false; }
    lab.program = LAB_END;
    lab.now = &PUSHES[push_next];
    push_next = (uint8_t)((push_next + 1u) % N_SMALL);
    lab.pushes_left = 1;
    tell(NOTE_PUSH, (float)lab.now->axis, (float)lab.now->size);
    enter(PUSHING);
    return true;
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
            lab.asked = turn ? turn_begin(arg) : go_begin(arg);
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
        if (lab.tunes) { lab_end(); return; }
        lab.in_pair = 0;
        enter(CHOOSE);
    }
    if (lab.state >= SETTLE && lab.state <= GO && lab.new_now && !lab.failed && control_alg_failed()) { lab.failed = true; } /* the old law had to take it back */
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
        if (++lab.ticks >= STANDS) { enter(lab.in_pair != 0u && !lab.tunes ? GO : TURN); } /* the second slot of two undoes the first: back along the same line, then the turn back */
        break;
    case TURN:
        if (move(in, true, (int16_t)(lab.in_pair != 0u ? -QUARTER : QUARTER))) { enter(lab.in_pair != 0u || lab.tunes ? SCORE : GO); } /* (the tuning's slots: the turn alone) */
        break;
    case GO:
        if (move(in, false, (int16_t)(lab.in_pair != 0u ? -SHORT_GO : SHORT_GO))) { enter(lab.in_pair != 0u ? TURN : SCORE); }
        break;
    case SCORE: {
        const float seconds = (float)STANDS * DT, flips = lab.flips / seconds, rate = lab.rate / (float)STANDS, sway = lab.sway / (float)STANDS;
        const float rocks = MM_A_COUNT * lab.rocks / seconds, took = (float)lab.moved * DT;
        const float score = W_FLIPS * flips + W_RATE * rate + W_SWAY * sway + W_ROCKS * rocks + W_WAY * lab.way + W_TIME * took;
        tell(NOTE_LAB, 100.0f * (float)(2u * lab.pair + lab.in_pair) + (float)(lab.tunes ? 10u + lab.number : control_hold()), 10.0f * score);
        tell(NOTE_LAB_STAND, 10.0f * flips, 10.0f * rate);
        tell(NOTE_LAB_SWAY, 10.0f * sway, 10.0f * rocks);
        tell(NOTE_LAB_MOVES, lab.way, 10.0f * took);
        if (lab.in_pair == 0u) { lab.first_score = score; lab.in_pair = 1; slot_begins(); break; }
        /* a pair is over: the old one's score less the new one's */
        const float lead = lab.failed ? -99.0f : new_first() ? score - lab.first_score : lab.first_score - score;
        const uint8_t who = lab.tunes ? 0u : lab.cand;
        lab.duel[who].n++;
        lab.duel[who].sum += lead;
        lab.duel[who].squares += lead * lead;
        tell(NOTE_LAB_PAIR, 100.0f * (float)(lab.pair + 1u) + (float)(lab.tunes ? 10u + lab.number : NEW_SETS[lab.cand]), 10.0f * lead);
        const float mean = lab.duel[who].sum / (float)lab.duel[who].n;
        lab.in_pair = 0;
        lab.pair++;
        if (lab.tunes) {
            if (control_alg_locked()) { lab_end(); break; }
            const bool bad = lab.failed || (lab.duel[0].n >= TUNE_PAIRS && mean < KEEPS);
            lab.failed = false;
            if (!bad && lab.duel[0].n < TUNE_PAIRS) { slot_begins(); break; }
            if (!bad) { /* kept */
                alg_tune(lab.number, (uint8_t)((int)lab.base + lab.dir * TUNE_STEP));
                tell(NOTE_TUNE, (float)lab.number, (float)alg_tuned(lab.number));
            } else {
                alg_tune(lab.number, lab.base);
            }
            /* the next trial: the other way if this one was not kept and was the first of this number; else the next number */
            bool more = false;
            if (bad && lab.dir > 0) { lab.dir = -1; more = trial_begins(); }
            while (!more) {
                lab.dir = 1;
                if (++lab.number >= (control_hold() == 3u ? ALG_TUNES : ALG_TUNE_HUM)) { break; }
                more = trial_begins();
            }
            if (more) { slot_begins(); } else { tell(NOTE_LAB_BEST, (float)control_hold(), 0.0f); lab.state = OFF; }
            break;
        }
        if (lab.failed || (lab.duel[who].n >= 2u && mean < -DROP)) { lab.duel[who].dropped = true; }
        if (control_alg_locked()) { lab.duel[0].dropped = lab.duel[1].dropped = true; } /* the old law keeps the robot for this run: a slot under a new set would be no such thing */
        lab.failed = false;
        if (lab.pair < PAIRS && !(lab.duel[0].dropped && lab.duel[1].dropped)) { slot_begins(); } else { enter(CHOOSE); }
        break;
    }
    case CHOOSE: {
        /* the new set with the larger mean lead, if it has one; else the old one stays */
        uint8_t best = OLD_SET, who = 0;
        float lead = 0.0f;
        for (uint8_t i = 0; i < 2u; i++) {
            if (lab.duel[i].n >= 2u && !lab.duel[i].dropped && lab.duel[i].sum / (float)lab.duel[i].n > lead) { lead = lab.duel[i].sum / (float)lab.duel[i].n; best = NEW_SETS[i]; who = i; }
        }
        float sure = 0.0f;
        if (best != OLD_SET) {
            const float n = (float)lab.duel[who].n, spread = (lab.duel[who].squares - n * lead * lead) / (n - 1.0f);
            const float scatter = fmaxf(SCATTER_LEAST, sqrtf(fmaxf(0.0f, spread)));
            sure = lead * sqrtf(n) / scatter;
        } else { /* how far the better of the new ones was behind */
            float behind = -1e9f;
            for (uint8_t i = 0; i < 2u; i++) { if (lab.duel[i].n != 0u) { behind = fmaxf(behind, lab.duel[i].sum / (float)lab.duel[i].n); } }
            lead = behind > -1e8f ? behind : 0.0f;
        }
        hold_try(best);
        tell(NOTE_LAB_BEST, (float)best, 10.0f * (float)lab.duel[who].n);
        tell(NOTE_LAB_SURE, 10.0f * lead, 10.0f * sure);
        lab.state = OFF;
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
