/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The data pack's plant (docs/research/data-pack/model/plant.py, dyn.py and body.py) and
 * the raw sensor of world.py, ported to C because the model tests need some
 * thousands of runs. A port, not a model of its own: the random numbers come
 * from Python in the order plant.py draws them, and the test PORT compares the
 * two tick by tick (AT-2: 1e-6). Tests only.
 */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define DT 0.005
#define G 9.81
#define PI 3.14159265358979323846

typedef struct { double kw, b, c, kb, cb, f, f0; } fly_t;
typedef struct {
    fly_t a, b;
    double lagf, w2r, tk, tr, kr, dr, kz, cz, dz, czv, kyr, kyv;                       /* side */
    double w2, c, cv, kv, tau, us, uc, vs, lag, ta, cu, ng, play;                       /* pitch */
    double slack, coast, stretch, free;                                                /* a slack belt; slack < 0: none of this */
    double scale_roll, scale_pitch, scale_yaw, gyro_roll, gyro_yaw, angle, jolt_roll, jolt_pitch, jolt_yaw; /* sense */
    double roll_balance, pitch_balance, wob_roll, wob_counts, wob_phase, wob_speed, arc; /* place */
    double height, metres_per_count, accel_noise, bias[3];                             /* world.py */
    double body_yaw, body_lever, body_share;                                           /* body.py; yaw < 0: dyn.py's small angles */
    double rise_a, rise_b;                                                             /* dyn.driver(): PWM a tick; 0 or less: none */
    double vib_hz, vib_damping, vib_gain;                                              /* dyn.ring(): the frame's swing at the sensor; hz 0 or less: none */
    double sway_hz, sway_damping;                                                      /* dyn.sway(): the springy drive train; hz 0 or less: none */
    double tyre_most, tyre_reach, tyre_fades;                                                   /* dyn.tyre(): the tyre resists rolling; most 0: none */
    double patch_most, patch_reach, patch_counts, patch_viscous, patch_twist;          /* dyn.patch(): the tyre's patch holds the heading; most 0: cz, dz and czv do */
    double unrest_pitch, unrest_roll, unrest_hz;                                       /* slow pushes made from the jolts' random numbers; hz 0: none */
    double wander_still, wander_roll, wander_hz;                                       /* a twist about the vertical that wanders; hz 0: none */
    double tilt_roll, tilt_pitch;                                                      /* deg: how far the accelerometer's zero is off the gyro's axes */
    double kyv_most;                                                                   /* counts a tick: the rolling wheel's twist (kyv) grows with its speed up to here and no further (flight 1); 0 or less: without end */
    double patch_rocks;                                                                /* counts: a wheel that only rocks within so many keeps the same rubber on the floor, and its patch its twist (flights 1 and 2); 0 or less: every count lets go */
    double cross_roll, cross_pitch;                                                    /* F12, flights 1 to 3: the gyro's axes are not quite square. So much of the turn about its z axis is also read about x (roll) and about y (pitch); 0: none */
    double patch_slides;                                                               /* F13, flights 2 and 3: a patch that slides in a sweep holds this share of what it holds standing (sliding friction); 1 or 0: all of it */
} params_t;

typedef struct { double roll, pitch, yaw; int32_t ticks; } push_t;

/* Flight 1 (2026-12-24): rolling cost the reaction wheels 7.4 units of A + B a second at 0.10, 0.2 and 0.26 m/s alike: the twist is a push of one size
   that only knows which way the wheel rolls, not one that grows with the speed. */
static double twisting(const params_t *P, double v)
{
    return P->kyv_most > 0 ? (v > P->kyv_most ? P->kyv_most : v < -P->kyv_most ? -P->kyv_most : v) : v;
}
#define PUSHES 8
#define LINE 12

typedef struct {
    params_t p;
    double sa, sb, r, wr, wy, y;            /* side */
    double th, om, v, ua, gap, vm, vb;      /* pitch */
    double x, arc_now;
    double line[LINE][3];
    double acts[2]; /* dyn.driver(): what the reaction wheels' drivers act on */
    double ring_q, ring_dq; /* dyn.ring(): deg, deg/s */
    double vr, ar; /* dyn.sway(): the drive's speed as the body feels it, and how fast it changes */
    double roll_z; /* dyn.tyre(): how far the tyre's resistance is built up, counts */
    double patch_z; /* dyn.patch(): how far the tyre's patch is twisted, deg */
    double patch_u; /* dyn.patch(): how far the wheel has rolled one way, counts, up to patch_rocks */
    double unrest[2]; /* roll, pitch, in units of their sd */
    double wander;    /* in units of its sd */
    double frac[3];
    push_t push[PUSHES];
    double lying_r, lying_th;
    double last_v, last_om, last_wr, last_wy; /* world.py: for the accelerations at the sensor */
    double floor;
    double resist, slope; /* dyn.ground(), deg */
    double hands[3], grip[3]; /* dyn.hand(): Hz (0 = a clamp), damping ratio, play in deg; the angles where they took it */
    int32_t gripped;
    int32_t hands_roll;       /* F13: 1: the drive wheel rolls under hands that give way */
    double grip_x;            /* ... and where the wheel stood when they took it, counts */
    int32_t t, held, block_a, block_b, block_c, fallen; /* held: 0, 1 = on the floor, 2 = in the air */
    /* A hard wall (flight 2, 2026-12-24), only with the belt: counts the tyre may still roll ahead and behind; kick <= 0: no wall. At the wall the tyre stops
       (it is squashed for WALL_SQUASH s), the motor runs on through the belt's slack, and what the tight belt then denies the motor throws the body back. */
    double wall_ahead, wall_behind, wall_kick;
    int32_t wall_touched; /* +1, -1: the tyre is at that wall in this tick */
    /* F19 (flight 6): a drive that sticks more in places. With the tension wheel on its belt the standing wheel started at 912 PWM in the middle and at 1032 and
       more one time in four, and twice it stood still under 900 PWM for 0.3 s and more. sticks_more: by this share more static friction at the worst place;
       sticks_period: counts of rolling from one such place to the next; sticks_phase: where the first one is. 0: the same everywhere (port_sticks). */
    double sticks_more, sticks_period, sticks_phase, us_everywhere;
} port_t;
#define WALL_SQUASH 0.020 /* s: the tyre comes to rest */
#define WALL_GIVES  110.0 /* counts the motor still turns before the belt is tight against the standing tyre (flight 2: 30 ms at 20 counts a tick) */
#define WALL_BELT   0.008 /* s: the tight belt stops the motor */

