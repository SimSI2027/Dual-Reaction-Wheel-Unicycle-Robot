/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The live bench: the firmware's own C code (firmware/core, through tests/model/shim.c) around a simulated robot, in one library, so that a second of flight
 * takes a few milliseconds and any moment can be kept and flown again. Nothing here talks to a robot, and nothing in here is a control law.
 *
 * Two robots: kind 0 is algorithm/model.step1 with algorithm/robot_world.World around it (the fitted robot, with play or without), line by line in C:
 * compare.py holds the two against each other and must say 0. Kind 1 is the data pack's plant (tests/model/plant_port.c), the model before F23.
 */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define PI 3.14159265358979323846
#define DT 0.005
#define SUB 2
#define G 9.81
#define M 6.652e-5
#define R_WHEEL 0.033
#define MPS (M / DT)
#define DEG (PI / 180.0)
#define SENSOR_HEIGHT 0.165
#define METRES (PI * 0.066 / 3117)
#define ACCEL_NOISE 30.0
#define ONE_G 16384.0
#define DELAY_MOST 8
#define PUSHES 8

int32_t port_size(void);
void port_reset(void *w, const double *params, double floor, double roll, double pitch, const double *noise9, double *out);
void port_push(void *w, double roll, double pitch, double yaw, int32_t ticks);
void port_set(void *w, int32_t held, int32_t a, int32_t b, int32_t c, double floor);
void port_step(void *w, double a, double b, double c, int32_t enabled, const double *noise, double *out);
void port_sticks(void *w, double more, double period, double phase);
void sim_power_on(void);
void sim_box(int32_t *out);
void sim_tick(const int32_t *in, const uint8_t *rx, int32_t rx_len, int32_t *out, uint8_t *usb);
int32_t sim_fast_take(uint8_t *dst, int32_t max);

/* the numbers of model.py, in the order build.py's NAMES gives them */
typedef struct {
    double w2, c, rr, rr_reach, kv, tau, ta, fc, fs, u0, kq, coast, deg_per_count, w2r, kr, kz, kp, dz, zmax, lr, camber, lagf, rise_a, rise_b, play, share;
    double fa[8], fb[8];
} robot_t;

typedef struct { double th, om, v, ua, x, ph, wph, ps, wps, sa, sb, qa, qb, la, lb, z, zr, vw, gap, side; } state_t;

static struct {
    int32_t kind, held, quiet, whole;
    double newer, balance[2], tilt[2], cross[2], drive_strength, fly_strength;
    double volts, sag, lost;       /* 3.8.0 (F29): the battery at rest, the V it reads lower at the drive's full command, and the share of its speed the drive loses there beside
                                      that (its motor and its driver near their end); volts 0: no battery in this world (24 V, whatever is asked) */
    robot_t P;
    state_t s;
    double unrest[2], frac[3], previous[4], axle, above;
    struct { double r, p, y; int32_t ticks; } push[PUSHES];
    int32_t line[DELAY_MOST][6], encoders[3];
    double old_out[20], old[1024];
    uint64_t seed;
    double x, y, way;                  /* where the wheel stands on the floor, m, and what it has rolled, counts */
    uint8_t rx[64];
    /* 3.9.0 (F30): a sensor that warms. FLOWN, flight 13: 27.9 deg C at the first start, 30.9 after 377 s of running (still rising), 29.5 after 95 s lying, 31.1 after the
       next 460 s; the zero about the vertical went with it by 0.025 to 0.048 deg/s a degree (the drift of the two runs and their rests). warm: deg C above where it
       was switched on; it goes towards warm_on while the motors run and towards warm_off while they do not, with warm_tau s; zero_slope counts a degree; scale: the share
       the gyro's reading about the vertical is too large by. All 0: the bench as it was. */
    double warm, warm_on, warm_off, warm_tau, zero_slope, scale;
    int32_t rx_len, tick, joystick, fw[11], box[11];   /* joystick: the angle that is held (510: released), sent every 0.2 s as the app does */
} w;

