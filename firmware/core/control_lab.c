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
 * **3.7.0 (F28, for room in flash)**: the duel and the tuning are gone with the sets they compared (2 and 4 against 1), and the random orders with them (no flight since
 * flight 9 asked for them): 67 00 01, 67 00 03 and 67 00 04 are refused. What is left is the twelve pushes (67 00 02 while it stands) and the one push in a drive. A slot,
 * a pair, an order and their notes (15 to 19, 23, 26, 27) are 3.6.0's history.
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

#define SETTLE_MOST    800      /* ... and before an order is given, at most: then the slot goes on as it is */

/* The pushes: the axis (1 front to back, PWM; 2 sideways, units/s2 of A - B; 3 about the vertical, units/s2 of A + B), the size, the ticks. */
typedef struct { uint8_t axis; int16_t size; uint8_t ticks; } push_t;
static const push_t PUSHES[] = {
    {1, 700, 16}, {2, 500, 12}, {3, 400, 20}, {1, -700, 16}, {2, -500, 12}, {3, -400, 20},
    {1, 1200, 16}, {2, 900, 12}, {3, 800, 20}, {1, -1200, 16}, {2, -900, 12}, {3, -800, 20},
};
#define N_PUSHES ((uint8_t)(sizeof PUSHES / sizeof PUSHES[0]))
#define N_SMALL        6u       /* 3.3.0: a push in the middle of a drive is one of the first, small ones */
#define PUSH_RESTS     240      /* ticks between two pushes: 1.2 s */

enum { OFF = 0, PUSH_WAITS, PUSHING };

static struct {
    uint8_t state, program, slot, push;
    uint16_t ticks, idle;
    struct { uint8_t what; int16_t a, b; } notes[8];
    uint8_t n_notes, first, gap;  /* (gap: ticks since it last told one: the link takes a note every 40 ms from here) */
    uint8_t pushes_left;
    const push_t *now;
} lab;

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
float dialled(uint8_t which, float built) { return dial[which] != 0u ? (float)dial[which] : built; }
uint8_t hold_is(void) { return hold_now; } /* 3.8.0: here, in another file than the law's, so that the law's file takes it on trust (control_parts.h) */

void lab_init(void) { memset(&lab, 0, sizeof lab); push_next = 0u; }

bool lab_on(void) { return lab.state != OFF; }

static void enter(uint8_t state)
{
    lab.state = state;
    lab.ticks = lab.idle = 0;
}

bool lab_begin(uint8_t program)
{
    if (program != LAB_PUSHES) { return false; } /* 3.7.0: the tuning (1), the duel (3) and the random orders (4) are gone */
    memset(&lab, 0, sizeof lab); /* (and the notes of a lab before, if any are still to be told) */
    lab.program = program;
    lab.pushes_left = N_PUSHES;
    enter(PUSH_WAITS);
    return true;
}

void lab_end(void)
{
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

void lab_step(const lab_in_t *in)
{
    if (lab.state == OFF) { return; }
    if (!in->may) { lab_end(); return; } /* he drives, or the run is over */
    switch (lab.state) {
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
            if (--lab.pushes_left != 0u) { enter(PUSH_WAITS); } else { lab.state = OFF; } /* (the last push's answer is in the stand that follows) */
        }
        break;
    default:
        lab.state = OFF;
        break;
    }
}