int32_t port_size(void) { return (int32_t)sizeof(port_t); }
int32_t port_params(void) { return (int32_t)(sizeof(params_t) / sizeof(double)); }

static double sign(double x) { return x > 0 ? 1.0 : x < 0 ? -1.0 : 0.0; }
static double max(double a, double b) { return a > b ? a : b; }
static double clip(double x, double lo, double hi) { return x < lo ? lo : x > hi ? hi : x; }

/* dyn.driver(): the size follows a larger command by `rise` a tick and a smaller one at once; after a reversal it begins at nothing. */
static double driver(double acts, double u, double rise)
{
    if (rise <= 0) { return u; }
    const double had = u * acts < 0 ? 0.0 : fabs(acts), size = fabs(u) < had + rise ? fabs(u) : had + rise;
    return sign(u) * size;
}

/* dyn.ring(): the frame rings under the reaction wheels' torque; exact for an acceleration that is steady over the tick. */
static void ring(port_t *w, double opposed_acc)
{
    const params_t *p = &w->p;
    if (p->vib_hz <= 0) { return; }
    const double om = 2 * PI * p->vib_hz, z = p->vib_damping, rest = p->vib_gain * opposed_acc / (om * om);
    const double wd = om * sqrt(max(1 - z * z, 1e-9)), e = exp(-z * om * DT), c = cos(wd * DT), sn = sin(wd * DT);
    const double x = w->ring_q - rest, v = w->ring_dq;
    w->ring_q = rest + e * (x * c + (v + z * om * x) / wd * sn);
    w->ring_dq = e * (v * c - (om * om * x + z * om * v) / wd * sn);
}

/* F16: reaction wheel motors that push less at high speed than the fitted line says (nobody has flown above 92, and the few recorded ticks between 80
   and 113 gained less than the line: data pack, results/wheels-high.md). From `fade_from` units the push falls, over 20 units, to `fade_share` of the
   line's. Set before a run (fwcore.py, MODEL_FLY_FADE="80,0.85"); the default is the line as fitted. */
static double fade_from = 1e9, fade_share = 1.0;
void plant_fly_fade(double from, double share);
void plant_fly_fade(double from, double share) { fade_from = from; fade_share = share; }

static double fly(const fly_t *p, double s, double u, bool en, double h, double *acc)
{
    bool moving = fabs(s) > 1e-9;
    double d = moving ? sign(s) : sign(u), ud = u * d, sp = fabs(s);
    double m = ud >= 0 ? p->kw * max(ud - p->b * sp - p->c, 0) : -p->kb * max(-ud - p->cb, 0);
    if (ud >= 0 && sp > fade_from) { m *= 1.0 - (1.0 - fade_share) * (sp - fade_from < 20.0 ? (sp - fade_from) / 20.0 : 1.0); }
    double fr = en ? p->f : p->f0;
    if (!en) { m = 0; }
    double a = moving ? m - fr : max(m - fr, 0);
    double ns = d * max(sp + a * h, 0);
    *acc = (ns - s) / h;
    return ns;
}

#define HANDS_HEIGHT 0.30 /* m above the floor: where hands hold the body (F13) */
#define PATCH_SLIDES_AT 130.0 /* deg/s */
#define PATCH_SLIDES_LEAST 0.4
/* F20: the tyre sideways, a simple one. A wheel that leans rolls round by itself, as a cone does about its tip: by (v / the wheel's radius) x the sine
   of its lean. The patch is twisted only by what the body turns beyond that, and rubs only against that: a leaning wheel that turns as fast as its
   cone rolls scrubs nothing. tyre_cone: deg/s for each count a tick at a sine of 1 (the wheel's radius is 3.31 cm: 0.0133 m/s a count a tick / 0.0331 m
   = 23.0); 0: none, the model of every campaign until F20. Not in the data pack's plant: tests/model only, as port_sticks. Not fitted: no flight has
   leant yet. Flown is only that a wheel that rolls with its heading let go draws an arc of about 40 deg a metre, which kyv already has. */
static double tyre_cone = 0;
void plant_tyre_cone(double per_count);
void plant_tyre_cone(double per_count) { tyre_cone = per_count; }