/* THE ATTACK (a2): a thermometer that is stuck; a knock in flight that moves the gyro's zero about the vertical (counts), after so many ticks of running, in a drive; with a spike of so many g in the accelerometer */
static struct { int stuck, bumps; int32_t after; double knock, bump, jump; uint32_t flicker; } fault;
void live_fault(int stuck, double knock_deg_s, double after_s, double bump_g) { fault.stuck = stuck; fault.knock = 16.4 * knock_deg_s; fault.after = (int32_t)(after_s / DT); fault.bump = bump_g; if (knock_deg_s == 0.0) { fault.jump = 0.0; fault.bumps = 0; } }
static const double JOLT[3] = {6.0, 10.0, 10.0}, UNREST[3] = {8.0, 5.0, 2.5}, BIAS[3] = {12, -8, 5};
/* The gyro's noise a reading, in its counts (16.4 a deg/s). live_gyro(): as rough as flight 11's black boxes show it, about 15, 27 and 12 (F28). */
static double GYRO_NOISE[3] = {8.0, 3.0, 5.0};
void live_gyro(double roll, double pitch, double yaw) { GYRO_NOISE[0] = roll; GYRO_NOISE[1] = pitch; GYRO_NOISE[2] = yaw; }

static double sgn(double x) { return x > 0 ? 1.0 : x < 0 ? -1.0 : 0.0; }
static double least(double a, double b) { return a < b ? a : b; }
static double most(double a, double b) { return a > b ? a : b; }

static double uniform(void)
{
    w.seed ^= w.seed >> 12; w.seed ^= w.seed << 25; w.seed ^= w.seed >> 27;
    return ((double)((w.seed * 2685821657736338717ull) >> 11) + 0.5) / 9007199254740992.0;
}

static void draw(double *n, int count)
{
    for (int i = 0; i < count; i += 2) {
        const double size = sqrt(-2 * log(uniform())), way = 2 * PI * uniform();
        n[i] = size * cos(way);
        if (i + 1 < count) { n[i + 1] = size * sin(way); }
    }
}

/* ---- model.step1 ---- */

static double wheel(const double *p, double s, double u, bool on, double h, double *acc)
{
    const bool moving = fabs(s) > 1e-9;
    const double way = moving ? (s > 0 ? 1.0 : -1.0) : sgn(u), ud = u * way, sp = fabs(s);
    const double push = !on ? 0.0 : ud >= 0 ? p[0] * most(ud - p[1] * sp - p[2], 0.0) : -p[3] * most(-ud - p[4], 0.0);
    const double fr = on ? p[5] : p[6] + p[7] * sp, a = moving ? push - fr : most(push - fr, 0.0);
    const double ns = way * most(sp + a * h, 0.0);
    *acc = (ns - s) / h;
    return ns;
}

static double driver(double acts, double u, double rise)
{
    const double had = u * acts < 0 ? 0.0 : fabs(acts);
    return u != 0 ? copysign(least(fabs(u), had + rise), u) : 0.0;
}

