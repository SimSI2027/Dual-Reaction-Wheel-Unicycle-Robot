/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The data pack's plant (docs/research/data-pack/model/plant.py and dyn.py) and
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
} params_t;

typedef struct { double roll, pitch, yaw; int32_t ticks; } push_t;
#define PUSHES 8
#define LINE 12

typedef struct {
    params_t p;
    double sa, sb, r, wr, wy, y;            /* side */
    double th, om, v, ua, gap, vm, vb;      /* pitch */
    double x, arc_now;
    double line[LINE][3];
    double frac[3];
    push_t push[PUSHES];
    double lying_r, lying_th;
    double last_v, last_om, last_wr;        /* world.py: for the accelerations at the sensor */
    double floor;
    int32_t t, held, block_a, block_b, block_c, fallen; /* held: 0, 1 = on the floor, 2 = in the air */
} port_t;

int32_t port_size(void) { return (int32_t)sizeof(port_t); }
int32_t port_params(void) { return (int32_t)(sizeof(params_t) / sizeof(double)); }

static double sign(double x) { return x > 0 ? 1.0 : x < 0 ? -1.0 : 0.0; }
static double max(double a, double b) { return a > b ? a : b; }
static double clip(double x, double lo, double hi) { return x < lo ? lo : x > hi ? hi : x; }