/* dyn.patch(): one substep of the tyre's patch; returns deg/s2 and the viscous part */
static double patch(port_t *w, double v, double h, double floor, double *viscous)
{
    const params_t *P = &w->p;
    const double round = tyre_cone * v * sin(w->r * PI / 180), wy = w->wy - round; /* F20: what the body turns beyond what the leaning wheel rolls round */
    *viscous = floor > 0 ? floor * P->patch_viscous : 0;
    double rolling = fabs(v) / DT / P->patch_counts;
    if (P->patch_rocks > 0) { /* fresh rubber comes under the wheel only as it rolls on one way: rocking to and fro within patch_rocks counts lets little go */
        const double end = v > 0 ? P->patch_rocks : v < 0 ? -P->patch_rocks : w->patch_u;
        w->patch_u = end + (w->patch_u - end) * exp(-fabs(v) * h / DT / P->patch_rocks);
        rolling *= (w->patch_u / P->patch_rocks) * (w->patch_u / P->patch_rocks);
    }
    w->patch_z = floor > 0 ? (w->patch_z + wy * h) / (1 + (fabs(wy) / P->patch_reach + rolling) * h) : 0;
    /* F13: rubber that slides holds less than rubber that stands, and the less the faster it slides: the flown brisk sweeps (132 deg/s) cost the wheels 77 of
       A + B for a quarter turn where a tyre that holds its standing most all the way round takes 103, the soft ones (84 deg/s) 109 where it takes 123. A
       wind-up, which the standing tyre holds, is as it was. patch_slides: the share it holds at PATCH_SLIDES_AT. */
    const double fast = wy / PATCH_SLIDES_AT;
    const double slides = P->patch_slides > 0 && P->patch_slides < 1 ? fmax(PATCH_SLIDES_LEAST, 1 - (1 - P->patch_slides) * fast * fast) : 1;
    return floor > 0 ? P->patch_twist - slides * floor * P->patch_most * w->patch_z / P->patch_reach + *viscous * round : 0; /* (the caller takes viscous x the body's rate) */
}

static void side_step(port_t *w, double ua, double ub, bool en, double hold, double push_r, double push_y)
{
    const params_t *P = &w->p;
    double h = DT / 2, v = w->p.slack >= 0 ? w->vb : w->v;
    for (int i = 0; i < 2; i++) {
        double aa, ab;
        w->sa = fly(&P->a, w->sa, ua, en, h, &aa);
        w->sb = fly(&P->b, w->sb, ub, en, h, &ab);
        double acc_r = P->w2r * (w->r - P->tk * clip(w->r, -P->tr, P->tr)) + P->kr * (aa - ab) - P->dr * w->wr
                     + P->kyr * w->wy * (w->sa + w->sb) / 100 + push_r;
        double drive = -P->kz * (aa + ab) + P->kyv * twisting(P, v) + push_y;
        double cz = w->floor * P->cz / (1 + P->czv * fabs(v)), dz = w->floor * P->dz;
        if (P->patch_most > 0) { drive += patch(w, v, h, w->floor, &dz); cz = 0; }
        bool slow = fabs(w->wy) < .5, stuck = slow && fabs(drive) < cz;
        double acc_y = stuck ? -w->wy / h : drive - cz * (slow ? sign(drive) : sign(w->wy)) - dz * w->wy;
        double nwy = w->wy + acc_y * h;
        if (nwy * w->wy < 0 && fabs(drive) < cz) { nwy = 0; }
        w->wr = (w->wr + acc_r * h) * (1 - hold);
        w->r += w->wr * h;
        w->wy = nwy * (1 - hold);
        w->y += w->wy * h;
    }
}

/* dyn.hand(): hands that give way, one angle */
static bool soft_air(const port_t *w) { return w->held == 2 && w->hands[0] > 0; }
static double hand(const port_t *w, double off, double rate)
{
    const double over = fabs(off) - w->hands[2] / 2, f = 2 * PI * w->hands[0], way = sign(off);
    return over <= 0 ? 0 : -way * max(0, f * f * over + 2 * w->hands[1] * f * rate * way);
}

/* dyn.ground(): what the floor asks of the drive wheel. react = 0: nothing. */
typedef struct { double drag, pull, react; } load_t;
static load_t ground(const port_t *w)
{
    const params_t *P = &w->p;
    if ((w->resist == 0 && w->slope == 0) || w->held == 2 || P->body_yaw < 0) { return (load_t){0, 0, 0}; }
    const double react = -P->c * (1 - P->body_lever);
    return (load_t){P->w2 * w->resist / react, P->w2 * w->slope / (-P->c * P->body_lever), react};
}

static double carried(const params_t *P, double ua, double v, load_t g, bool stick)
{
    return stick ? clip(P->kv * ua / P->tau, g.pull - g.drag, g.pull + g.drag) : g.pull + sign(v) * g.drag;
}

static double loaded_speed(const params_t *P, double ua, double v, double h, load_t g, double tau, bool *stick)
{
    const double F = P->uc + max(P->us - P->uc, 0) * exp(-(v / P->vs) * (v / P->vs)), push = P->kv * ua - tau * g.pull;
    const bool slow = fabs(v) < .06, weak = fabs(push) < P->kv * P->us + tau * g.drag;
    const double goal = push - (slow ? sign(push) : sign(v)) * (P->kv * F + tau * g.drag), nv = goal + (v - goal) * exp(-h / tau);
    *stick = weak && (slow || nv * v < 0);
    return *stick ? 0.0 : nv;
}

/* One substep of the drive motor and its wheel, without a belt (drive_substep) or with one (belt_substep). Returns how fast the
   wheel's speed changes; *more: what else it does to the pitch rate. */