static void step1(double u, double pwm_a, double pwm_b, bool on, const double push[3], bool block)
{
    const robot_t *P = &w.P;
    state_t s = w.s;
    const double h = DT / SUB;
    const double qa = driver(s.qa, on ? pwm_a : 0.0, P->rise_a), qb = driver(s.qb, on ? pwm_b : 0.0, P->rise_b), f = P->lagf;
    const double ca = f <= 1 ? (1 - f) * qa + f * s.la : s.la, cb = f <= 1 ? (1 - f) * qb + f * s.lb : s.lb;
    s.la = qa; s.lb = qb; s.qa = qa; s.qb = qb;
    const double uin = on ? u : 0.0, share = 1.0 - exp(-h / P->ta), r = P->share;
    const bool play = P->play > 0.0;
    for (int i = 0; i < SUB; i++) {
        s.ua += (uin - s.ua) * share;
        /* 3.8.0 (F29): a drive whose speed follows the voltage, and that gives less near its end. FLOWN, flight 12: 24 V standing, 21 to 23.4 V at full load; the wheel
           held 51 to 53 counts a tick at 6,000 and 55 to 59 at 7,000 (0.68 to 0.79 m/s), where this model without a battery holds 64 and 75 (fitted at light load). */
        const double du = copysign(most(fabs(s.ua) - P->u0, 0.0), s.ua) * (w.volts > 0.0 ? (w.volts - w.sag * fabs(s.ua) / 7200.0) / 24.0 * (1.0 - w.lost * fabs(s.ua) / 7200.0) : 1.0);
        const double force = (on ? (P->kv * du - s.v) / P->tau : -P->coast * s.v) - P->kq * s.th;
        const bool slow = fabs(s.v) < 0.05, held = slow && fabs(force) < P->fs;
        double way = 0.0, nv;
        if (held) { nv = 0.0; }
        else {
            way = slow ? (force > 0 ? 1.0 : -1.0) : s.v > 0 ? 1.0 : -1.0;
            nv = s.v + (force - P->fc * way) * h;
            if (nv * s.v < 0 && fabs(force) < P->fs) { nv = 0.0; }
        }
        if (block) { nv = 0.0; }
        double dv = (nv - s.v) / h, vr;
        if (play) {
            if (s.side != 0.0) {
                const double through = held || block ? force : (1.0 - r) * dv + P->fc * way;
                if (through * s.side < 0.0) { s.side = 0.0; }
                else { s.vw = nv; }
            }
            if (s.side == 0.0) {
                nv = s.v + force / r * h;
                double nw = block || fabs(s.vw) < 0.05 ? 0.0 : s.vw - copysign(least(fabs(s.vw), P->fc / (1.0 - r) * h), s.vw);
                s.gap += (nv - nw) * h / DT;
                if (fabs(s.gap) >= 0.5 * P->play) {
                    s.side = s.gap > 0.0 ? 1.0 : -1.0;
                    s.gap = 0.5 * P->play * s.side;
                    nv = nw = block ? 0.0 : r * nv + (1.0 - r) * nw;
                }
                dv = (nw - s.vw) / h;
                s.vw = nw;
            }
            s.v = nv;
            vr = s.vw;
        } else {
            s.v = nv;
            vr = nv;
        }
        s.zr = least(1.0, most(-1.0, s.zr + (vr + s.om / P->deg_per_count) * h / DT / P->rr_reach));
        s.om += (P->w2 * sin(s.th * DEG) / DEG + P->c * dv * cos(s.th * DEG) - P->rr * s.zr + push[1]) * h;
        s.th += s.om * h;
        s.x += vr * h / DT;
        double aa, ab;
        s.sa = wheel(P->fa, s.sa, ca, on, h, &aa);
        s.sb = wheel(P->fb, s.sb, cb, on, h, &ab);
        const double vm = vr * MPS;
        s.wph += (P->w2r * (sin(s.ph * DEG) - vm * s.wps * DEG / G * cos(s.ph * DEG)) / DEG + P->kr * (aa - ab) + push[0]) * h;
        s.ph += s.wph * h;
        s.z += ((s.wps - vm * (s.ph + P->camber) / R_WHEEL) - fabs(vm) * s.z / P->lr) * h;
        s.z = least(P->zmax, most(-P->zmax, s.z));
        s.wps += (-P->kz * (aa + ab) - P->kp * s.z - P->dz * s.wps + push[2]) * h;
        s.ps += s.wps * h;
    }
    w.s = s;
}

/* ---- the raw sensor: tests/model/world.raw_sensor with body.felt ---- */