static double fly(const fly_t *p, double s, double u, bool en, double h, double *acc)
{
    bool moving = fabs(s) > 1e-9;
    double d = moving ? sign(s) : sign(u), ud = u * d, sp = fabs(s);
    double m = ud >= 0 ? p->kw * max(ud - p->b * sp - p->c, 0) : -p->kb * max(-ud - p->cb, 0);
    double fr = en ? p->f : p->f0;
    if (!en) { m = 0; }
    double a = moving ? m - fr : max(m - fr, 0);
    double ns = d * max(sp + a * h, 0);
    *acc = (ns - s) / h;
    return ns;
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
        double drive = -P->kz * (aa + ab) + P->kyv * v + push_y;
        double cz = w->floor * P->cz / (1 + P->czv * fabs(v)), dz = w->floor * P->dz;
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

static void pitch_step(port_t *w, double u, double hold, double push, double block)
{
    const params_t *P = &w->p;
    double h = DT / 4, v = w->v;
    for (int i = 0; i < 4; i++) {
        w->ua += (u - w->ua) * h / max(P->ta, h);
        double ua = w->ua;
        double F = P->uc + max(P->us - P->uc, 0) * exp(-(v / P->vs) * (v / P->vs));
        bool slow = fabs(v) < .06, stick = slow && fabs(ua) < P->us;
        double s = slow ? sign(ua) : sign(v), a = (P->kv * (ua - s * F) - v) / P->tau;
        if (stick) { a = -v / h; }
        double nv = v + a * h;
        if (nv * v < 0 && fabs(ua) < P->us) { a = -v / h; }
        v = (v + a * h) * (1 - block);
        w->gap += v * h / DT;
        bool over = fabs(w->gap) > P->play / 2;
        double nvm = over ? v : w->vm * exp(-h / .05);
        w->gap = clip(w->gap, -P->play / 2, P->play / 2);
        double am = clip((nvm - w->vm) / h, -400, 400);
        w->vm += am * h;
        w->om = (w->om + (P->w2 * w->th + P->c * am + P->cv * w->vm + P->cu * ua / 1000 * (over ? 1 : 0) + push) * h) * (1 - hold);
        w->th += w->om * h;
    }
    w->v = v;
}

static void belt_step(port_t *w, double u, double hold, double push, double block)
{
    const params_t *P = &w->p;
    const double h = DT / 2, half = P->slack / 2;
    for (int i = 0; i < 2; i++) {
        w->ua += (u - w->ua) * (1 - exp(-h / max(P->ta, 1e-5)));
        double v = w->v, F = P->uc + max(P->us - P->uc, 0) * exp(-(v / P->vs) * (v / P->vs));
        bool slow = fabs(v) < .06, weak = fabs(w->ua) < P->us;
        double goal = P->kv * (w->ua - (slow ? sign(w->ua) : sign(v)) * F);
        double tau = P->tau * (fabs(w->gap) < half - 1e-9 ? P->free : 1.0);
        double nv = goal + (v - goal) * exp(-h / tau);
        w->v = (weak && (slow || nv * v < 0) ? 0.0 : nv) * (1 - block);
        w->vm = w->vm * exp(-h / P->coast) * (1 - block);
        w->gap += (w->v - w->vm) * h / DT;
        double over = (fabs(w->gap) > half ? w->gap - sign(w->gap) * half : 0.0) * (1 - block);
        w->vm += over * DT / h;
        w->gap = clip(w->gap, -half, half);
        double nvb = w->vb + (w->vm - w->vb) * (1 - exp(-h / max(P->stretch, 1e-5)));
        w->om = (w->om + (P->w2 * w->th + P->cv * nvb + push) * h + P->c * (nvb - w->vb)) * (1 - hold);
        w->vb = nvb;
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
    out[0] = w->r + balance_roll(w) + q->angle * n[0];
    out[1] = w->th + q->pitch_balance + q->angle * n[1];
    out[2] = w->y + q->angle * n[2];
    out[3] = nearbyint(w->wr / q->scale_roll * 16.4 + (1.0 + on * q->gyro_roll) * n[3]);
    out[4] = nearbyint(w->om / q->scale_pitch * 16.4 + (1.0 + on * q->ng) * n[4]);
    out[5] = nearbyint((w->wy + w->arc_now / DT) / q->scale_yaw * 16.4 + (1.0 + on * q->gyro_yaw) * n[5]);
    for (int i = 0; i < 3; i++) { out[6 + i] = cnt[i]; }
    out[15] = rolling(w); out[16] = w->om; out[17] = w->wr; out[18] = w->th; out[19] = w->r;

    /* world.py, World._imu() */
    double dv = (rolling(w) - w->last_v) / DT, dom = (w->om - w->last_om) / DT, dwr = (w->wr - w->last_wr) / DT;
    w->last_v = rolling(w); w->last_om = w->om; w->last_wr = w->wr;
    double forward = dv / DT * q->metres_per_count + q->height * (dom * PI / 180), sideways = q->height * (dwr * PI / 180);
    double r = out[0] * PI / 180, p = out[1] * PI / 180, sr = sin(r), cr = cos(r), sp = sin(p), cp = cos(p);
    double gr = out[3], gp = out[4], gy = out[5];
    const double gyro[3] = {gr * cp + gy * sp * cr, -gp + gy * sr, -gr * sp + gy * cp * cr};
    const double acc[3] = {sp * cr - cp * forward / G, sr - cr * sideways / G, cp * cr + sp * forward / G};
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

/* noise: 12 standard normals: the three jolts, then as in sense(). */
void port_step(port_t *w, double pwm_a, double pwm_b, double pwm_c, int32_t enabled, const double *noise, double *out)
{
    bool en = enabled != 0;
    w->t++;
    memmove(w->line[0], w->line[1], sizeof w->line - sizeof w->line[0]);
    w->line[LINE - 1][0] = en ? pwm_a : 0;
    w->line[LINE - 1][1] = en ? pwm_b : 0;
    w->line[LINE - 1][2] = en ? pwm_c : 0;
    double ua = delayed(w, w->p.lagf, 0), ub = delayed(w, w->p.lagf, 1), uc = -delayed(w, w->p.lag, 2);
    double pr = w->p.jolt_roll * noise[0], pp = w->p.jolt_pitch * noise[1], py = w->p.jolt_yaw * noise[2];
    for (int i = 0; i < PUSHES; i++) {
        if (w->push[i].ticks > 0) {
            pr += w->push[i].roll; pp += w->push[i].pitch; py += w->push[i].yaw;
            w->push[i].ticks--;
        }
    }
    double hold = w->held || w->fallen ? 1.0 : 0.0, b0 = balance_roll(w);
    if (w->block_a) { w->sa = 0; }
    if (w->block_b) { w->sb = 0; }
    side_step(w, ua, ub, en, hold, pr, py);
    if (w->block_a) { w->sa = 0; }
    if (w->block_b) { w->sb = 0; }
    (w->p.slack >= 0 ? belt_step : pitch_step)(w, uc, hold, pp, w->block_c || w->held == 1 ? 1.0 : 0.0);
    w->x += rolling(w);
    w->arc_now = w->p.arc * rolling(w);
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