static double drive_substep(port_t *w, double u, double h, double block, double *more)
{
    const params_t *P = &w->p;
    const load_t g = ground(w);
    double v = w->v;
    w->ua += (u - w->ua) * h / max(P->ta, h);
    double ua = w->ua, load = 0;
    if (g.react != 0) {
        bool stuck;
        v = loaded_speed(P, ua, v, h, g, P->tau, &stuck) * (1 - block);
        load = g.react * carried(P, ua, v, g, stuck);
    } else {
        double F = P->uc + max(P->us - P->uc, 0) * exp(-(v / P->vs) * (v / P->vs));
        bool slow = fabs(v) < .06, stick = slow && fabs(ua) < P->us;
        double s = slow ? sign(ua) : sign(v), a = (P->kv * (ua - s * F) - v) / P->tau;
        if (stick) { a = -v / h; }
        double nv = v + a * h;
        if (nv * v < 0 && fabs(ua) < P->us) { a = -v / h; }
        v = (v + a * h) * (1 - block);
    }
    w->gap += v * h / DT;
    bool over = fabs(w->gap) > P->play / 2;
    double nvm = over ? v : w->vm * exp(-h / .05);
    w->gap = clip(w->gap, -P->play / 2, P->play / 2);
    double am = clip((nvm - w->vm) / h, -400, 400);
    w->vm += am * h;
    w->v = v;
    *more = P->cv * w->vm + P->cu * ua / 1000 * (over ? 1 : 0) - load;
    return am;
}

static double belt_substep(port_t *w, double u, double h, double block, double *more)
{
    const params_t *P = &w->p;
    const double half = P->slack / 2;
    const load_t g = ground(w);
    const bool loose = fabs(w->gap) < half - 1e-9;
    double load = 0;
    w->ua += (u - w->ua) * (1 - exp(-h / max(P->ta, 1e-5)));
    double v = w->v, F = P->uc + max(P->us - P->uc, 0) * exp(-(v / P->vs) * (v / P->vs));
    bool slow = fabs(v) < .06, weak = fabs(w->ua) < P->us;
    double goal = P->kv * (w->ua - (slow ? sign(w->ua) : sign(v)) * F);
    double tau = P->tau * (fabs(w->gap) < half - 1e-9 ? P->free : 1.0);
    double nv = goal + (v - goal) * exp(-h / tau);
    w->v = (weak && (slow || nv * v < 0) ? 0.0 : nv) * (1 - block);
    w->vm *= exp(-h / P->coast);
    if (g.react != 0) {
        bool stuck;
        w->v = (loose ? loaded_speed(P, w->ua, v, h, (load_t){0, 0, g.react}, P->tau * P->free, &stuck) : loaded_speed(P, w->ua, v, h, g, P->tau, &stuck)) * (1 - block);
        if (loose) {
            const double rolls = w->vm - g.pull * h;
            w->vm = sign(rolls) * max(fabs(rolls) - g.drag * h, 0);
        } else {
            load = g.react * carried(P, w->ua, w->v, g, stuck);
        }
    }
    w->vm *= 1 - block;
    const double at = w->wall_kick > 0 ? (w->wall_ahead <= 0 ? 1.0 : w->wall_behind <= 0 ? -1.0 : 0.0) : 0.0;
    if (at != 0 && w->vm * at > 0) { w->vm *= exp(-h / WALL_SQUASH); w->wall_touched = (int32_t)at; }
    w->gap += (w->v - w->vm) * h / DT;
    double over = (fabs(w->gap) > half ? w->gap - sign(w->gap) * half : 0.0) * (1 - block);
    if (at != 0 && over * at > 0) { /* the tyre cannot go on: the belt tightens, the motor is stopped by it, and the body takes what the motor is denied */
        const double deny = clip(over * at / WALL_GIVES, 0, 1), before = w->v;
        w->v = w->vm + (w->v - w->vm) * exp(-h * deny * deny / WALL_BELT);
        load += w->wall_kick * (before - w->v) / h;
        w->gap = clip(w->gap, -half - 1.5 * WALL_GIVES, half + 1.5 * WALL_GIVES);
        w->wall_touched = (int32_t)at;
    } else {
        w->vm += over * DT / h;
        w->gap = clip(w->gap, -half, half);
    }
    double nvb = w->vb + (w->vm - w->vb) * (1 - exp(-h / max(P->stretch, 1e-5))), am = (nvb - w->vb) / h;
    w->vb = nvb;
    if (w->wall_kick > 0) { w->wall_ahead -= nvb * h / DT; w->wall_behind += nvb * h / DT; }
    *more = P->cv * nvb - load;
    if (P->tyre_most != 0) { /* dyn.tyre() */
        const double end = sign(w->v) * P->tyre_reach;
        if (w->v != 0) { w->roll_z = end + (w->roll_z - end) * exp(-fabs(w->v) * h / DT / P->tyre_reach); }
        *more -= P->tyre_most * w->roll_z / P->tyre_reach / (P->tyre_fades != 0 ? 1 + (w->v / P->tyre_fades) * (w->v / P->tyre_fades) : 1);
    }
    if (P->sway_hz > 0) { /* dyn.sway() */
        const double wn = 2 * PI * P->sway_hz, z = P->sway_damping, wd = wn * sqrt(max(1 - z * z, 1e-9)), e = exp(-z * wn * h), c = cos(wd * h), s = sin(wd * h);
        const double x = w->vr - w->v, dx = w->ar, nvr = w->v + e * (x * c + (dx + z * wn * x) / wd * s);
        w->ar = e * (dx * c - (wn * wn * x + z * wn * dx) / wd * s);
        am = (nvr - w->vr) / h;
        w->vr = nvr;
    }
    return am;
}