typedef struct { double x, y, z; } v3;
static v3 cross(v3 a, v3 b) { return (v3){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static v3 add(v3 a, v3 b) { return (v3){a.x + b.x, a.y + b.y, a.z + b.z}; }
static v3 by(double k, v3 a) { return (v3){k * a.x, k * a.y, k * a.z}; }

static int32_t counts16(double x) { const double r = nearbyint(x); return (int32_t)(r < -32768 ? -32768 : r > 32767 ? 32767 : r); }

static void imu(const double *n, int32_t *out)
{
    const state_t *s = &w.s;
    const double v = (w.P.play > 0.0 ? s->vw : s->v) + s->om / w.P.deg_per_count, now[4] = {v, s->om, s->wph, s->wps};
    const double dv = (now[0] - w.previous[0]) / DT, dom = (now[1] - w.previous[1]) / DT, dwr = (now[2] - w.previous[2]) / DT, dwy = (now[3] - w.previous[3]) / DT;
    memcpy(w.previous, now, sizeof now);
    const double r = (s->ph + w.balance[0]) * DEG, p = (s->th + w.balance[1]) * DEG;
    const double gr = s->wph * 16.4 + GYRO_NOISE[0] * n[0], gp = s->om * 16.4 + GYRO_NOISE[1] * n[1], gy = s->wps * 16.4 + GYRO_NOISE[2] * n[2];
    const double sr = sin(r), cr = cos(r), sp = sin(p), cp = cos(p);
    const v3 up = {sp * cr, sr, cp * cr}, back = {cp, 0.0, -sp}, side = {0.0, -1.0, 0.0}, radius = {sp, 0.0, cp}, arm = {0.0, 0.0, w.above};
    const double wr = s->wph * DEG, wp = s->om * DEG, wy = s->wps * DEG, metres = METRES / DT, speed = metres * v, push = metres * dv;
    const v3 frame = add(by(wr, back), by(wy, up)), spin = add(frame, by(wp, side));
    const v3 frame_change = by(wr * wy, cross(up, back)), change = add(frame_change, by(wp, cross(frame, side)));
    v3 a = add(by(-push, back), by(-speed * wy, cross(up, back)));
    a = add(a, by(w.axle, add(cross(frame_change, radius), cross(frame, cross(frame, radius)))));
    a = add(a, add(cross(change, arm), cross(spin, cross(spin, arm))));
    const v3 whole = add(by(w.axle, radius), arm);
    a = add(a, add(by(dwr * DEG, cross(back, whole)), add(by(dom * DEG, cross(side, arm)), by(dwy * DEG, cross(up, whole)))));
    const double acc[3] = {a.x / G + up.x, a.y / G + up.y, a.z / G + up.z};
    const double tr = r - w.tilt[0] * DEG, tp = p - w.tilt[1] * DEG;
    const double about_z = -gr * sin(tp) + gy * cos(tp) * cos(tr), about_x = gr * cos(tp) + gy * sin(tp) * cos(tr), about_y = -gp + gy * sin(tr);
    const double gyro[3] = {about_x + w.cross[0] * about_z, about_y + w.cross[1] * about_z, about_z - w.cross[0] * about_x - w.cross[1] * about_y};
    for (int i = 0; i < 3; i++) {
        out[i] = counts16((i == 2 ? 1.0 + w.scale : 1.0) * gyro[i] + BIAS[i] + (i == 2 ? w.zero_slope * w.warm + fault.jump : 0.0));
        out[3 + i] = counts16((acc[i] + (fault.bumps > 0 && i < 2 ? fault.bump : 0.0)) * ONE_G + ACCEL_NOISE * n[3 + i]);
    }
}

/* ---- robot_world.World ---- */

int32_t live_params(void) { return (int32_t)(sizeof(robot_t) / sizeof(double)); }

/* kind 0: params as robot_t; world: balance 2, tilt 2, cross 2, axle and the sensor's height above it. noise: 6 normals, or NULL. */
void live_reset(int32_t kind, const double *params, const double *world, double roll, double pitch, double delay, uint32_t seed, int32_t quiet, const double *noise)
{
    double n[12];
    memset(&w, 0, sizeof w);
    w.kind = kind;
    w.quiet = quiet;
    w.seed = 0x9E3779B97F4A7C15ull ^ ((uint64_t)seed << 17) ^ seed;
    for (int i = 0; i < 8; i++) { (void)uniform(); }
    w.whole = (int32_t)ceil(delay);
    w.newer = w.whole - delay;
    w.held = 1;
    w.joystick = 510;
    w.drive_strength = w.fly_strength = 1.0;
    draw(n, 12);
    if (kind == 0) {
        memcpy(&w.P, params, sizeof w.P);
        memcpy(w.balance, world, 2 * sizeof(double));
        memcpy(w.tilt, world + 2, 2 * sizeof(double));
        memcpy(w.cross, world + 4, 2 * sizeof(double));
        w.axle = world[6];
        w.above = SENSOR_HEIGHT - w.axle;
        w.s.ph = roll - w.balance[0];
        w.s.th = pitch - w.balance[1];
        imu(noise ? noise : n, w.line[0]);
    } else {
        memcpy(w.balance, world, 2 * sizeof(double));
        port_reset(w.old, params, 1.0, roll, pitch, noise ? noise : n, w.old_out);
        port_set(w.old, 1, 0, 0, 0, 1.0);
        for (int i = 0; i < 6; i++) { w.line[0][i] = (int32_t)w.old_out[9 + i]; }
    }
    for (int i = 1; i <= w.whole; i++) { memcpy(w.line[i], w.line[0], sizeof w.line[0]); }
}

void live_sticks(double more, double period, double phase) { if (w.kind) { port_sticks(w.old, more, period, phase); } }
void live_strength(double fly, double drive) { w.fly_strength = fly; w.drive_strength = drive; }
/* 3.8.0 (F29): a battery of so many V at rest that reads `sag` V lower at the drive's full command (the firmware reads it so), and a drive that loses the share
   `lost` of its speed there beside that. volts 0: none */
void live_battery(double volts, double sag, double lost) { w.volts = volts; w.sag = sag; w.lost = lost; }
void live_warm(double warm_on, double warm_off, double tau, double zero_deg_s_a_degree, double scale)
{
    w.warm_on = warm_on; w.warm_off = warm_off; w.warm_tau = tau; w.zero_slope = 16.4 * zero_deg_s_a_degree; w.scale = scale;
}
/* The robot is taken up and set down again at its start, so many deg askew (the next run of a flight): the wheel stands where it stood at power-on. */
void live_set_down(double x, double y, double yaw_deg, double roll, double pitch)
{
    w.x = x; w.y = y; w.s.ps = yaw_deg; w.s.ph = roll - w.balance[0]; w.s.th = pitch - w.balance[1];
    w.s.om = w.s.wph = w.s.wps = w.s.z = w.s.v = w.s.vw = w.s.sa = w.s.sb = 0.0;
    w.held = 1;
}
void live_hold(int32_t held) { w.held = held; if (w.kind) { port_set(w.old, held, 0, 0, 0, 1.0); } }

void live_push(double roll, double pitch, double yaw, int32_t ticks)
{
    if (w.kind) { port_push(w.old, roll, pitch, yaw, ticks); return; }
    for (int i = 0; i < PUSHES; i++) {
        if (w.push[i].ticks <= 0) { w.push[i].r = roll; w.push[i].p = pitch; w.push[i].y = yaw; w.push[i].ticks = ticks; return; }
    }
}

/* The robot is put into a state from outside, in mid-flight (the map of the edge): lean, tipping rate, deg and deg/s; wheels in units; the drive in counts a tick. */
void live_put(double ph, double wph, double th, double om, double sa, double sb, double v)
{
    if (w.kind) { return; }
    w.s.ph = ph; w.s.wph = wph; w.s.th = th; w.s.om = om; w.s.sa = sa; w.s.sb = sb; w.s.v = w.s.vw = v;
}

void live_state(double *out) { memcpy(out, &w.s, sizeof w.s); }

/* noise: 11 normals of the step (the last 5 unused, as World draws them) and 11 of the sensor; for the old plant 12 in all. */
void live_world_step(int32_t fly_a, int32_t fly_b, int32_t drive, int32_t enable, const double *noise)
{
    fly_a = (int32_t)nearbyint(fly_a * w.fly_strength); fly_b = (int32_t)nearbyint(fly_b * w.fly_strength); drive = (int32_t)nearbyint(drive * w.drive_strength);
    int32_t now[6];
    if (w.kind) {
        port_step(w.old, fly_a, fly_b, drive, enable, noise, w.old_out);
        for (int i = 0; i < 6; i++) { now[i] = (int32_t)w.old_out[9 + i]; }
        for (int i = 0; i < 3; i++) { w.encoders[i] = (int32_t)w.old_out[6 + i]; }
    } else {
        double push[3] = {0, 0, 0};
        if (!w.quiet) {
            const double keep = exp(-2 * PI * UNREST[2] * DT), fresh = sqrt(1 - keep * keep);
            w.unrest[0] = keep * w.unrest[0] + fresh * noise[6];
            w.unrest[1] = keep * w.unrest[1] + fresh * noise[7];
            push[0] = JOLT[0] * noise[6] + UNREST[0] * w.unrest[0];
            push[1] = JOLT[1] * noise[7] + UNREST[1] * w.unrest[1];
            push[2] = JOLT[2] * noise[8];
        }
        for (int i = 0; i < PUSHES; i++) {
            if (w.push[i].ticks > 0) { push[0] += w.push[i].r; push[1] += w.push[i].p; push[2] += w.push[i].y; w.push[i].ticks--; }
        }
        const double th = w.s.th, ph = w.s.ph, ps = w.s.ps;
        step1(-(double)drive, fly_a, fly_b, enable != 0, push, w.held != 0);
        if (w.held) { w.s.th = th; w.s.ph = ph; w.s.ps = ps; w.s.om = w.s.wph = w.s.wps = w.s.z = 0.0; }
        const double v[3] = {w.s.sa * 20, w.s.sb * 20, w.s.v};
        for (int k = 0; k < 3; k++) {
            w.frac[k] += v[k];
            const double c = nearbyint(w.frac[k]);
            w.frac[k] -= c;
            w.encoders[k] = (int32_t)c;
        }
        imu(noise + 11, now);
    }
    for (int i = 0; i < w.whole; i++) { memcpy(w.line[i], w.line[i + 1], sizeof w.line[0]); }
    memcpy(w.line[w.whole], now, sizeof now);
}

/* what the firmware reads now: six raw sensor counts, three encoder counts */
void live_sensors(int32_t *out)
{
    for (int i = 0; i < 6; i++) {
        out[i] = w.newer != 0.0 ? (int32_t)nearbyint(w.line[0][i] + w.newer * (w.line[1][i] - w.line[0][i])) : w.line[0][i];
    }
    memcpy(out + 6, w.encoders, sizeof w.encoders);
}

/* ---- the firmware around it: tests/model/scenario.play's loop ---- */

void live_power_on(void) { sim_power_on(); }

int32_t live_send(const uint8_t *bytes, int32_t n)
{
    if (w.rx_len + n > (int32_t)sizeof w.rx) { return 0; }
    memcpy(w.rx + w.rx_len, bytes, (size_t)n);
    w.rx_len += n;
    return 1;
}

static void stick(void)
{
    const int32_t angle = w.joystick, a = angle > 255 ? 255 : angle;
    const uint8_t f[6] = {0x79, 0x64, (uint8_t)a, (uint8_t)(angle - a), 0x0A, 0x0D};
    (void)live_send(f, 6);
}

/* the stick from now on: 270 forward, 90 back, 180 left, 0 right, 510 released; sent at once and then every 0.2 s. Less than 0: nothing is sent from now on, the link is lost */
void live_stick(int32_t angle) { w.joystick = angle; if (angle >= 0) { stick(); } }

#define COLUMNS 28
int32_t live_columns(void) { return COLUMNS; }

/* n ticks; one row of COLUMNS a tick into log (or NULL). Returns the ticks made: fewer once it lies (more than 60 deg) or the motors went off after a run. */
int32_t live_run(int32_t n, double *log)
{
    for (int32_t t = 0; t < n; t++) {
        double noise[24];
        int32_t in[15] = {0};
        uint8_t usb[64], fast[156];
        if (w.tick % 40 == 0 && w.rx_len == 0 && w.joystick >= 0) { stick(); }
        live_sensors(in);
        if (w.warm_tau > 0.0) { w.warm += ((w.fw[3] ? w.warm_on : w.warm_off) - w.warm) * DT / w.warm_tau; }
        /* (F32: a live thermometer flickers. 340 counts a degree; its noise is taken as two counts either way, from a generator of its own so that nothing else a
           simulated run draws moves. A stuck one reads the very same. How the real sensor flickers is not known: note 38 tells it.) */
        fault.flicker = fault.flicker * 1103515245u + 12345u;
        in[14] = (w.warm_tau > 0.0 ? (int32_t)nearbyint(340.0 * (25.0 + (fault.stuck ? 0.0 : w.warm) - 36.53)) : 0) + (fault.stuck ? 0 : (int32_t)((fault.flicker >> 16) % 5u) - 2);
        if (fault.bumps > 0) { fault.bumps--; }
        if (fault.after > 0 && w.fw[3] && (fault.after > 1 || fabs(w.s.v) > 10.0) && --fault.after == 0) { fault.jump += fault.knock; fault.bumps = 3; }
        in[9] = w.volts > 0.0 ? (int32_t)(1000.0 * (w.volts - w.sag * fabs(w.s.ua) / 7200.0)) : 24000; in[10] = 1; in[11] = 1700;
        const int32_t was_on = w.fw[3], len = w.rx_len < 32 ? w.rx_len : 32;
        uint8_t rx[32];
        memcpy(rx, w.rx, (size_t)len);
        memmove(w.rx, w.rx + len, (size_t)(w.rx_len - len));
        w.rx_len -= len;
        sim_tick(in, rx, len, w.fw, usb);
        while (sim_fast_take(fast, (int32_t)sizeof fast) > 0) { }
        sim_box(w.box);
        draw(noise, 24);
        live_world_step(w.fw[0], w.fw[1], w.fw[2], w.fw[3], noise);
        w.tick++;
        const double yaw = (w.kind ? w.old_out[2] : w.s.ps) * DEG, rolled = w.kind ? w.old_out[15] : w.P.play > 0.0 ? w.s.vw : w.s.v;
        w.x += rolled * M * cos(yaw);
        w.y += rolled * M * sin(yaw);
        w.way += rolled;
        const double ph = w.kind ? w.old_out[19] : w.s.ph, th = w.kind ? w.old_out[18] : w.s.th;
        if (log) {
            const double row[COLUMNS] = {ph, th, yaw / DEG, w.kind ? w.old_out[17] : w.s.wph, w.kind ? w.old_out[16] : w.s.om, w.kind ? 0.0 : w.s.wps,
                                         w.kind ? w.encoders[0] / 20.0 : w.s.sa, w.kind ? w.encoders[1] / 20.0 : w.s.sb, rolled, w.way, w.x, w.y,
                                         w.fw[0], w.fw[1], w.fw[2], w.fw[3], w.fw[5], w.fw[6], w.box[0], w.box[1], w.box[3], w.box[4], w.box[5],
                                         w.fw[9] / 100.0, w.fw[10] / 100.0, w.encoders[2], w.box[8], w.box[10]};
            memcpy(log + (size_t)t * COLUMNS, row, sizeof row);
        }
        if (fabs(ph) > 60.0 || fabs(th) > 60.0 || (was_on && !w.fw[3])) { return t + 1; }
    }
    return n;
}