static double motor_substep(port_t *w, double u, double h, double block, double *more)
{
    return w->p.slack >= 0 ? belt_substep(w, u, h, block, more) : drive_substep(w, u, h, block, more);
}

static void pitch_step(port_t *w, double u, double hold, double push, double block)
{
    const params_t *P = &w->p;
    const int sub = P->slack >= 0 ? 2 : 4;
    const double h = DT / sub;
    for (int i = 0; i < sub; i++) {
        double more, am = motor_substep(w, u, h, block, &more);
        w->om = (w->om + (P->w2 * w->th + P->c * am + more + push) * h) * (1 - hold);
        w->th += w->om * h;
    }
}

/* ---- body.py: the body without small-angle shortcuts ---- */

typedef struct { double x, y, z; } v3;
static v3 cross(v3 a, v3 b) { return (v3){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static double dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static v3 add(v3 a, v3 b) { return (v3){a.x + b.x, a.y + b.y, a.z + b.z}; }
static v3 times(double k, v3 a) { return (v3){k * a.x, k * a.y, k * a.z}; }
static v3 each(v3 a, v3 b) { return (v3){a.x * b.x, a.y * b.y, a.z * b.z}; }

typedef struct { double mass, axle, above; v3 inertia; } body_t;
static body_t body_of(const params_t *q)
{
    body_t b;
    const double first = q->w2r / G, height = q->body_share / first;
    b.mass = first / height;
    b.above = q->body_lever * height;
    b.axle = height - b.above;
    b.inertia = (v3){1 - q->body_share, G * b.mass * b.above / q->w2 - b.mass * b.above * b.above, q->body_yaw};
    return b;
}

typedef struct { v3 up, back, side, radius; } axes_t;
static axes_t directions(double r, double p)
{
    const double sr = sin(r), cr = cos(r), sp = sin(p), cp = cos(p);
    return (axes_t){{sp * cr, sr, cp * cr}, {cp, 0, -sp}, {0, -1, 0}, {sp, 0, cp}};
}

static v3 without_acceleration(const axes_t *d, const double rate[3], double speed, double push, double axle, double above, v3 *change, v3 *spin)
{
    const v3 frame = add(times(rate[0], d->back), times(rate[2], d->up)), turn = times(rate[0] * rate[2], cross(d->up, d->back)), arm = {0, 0, above};
    *spin = add(frame, times(rate[1], d->side));
    *change = add(turn, times(rate[1], cross(frame, d->side)));
    v3 a = add(times(-push, d->back), times(-speed * rate[2], cross(d->up, d->back)));
    a = add(a, times(axle, add(cross(turn, d->radius), cross(frame, cross(frame, d->radius)))));
    return add(a, add(cross(*change, arm), cross(*spin, cross(*spin, arm))));
}

/* Roll and pitch acceleration when the heading's is this. */
static void with_heading(double M[3][3], const double b[3], double heading, double out[2])
{
    const double b0 = b[0] - M[0][2] * heading, b1 = b[1] - M[1][2] * heading, det = M[0][0] * M[1][1] - M[0][1] * M[1][0];
    out[0] = (b0 * M[1][1] - M[0][1] * b1) / det;
    out[1] = (M[0][0] * b1 - M[1][0] * b0) / det;
}

static void full_step(port_t *w, double ua, double ub, double uc, bool en, double hold, double push_r, double push_y, double push_p, double block)
{
    const params_t *P = &w->p;
    const int sub = P->slack >= 0 ? 2 : 4;
    const double h = DT / sub, deg = PI / 180;
    const body_t q = body_of(P);
    const double metres = -P->c * deg * G / P->w2;
    const bool air = soft_air(w);
    const double floor = air ? 0 : w->floor;
    double aa = 0, ab = 0;
    for (int i = 0; i < sub; i++) {
        if (i % (sub / 2) == 0) {
            w->sa = fly(&P->a, w->sa, ua, en, DT / 2, &aa);
            w->sb = fly(&P->b, w->sb, ub, en, DT / 2, &ab);
            if (w->block_a) { w->sa = aa = 0; }
            if (w->block_b) { w->sb = ab = 0; }
        }
        double more, am = motor_substep(w, uc, h, block, &more);
        if (air) { more = am = 0; }
        const double v = air ? 0 : P->slack >= 0 ? w->vb : w->vm;
        double extra[3] = {-P->w2r * P->tk * clip(w->r, -P->tr, P->tr) - P->dr * w->wr + P->kyr * w->wy * (w->sa + w->sb) / 100 + push_r,
                                 more + push_p, P->kyv * twisting(P, v) + push_y};
        double cz = floor * P->cz / (1 + P->czv * fabs(v)), dz = floor * P->dz;
        if (P->patch_most > 0) { /* dyn.patch() */
            extra[2] += patch(w, v, h, floor, &dz);
            cz = 0;
        }
        const double rate[3] = {w->wr * deg, w->om * deg, w->wy * deg};
        const axes_t d = directions(w->r * deg, w->th * deg);
        const v3 arm = {0, 0, q.above}, whole = add(times(q.axle, d.radius), arm);
        const v3 turns[3] = {d.back, d.side, d.up}, moves[3] = {cross(d.back, whole), cross(d.side, arm), cross(d.up, whole)};
        const v3 H = {-P->kr * deg * (w->sa - w->sb), 0, P->body_yaw * P->kz * deg * (w->sa + w->sb)};
        const v3 dH = {-P->kr * deg * (aa - ab), 0, P->body_yaw * P->kz * deg * (aa + ab)};
        const double scale[3] = {1, q.inertia.y + q.mass * q.above * q.above, P->body_yaw};
        v3 change, spin;
        const v3 a = without_acceleration(&d, rate, metres * v, metres * am, q.axle, q.above, &change, &spin);
        const v3 torque = add(add(each(q.inertia, change), cross(spin, add(each(q.inertia, spin), H))), dH), pull = add(a, times(G, d.up));
        double M[3][3], b[3], x[2];
        for (int k = 0; k < 3; k++) {
            for (int j = 0; j < 3; j++) { M[k][j] = q.mass * dot(moves[k], moves[j]) + dot(turns[k], each(q.inertia, turns[j])); }
            b[k] = -q.mass * dot(pull, moves[k]) - dot(torque, turns[k]) + scale[k] * extra[k] * deg;
        }
        with_heading(M, b, 0, x);
        const double drive = (b[2] - M[2][0] * x[0] - M[2][1] * x[1]) / scale[2] / deg;
        const bool slow = fabs(w->wy) < .5;
        double heading;
        if (slow && fabs(drive) < cz) {
            heading = -rate[2] / h;
        } else {
            b[2] -= scale[2] * deg * (cz * (slow ? sign(drive) : sign(w->wy)) + dz * w->wy);
            double y[2], per[2]; /* eliminate roll and pitch */
            const double unit[3] = {M[0][2], M[1][2], 0};
            with_heading(M, b, 0, y);
            with_heading(M, unit, 0, per);
            heading = (b[2] - M[2][0] * y[0] - M[2][1] * y[1]) / (M[2][2] - M[2][0] * per[0] - M[2][1] * per[1]);
        }
        with_heading(M, b, heading, x);
        double nwy = w->wy + heading / deg * h;
        if (nwy * w->wy < 0 && fabs(drive) < cz) { nwy = 0; }
        w->wr = (w->wr + x[0] / deg * h) * (1 - hold);
        w->r += w->wr * h;
        w->wy = nwy * (1 - hold);
        w->y += w->wy * h;
        w->om = (w->om + x[1] / deg * h) * (1 - hold);
        w->th += w->om * h;
    }
}

/* the wheel's own speed: the encoder's, unless a slack belt is between them */
static double rolling(const port_t *w) { return w->p.slack >= 0 ? w->vb : w->v; }

static double balance_roll(const port_t *w)
{
    const params_t *q = &w->p;
    double k = 2 * PI / q->wob_counts;
    return q->roll_balance + q->wob_roll * (sin(k * w->x + q->wob_phase) - sin(q->wob_phase)) + q->wob_speed * rolling(w);
}

/* where it stands now: the sideways balance point moves with the place (acceptance.py, M11) */
double port_balance_roll(const port_t *w) { return balance_roll(w); }

static double delayed(const port_t *w, double lag, int k)
{
    int i = (int)lag;
    double f = lag - i;
    return w->line[LINE - 1 - i][k] * (1 - f) + w->line[LINE - 2 - i][k] * f;
}

static int32_t counts16(double x)
{
    double r = nearbyint(x); /* Python's round(): halves to even, as the default rounding mode */
    return (int32_t)clip(r, -32768, 32767);
}

/* out: angles 0-2, gyro 3-5 (plant.py's sense), counts A B drive 6-8, imu 9-14, v om wr th r 15-19. noise: 12 standard normals. */
static void sense(port_t *w, const int32_t cnt[3], const double *n, double *out)
{
    const params_t *q = &w->p;
    double on = w->t ? 1.0 : 0.0;
    out[0] = w->r + w->ring_q + balance_roll(w) + q->angle * n[0];
    out[1] = w->th + q->pitch_balance + q->angle * n[1];
    out[2] = w->y + q->angle * n[2];
    out[3] = nearbyint((w->wr + w->ring_dq) / q->scale_roll * 16.4 + (1.0 + on * q->gyro_roll) * n[3]);
    out[4] = nearbyint(w->om / q->scale_pitch * 16.4 + (1.0 + on * q->ng) * n[4]);
    out[5] = nearbyint((w->wy + w->arc_now / DT) / q->scale_yaw * 16.4 + (1.0 + on * q->gyro_yaw) * n[5]);
    for (int i = 0; i < 3; i++) { out[6 + i] = cnt[i]; }
    out[15] = rolling(w); out[16] = w->om; out[17] = w->wr; out[18] = w->th; out[19] = w->r;

    /* world.py, World._imu() */
    /* off the floor the wheel turns without moving the body, so the accelerometer feels nothing of it (S11; until then it did) */
    const bool lifted = w->held == 2;
    const double v = lifted ? 0 : rolling(w);
    double dv = lifted ? 0 : (v - w->last_v) / DT, dom = (w->om - w->last_om) / DT, dwr = (w->wr - w->last_wr) / DT;
    w->last_v = rolling(w); w->last_om = w->om; w->last_wr = w->wr;
    double forward = dv / DT * q->metres_per_count + q->height * (dom * PI / 180), sideways = q->height * (dwr * PI / 180);
    double r = out[0] * PI / 180, p = out[1] * PI / 180, sr = sin(r), cr = cos(r), sp = sin(p), cp = cos(p);
    double gr = out[3], gp = out[4], gy = out[5];
    const double tr = r - q->tilt_roll * PI / 180, tp = p - q->tilt_pitch * PI / 180; /* what the gyro's own axes lean by */
    const double about_z = -gr * sin(tp) + gy * cos(tp) * cos(tr);
    const double about_x = gr * cos(tp) + gy * sin(tp) * cos(tr), about_y = -gp + gy * sin(tr);
    /* F12: the gyro's axes are turned a little against the accelerometer's (a small rotation: cross_roll about y, cross_pitch about x) */
    const double gyro[3] = {about_x + q->cross_roll * about_z, about_y + q->cross_pitch * about_z, about_z - q->cross_roll * about_x - q->cross_pitch * about_y};
    double acc[3] = {sp * cr - cp * forward / G, sr - cr * sideways / G, cp * cr + sp * forward / G};
    if (q->body_yaw >= 0) { /* body.felt() */
        const double deg = PI / 180, axle = body_of(q).axle, above = q->height - axle, metres = q->metres_per_count / DT;
        const double rate[3] = {w->wr * deg, w->om * deg, w->wy * deg}, dwy = (w->wy - w->last_wy) / DT;
        const axes_t d = directions(r, p);
        const v3 arm = {0, 0, above}, whole = add(times(axle, d.radius), arm);
        v3 change, spin, a = without_acceleration(&d, rate, metres * v, metres * dv, axle, above, &change, &spin);
        a = add(a, add(times(dwr * deg, cross(d.back, whole)), add(times(dom * deg, cross(d.side, arm)), times(dwy * deg, cross(d.up, whole)))));
        acc[0] = a.x / G + d.up.x; acc[1] = a.y / G + d.up.y; acc[2] = a.z / G + d.up.z;
    }
    w->last_wy = w->wy;
    for (int i = 0; i < 3; i++) {
        out[9 + i] = counts16(gyro[i] + q->bias[i]);
        out[12 + i] = counts16(acc[i] * 16384 + q->accel_noise * n[6 + i]);
    }
}

void port_reset(port_t *w, const double *params, double floor, double roll, double pitch, const double *noise9, double *out)
{
    const int32_t none[3] = {0, 0, 0};
    memset(w, 0, sizeof *w);
    memcpy(&w->p, params, sizeof w->p);
    w->floor = floor;
    w->r = roll - balance_roll(w);
    w->th = pitch - w->p.pitch_balance;
    sense(w, none, noise9, out);
}

void port_push(port_t *w, double roll, double pitch, double yaw, int32_t ticks)
{
    for (int i = 0; i < PUSHES; i++) {
        if (w->push[i].ticks <= 0) {
            w->push[i] = (push_t){roll, pitch, yaw, ticks};
            return;
        }
    }
}

void port_set(port_t *w, int32_t held, int32_t block_a, int32_t block_b, int32_t block_c, double floor)
{
    w->held = held; w->block_a = block_a; w->block_b = block_b; w->block_c = block_c; w->floor = floor;
}

/* A hard wall: counts the tyre may still roll ahead and behind (negative: none there), and how hard the denied motor throws the body, deg/s for each count a tick.
   Returns whether the tyre was at a wall since the last call. */
int32_t port_walls(port_t *w, double ahead, double behind, double kick);
int32_t port_walls(port_t *w, double ahead, double behind, double kick)
{
    const int32_t touched = w->wall_touched;
    w->wall_ahead = ahead < 0 ? 1e12 : ahead;
    w->wall_behind = behind < 0 ? 1e12 : behind;
    w->wall_kick = kick;
    w->wall_touched = 0;
    return touched;
}

/* F19: the drive's static friction is larger in places (see port_t), from now on; more = 0: the same everywhere. Not in the data pack's plant: tests/model only. */
void port_sticks(port_t *w, double more, double period, double phase);
void port_sticks(port_t *w, double more, double period, double phase)
{
    if (w->us_everywhere == 0) { w->us_everywhere = w->p.us; }
    w->p.us = w->us_everywhere;
    w->sticks_more = more; w->sticks_period = period; w->sticks_phase = phase;
}

/* F19: another belt from now on, in mid-run (a tension wheel that is put on, comes off, or wears): its slack in counts, and the drive's static and sliding friction, PWM. */
void port_belt(port_t *w, double slack, double us, double uc);
void port_belt(port_t *w, double slack, double us, double uc)
{
    w->p.slack = slack;
    w->p.us = w->us_everywhere = us;
    w->p.uc = uc;
    if (w->gap > slack / 2) { w->gap = slack / 2; }
    if (w->gap < -slack / 2) { w->gap = -slack / 2; }
}

/* What is under the drive wheel (dyn.ground): rolling resistance and slope, deg. */
void port_ground(port_t *w, double resist, double slope);
void port_ground(port_t *w, double resist, double slope) { w->resist = resist; w->slope = slope; }

/* Hands that give way instead of a clamp (dyn.hand); hz = 0: the clamp. Only with the body's full motion. */
void port_hands(port_t *w, double hz, double damping, double play);
void port_hands(port_t *w, double hz, double damping, double play) { w->hands[0] = hz; w->hands[1] = damping; w->hands[2] = play; }
/* F13: hands that give way hold the body, not the wheel: with 1 the drive wheel rolls on the floor under them, as it does at the owner's starts (the wheel
   went 13 cm to and fro in his hands); with 0, as until F13, a held robot's wheel is blocked. */
void port_hands_roll(port_t *w, int32_t rolls);
void port_hands_roll(port_t *w, int32_t rolls) { w->hands_roll = rolls; }

/* The balance point may move while it runs (scripts/soak.py). */
void port_place(port_t *w, double roll_balance, double pitch_balance);
void port_place(port_t *w, double roll_balance, double pitch_balance)
{
    w->p.roll_balance = roll_balance;
    w->p.pitch_balance = pitch_balance;
}

/* noise: 12 standard normals: the three jolts, then as in sense(). */
void port_step(port_t *w, double pwm_a, double pwm_b, double pwm_c, int32_t enabled, const double *noise, double *out)
{
    bool en = enabled != 0;
    w->t++;
    if (w->sticks_more > 0 && w->sticks_period > 0) { /* F19: narrow places: a tenth of the way from one to the next sticks by half of `more` or more */
        const double near = 0.5 + 0.5 * cos(2 * PI * w->x / w->sticks_period + w->sticks_phase), near2 = near * near;
        w->p.us = w->us_everywhere * (1 + w->sticks_more * near2 * near2 * near2);
    }
    memmove(w->line[0], w->line[1], sizeof w->line - sizeof w->line[0]);
    w->acts[0] = driver(w->acts[0], en ? pwm_a : 0, w->p.rise_a);
    w->acts[1] = driver(w->acts[1], en ? pwm_b : 0, w->p.rise_b);
    w->line[LINE - 1][0] = w->acts[0];
    w->line[LINE - 1][1] = w->acts[1];
    w->line[LINE - 1][2] = en ? pwm_c : 0;
    double ua = delayed(w, w->p.lagf, 0), ub = delayed(w, w->p.lagf, 1), uc = -delayed(w, w->p.lag, 2);
    double pr = w->p.jolt_roll * noise[0], pp = w->p.jolt_pitch * noise[1], py = w->p.jolt_yaw * noise[2];
    if (w->p.unrest_hz > 0) {
        const double keep = exp(-2 * PI * w->p.unrest_hz * DT), fresh = sqrt(1 - keep * keep);
        w->unrest[0] = keep * w->unrest[0] + fresh * (w->p.jolt_roll != 0 ? noise[0] : 0);
        w->unrest[1] = keep * w->unrest[1] + fresh * (w->p.jolt_pitch != 0 ? noise[1] : 0);
        pr += w->p.unrest_roll * w->unrest[0];
        pp += w->p.unrest_pitch * w->unrest[1];
    }
    if (w->p.wander_hz > 0) {
        const double keep = exp(-2 * PI * w->p.wander_hz * DT);
        w->wander = keep * w->wander + sqrt(1 - keep * keep) * (w->p.jolt_yaw != 0 ? noise[2] : 0);
        py += (w->p.wander_still + w->p.wander_roll * fabs(rolling(w))) * w->wander;
    }
    for (int i = 0; i < PUSHES; i++) {
        if (w->push[i].ticks > 0) {
            pr += w->push[i].roll; pp += w->push[i].pitch; py += w->push[i].yaw;
            w->push[i].ticks--;
        }
    }
    double hold = w->held || w->fallen ? 1.0 : 0.0, b0 = balance_roll(w);
    if (w->held && w->hands[0] > 0) {
        const double now[3] = {w->r + b0, w->th + w->p.pitch_balance, w->y};
        if (!w->gripped) { memcpy(w->grip, now, sizeof now); w->grip_x = w->x; }
        w->gripped = 1;
        hold = w->fallen ? 1.0 : 0.0;
        pr += hand(w, now[0] - w->grip[0], w->wr);
        /* F13: hands hold the body's top where it is, not its angle: a wheel that rolls forward under them tips the body back by what it rolled over the
           hands' height. (Only where the wheel rolls under them: hands_roll.) */
        const double under = w->hands_roll ? w->p.metres_per_count / HANDS_HEIGHT * 180 / PI : 0;
        pp += hand(w, now[1] - w->grip[1] + under * (w->x - w->grip_x), w->om + under * rolling(w) / DT);
        py += hand(w, now[2] - w->grip[2], w->wy);
    } else {
        w->gripped = 0;
    }
    if (w->block_a) { w->sa = 0; }
    if (w->block_b) { w->sb = 0; }
    const double stuck = w->block_c || (w->held == 1 && !(w->hands[0] > 0 && w->hands_roll)) ? 1.0 : 0.0, sa0 = w->sa, sb0 = w->sb;
    if (w->p.body_yaw >= 0) {
        full_step(w, ua, ub, uc, en, hold, pr, py, pp, stuck);
    } else {
        side_step(w, ua, ub, en, hold, pr, py);
        pitch_step(w, uc, hold, pp, stuck);
    }
    if (w->block_a) { w->sa = 0; }
    if (w->block_b) { w->sb = 0; }
    ring(w, ((w->sa - sa0) - (w->sb - sb0)) / DT);
    w->x += rolling(w);
    w->arc_now = soft_air(w) ? 0 : w->p.arc * rolling(w);
    w->y += w->arc_now;
    w->r += b0 - balance_roll(w);
    if (!w->fallen && (fabs(w->r) > 22 || fabs(w->th) > 22)) {
        w->fallen = 1;
        if (fabs(w->r) > 22) { w->lying_r = copysign(75.0, w->r); w->lying_th = w->th; }
        else { w->lying_r = w->r; w->lying_th = copysign(95.0, w->th); }
    }
    if (w->fallen) {
        w->r = w->lying_r; w->th = w->lying_th;
        w->wr = w->wy = w->om = 0;
    }
    const double speed[3] = {w->sa * 20, w->sb * 20, w->v};
    int32_t cnt[3];
    for (int k = 0; k < 3; k++) {
        w->frac[k] += speed[k];
        cnt[k] = (int32_t)nearbyint(w->frac[k]);
        w->frac[k] -= cnt[k];
    }
    sense(w, cnt, noise + 3, out);
}
