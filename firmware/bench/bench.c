/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "bench.h"

#include <string.h>

#include "bench_delay.h"

#define OPEN            (-99)
#define POSE_TICKS      200
#define LEAD_TICKS      20      /* motors off, everything must be still */
#define TAIL_TICKS      20
#define ROWS            (LEAD_TICKS + BENCH_TICKS_MOST + TAIL_TICKS)
#define REST_TICKS      200     /* between two pushes */
#define READY_TICKS     2000    /* 10 s to confirm */
#define STILL_FLY       20      /* counts a tick: 1 unit */
#define STILL_GYRO      330     /* 20 deg/s */
#define END_FLY         600     /* 30 units */
#define END_DRIVE       15
#define END_GYRO        1640    /* 100 deg/s */
#define FULL_TURN       4096    /* of a reaction wheel, as its encoder is quoted */
#define ONE_G           16384
#define POWERED_MV      12000   /* below this only USB feeds the board */
#define DELAY_GOOD      20      /* half ms: 10 ms. The recorded robot's gyro was 9.5 ms behind its wheels (S7-LOG) */
#define DELAY_PULSES    8
#define DELAY_PERCENT   60

/* ---- text, no printf ---- */

#define RING 2048u
typedef struct { uint8_t data[RING]; uint16_t from, len; } ring_t;
static ring_t usb, bt;
typedef struct { char text[BENCH_LINE_MAX]; int len; } line_t;

static void put(line_t *l, const char *s)
{
    while (*s != '\0' && l->len < BENCH_LINE_MAX) { l->text[l->len++] = *s++; }
}

static void put_int(line_t *l, int32_t v)
{
    char digits[12];
    int n = 11;
    uint32_t size = v < 0 ? 0u - (uint32_t)v : (uint32_t)v;
    digits[n] = '\0';
    do {
        digits[--n] = (char)('0' + size % 10u);
        size /= 10u;
    } while (size != 0u);
    if (v < 0) { digits[--n] = '-'; }
    put(l, digits + n);
}

static void put_tenths(line_t *l, int32_t v)
{
    if (v < 0) { put(l, "-"); v = -v; }
    put_int(l, v / 10);
    put(l, ".");
    put_int(l, v % 10);
}

/* A whole line or nothing. */
static void queue(ring_t *r, const line_t *l)
{
    if (RING - r->len < (unsigned)l->len + 2u) { return; }
    for (int i = 0; i < l->len + 2; i++) {
        const char c = i < l->len ? l->text[i] : i == l->len ? '\r' : '\n';
        r->data[(r->from + r->len) % RING] = (uint8_t)c;
        r->len++;
    }
}

static void say(const line_t *l)
{
    queue(&usb, l);
    queue(&bt, l);
}

static void tell(const char *s)
{
    line_t l = {.len = 0};
    put(&l, s);
    say(&l);
}

static void drain(ring_t *r, bool (*send)(const uint8_t *, uint16_t))
{
    uint16_t n = (uint16_t)(RING - r->from);
    if (n > r->len) { n = r->len; }
    if (n > 64u) { n = 64u; }
    if (n != 0u && send(r->data + r->from, n)) {
        r->from = (uint16_t)((r->from + n) % RING);
        r->len = (uint16_t)(r->len - n);
    }
}

/* ---- state ---- */

typedef enum { IDLE, READY, LEAD, ON, TAIL, DONE } phase_t;
typedef enum { END_TIME, END_STOP, END_MOVED, END_SENSOR, END_FAST, END_TURNING } end_t;
static const char *const END_TEXT[] = {"its time was over", "stopped by a received key", "not started, something was moving",
                                       "the sensor was silent", "the wheel got too fast", "the body turned too fast"};

static bench_start_t start;
static volatile phase_t phase;
static end_t ended;
static bench_motor_t push;
static int push_ticks, at, on_ticks, rest, ready_left, code;
static uint32_t tick;
static bench_row_t rows[ROWS];
static int n_rows, trace_next;

static bench_in_t now;             /* the last tick's, without the received bytes */
static int32_t way[3];             /* counts since "zero" */
static struct { uint32_t ticks, missed; uint16_t took, gap_least, gap_most, edges_at; } seen;

static char typed[32];
static uint8_t typed_len;
static volatile bool typed_ready;

static volatile int pose_left;     /* 1: all samples are in, the loop may judge */
static char pose_name;
static int32_t pose_sum[3];
static bool pose_moved;

static struct {                    /* what board_config.h wants to know */
    int fly_enable, dir[2], ch1, sign[3], per_turn, fly_a_timer;
    int up_axis, up_sign, roll_axis, roll_sign, pitch_axis, pitch_sign;
} found;
static const int NOTHING_FOUND = OPEN;
static int tried;                  /* the enable level of the reaction wheels to try, or OPEN */
static int drive_most;
static bench_delay_t delay;
static uint32_t last_usb, last_bt;

static void forget_poses(void)
{
    found.up_axis = found.up_sign = found.roll_axis = found.roll_sign = found.pitch_axis = found.pitch_sign = NOTHING_FOUND;
}

void bench_init(const bench_start_t *s)
{
    start = *s;
    phase = IDLE;
    push = (bench_motor_t){BENCH_NONE, false, 0, 0};
    rest = REST_TICKS;
    trace_next = n_rows = at = on_ticks = push_ticks = ready_left = code = 0;
    tick = last_usb = last_bt = 0;
    memset(&now, 0, sizeof now);
    memset(way, 0, sizeof way);
    memset(&seen, 0, sizeof seen);
    seen.gap_least = 0xFFFF;
    memset(&usb, 0, sizeof usb);
    memset(&bt, 0, sizeof bt);
    memset(&delay, 0, sizeof delay);
    typed_len = 0;
    typed_ready = false;
    pose_left = 0;
    found.fly_enable = found.dir[0] = found.dir[1] = found.ch1 = found.per_turn = found.fly_a_timer = NOTHING_FOUND;
    found.sign[0] = found.sign[1] = found.sign[2] = NOTHING_FOUND;
    forget_poses();
    tried = OPEN;
    drive_most = BENCH_DRIVE_LEAST;
    tell(start.motors ? "BENCH, build PUSH: single short pushes by command. It cannot balance. ? = help"
                      : "BENCH, build LOOK: no motor code in it. ? = help");
    if (!start.sensor_ok) { tell("FAULT: the angle sensor does not answer"); }
    if (!start.clock_ok) { tell("FAULT: the crystal is not 8 MHz; running on the internal clock"); }
    if (start.by_watchdog) { tell("The watchdog reset this program: no pushes until it was switched off and on"); }
}

static int size(int v) { return v < 0 ? -v : v; }

/* ---- the tick ---- */

static bool still(const bench_in_t *in)
{
    bool ok = in->sample && size(in->turned[BENCH_A]) <= STILL_FLY && size(in->turned[BENCH_B]) <= STILL_FLY
              && size(in->turned[BENCH_DRIVE]) <= 1;
    for (int i = 0; i < 3; i++) { ok = ok && size(in->gyro[i]) < STILL_GYRO; }
    return ok;
}

static void finish(end_t why)
{
    ended = why;
    phase = on_ticks == 0 ? DONE : TAIL; /* nothing was switched on: nothing to watch run out */
    at = rest = 0;
}

static bool key_in(const bench_in_t *in)
{
    for (int i = 0; i < in->rx_len; i++) {
        if (phase == ON || (in->rx[i] != '\r' && in->rx[i] != '\n')) { return true; } /* the end of the "go" line may still be arriving */
    }
    return false;
}

static void step_push(const bench_in_t *in)
{
    if (phase == READY && --ready_left <= 0) { phase = IDLE; }
    if (phase != LEAD && phase != ON && phase != TAIL) { return; }
    if (n_rows < ROWS) {
        memcpy(rows[n_rows].gyro, in->gyro, sizeof in->gyro);
        memcpy(rows[n_rows].turned, in->turned, sizeof in->turned);
        n_rows++;
    }
    if (phase == TAIL) {
        if (++at >= TAIL_TICKS) { phase = DONE; }
        return;
    }
    if (key_in(in)) { finish(END_STOP); return; }
    if (phase == LEAD) {
        if (!still(in)) { finish(END_MOVED); return; }
        if (++at < LEAD_TICKS) { return; }
        phase = ON;
    }
    if (on_ticks >= push_ticks || on_ticks >= BENCH_TICKS_MOST) { finish(END_TIME); return; }
    if (!in->sample) { finish(END_SENSOR); return; }
    if (size(in->turned[BENCH_A]) > END_FLY || size(in->turned[BENCH_B]) > END_FLY || size(in->turned[BENCH_DRIVE]) > END_DRIVE) {
        finish(END_FAST);
        return;
    }
    if (size(in->gyro[0]) > END_GYRO || size(in->gyro[1]) > END_GYRO || size(in->gyro[2]) > END_GYRO) { finish(END_TURNING); return; }
    on_ticks++;
}

void bench_tick(const bench_in_t *in, bench_motor_t *out)
{
    tick++;
    for (int i = 0; i < 3; i++) { way[i] += in->turned[i]; }
    seen.ticks++;
    if (!in->sample) { seen.missed++; }
    if (in->took_us > seen.took) { seen.took = in->took_us; }
    if (in->gap_us > seen.gap_most) { seen.gap_most = in->gap_us; }
    if (in->gap_us < seen.gap_least) { seen.gap_least = in->gap_us; }
    if (rest < REST_TICKS) { rest++; }

    step_push(in);

    if (pose_left > 1) {
        for (int i = 0; i < 3; i++) {
            pose_sum[i] += in->accel[i];
            pose_moved = pose_moved || size(in->gyro[i]) > STILL_GYRO;
        }
        pose_moved = pose_moved || !in->sample;
        pose_left = pose_left - 1;
    }
    for (int i = 0; i < in->rx_len && !typed_ready; i++) { /* a line nobody has read yet is kept, what follows it is lost */
        const char c = (char)in->rx[i];
        if (c == '\r' || c == '\n' || c == ';') { typed_ready = typed_len > 0u; }
        else if (typed_len < sizeof typed - 1u) { typed[typed_len++] = (char)(c >= 'A' && c <= 'Z' ? c + 32 : c); }
        else { typed_len = 0; }
    }
    now = *in;
    now.rx = 0;
    now.rx_len = 0;
    *out = push;
    if (phase != ON) {
        out->which = BENCH_NONE;
        out->power = 0;
    }
}

/* ---- the main loop: values found ---- */

static void define(const char *name, int value)
{
    line_t l = {.len = 0};
    put(&l, "#define BOARD_");
    put(&l, name);
    put(&l, " ");
    if (value == OPEN) {
        put(&l, "BOARD_OPEN");
    } else if (value < 0) {
        put(&l, "(");
        put_int(&l, value);
        put(&l, ")");
    } else {
        put_int(&l, value);
    }
    say(&l);
}

static void all_values(void)
{
    if (found.fly_a_timer != OPEN) { define("FLY_A_ENCODER_TIMER", found.fly_a_timer); }
    define("FLY_ENABLE_ACTIVE", found.fly_enable);
    define("FLY_A_DIR_POSITIVE", found.dir[BENCH_A]);
    define("FLY_B_DIR_POSITIVE", found.dir[BENCH_B]);
    define("DRIVE_FWD_IS_CH1", found.ch1);
    define("FLY_A_ENCODER_SIGN", found.sign[BENCH_A]);
    define("FLY_B_ENCODER_SIGN", found.sign[BENCH_B]);
    define("DRIVE_ENCODER_SIGN", found.sign[BENCH_DRIVE]);
    define("DRIVE_COUNTS_PER_TURN", found.per_turn);
    define("IMU_ROLL_AXIS", found.roll_axis);
    define("IMU_ROLL_SIGN", found.roll_sign);
    define("IMU_PITCH_AXIS", found.pitch_axis);
    define("IMU_PITCH_SIGN", found.pitch_sign);
    tell("By ruler: BOARD_WHEEL_RADIUS_MM, BOARD_IMU_HEIGHT_MM");
}

static void judge_upright(const int32_t mean[3])
{
    int most = 0;
    for (int i = 1; i < 3; i++) { if (size(mean[i]) > size(mean[most])) { most = i; } }
    if (size(mean[most]) < ONE_G * 9 / 10) { tell("No sensor axis points up or down. Hold it upright and repeat"); return; }
    forget_poses();
    found.up_axis = most;
    found.up_sign = mean[most] > 0 ? 1 : -1;
    tell("Upright noted. Now lean it 30 to 60 degrees towards the mark FORWARD and send: forward");
}

/* The last pose's mean, against the body axes of core/attitude.c: x backward, y right, z up. */
static void judge_pose(void)
{
    int32_t mean[3];
    for (int i = 0; i < 3; i++) { mean[i] = pose_sum[i] / POSE_TICKS; }
    if (pose_moved) { tell("It moved: hold it still for a second and repeat"); return; }
    if (pose_name == 'u') { judge_upright(mean); return; }
    if (found.up_axis == OPEN) { tell("First hold it upright and send: up"); return; }
    int most = (found.up_axis + 1) % 3, next = (found.up_axis + 2) % 3;
    if (size(mean[next]) > size(mean[most])) { const int swap = most; most = next; next = swap; }
    if (size(mean[most]) < ONE_G * 4 / 10 || size(mean[most]) < 3 * size(mean[next])) {
        tell("Not clear. Lean it further, and only that way, and repeat");
        return;
    }
    if (pose_name == 'f') {
        found.roll_axis = most;
        found.roll_sign = mean[most] > 0 ? 1 : -1;
    } else {
        found.pitch_axis = most;
        found.pitch_sign = mean[most] > 0 ? -1 : 1;
    }
    if (found.roll_axis == OPEN) { tell("Left noted. Now lean it towards the mark FORWARD and send: forward"); return; }
    if (found.pitch_axis == OPEN) { tell("Forward noted. Now lean it the same way towards the mark LEFT and send: left"); return; }
    /* Both frames are right-handed: the two axes found decide where the third points, and it was seen pointing there. */
    const bool even = (found.roll_axis + 1) % 3 == found.pitch_axis;
    if (found.roll_axis == found.pitch_axis || -found.roll_sign * found.pitch_sign * (even ? 1 : -1) != found.up_sign) {
        forget_poses();
        tell("The three poses contradict each other: check the marks and begin again with: up");
        return;
    }
    define("IMU_ROLL_AXIS", found.roll_axis);
    define("IMU_ROLL_SIGN", found.roll_sign);
    define("IMU_PITCH_AXIS", found.pitch_axis);
    define("IMU_PITCH_SIGN", found.pitch_sign);
}

static void judge_turn(int wheel)
{
    const int32_t own = way[wheel], other = way[1 - wheel];
    if (size(own) >= FULL_TURN / 4 && size(own) > 4 * size(other)) {
        found.sign[wheel] = own > 0 ? 1 : -1;
        define(wheel == BENCH_A ? "FLY_A_ENCODER_SIGN" : "FLY_B_ENCODER_SIGN", found.sign[wheel]);
    } else if (size(other) >= FULL_TURN / 4 && size(other) > 4 * size(own)) {
        tell("The OTHER encoder counted. Was it really this wheel? If so the two are swapped on this board: stop here and report it");
        found.fly_a_timer = 5;
    } else {
        tell("Too little, or both turned. Send zero, then turn only this wheel one full turn along its arrow");
    }
}

static void judge_roll(int turns)
{
    const int32_t c = way[BENCH_DRIVE];
    if (turns < 1 || turns > 20) { tell("roll 1 to 20: how many full turns the drive wheel made since zero"); return; }
    if (size(c) < 100 * turns) { tell("The drive encoder hardly counted: send zero, roll it FORWARD, repeat"); return; }
    found.sign[BENCH_DRIVE] = c > 0 ? 1 : -1;
    found.per_turn = (size(c) + turns / 2) / turns;
    define("DRIVE_ENCODER_SIGN", found.sign[BENCH_DRIVE]);
    define("DRIVE_COUNTS_PER_TURN", found.per_turn);
}

static void look_for_eeprom(void)
{
    line_t l = {.len = 0};
    uint8_t data[16];
    int answers = 0;
    bool ours = false, blank = true, read = true;
    for (uint8_t a = 0x50; a <= 0x57u; a++) {
        if (bench_eeprom_read(a, 0, 0, 0) != 0) { continue; }
        if (answers++ == 0) { put(&l, "EEPROM answers at"); }
        put(&l, " ");
        put_int(&l, a);
        ours = ours || a == 0x50u;
    }
    if (answers == 0) { tell("No EEPROM answers: the firmware will run on built-in settings and cannot save"); return; }
    put(&l, " (the firmware expects 80)");
    say(&l);
    if (!ours) { return; }
    for (uint16_t from = 96; from < 224u; from = (uint16_t)(from + sizeof data)) { /* the firmware's two records (06-storage) */
        read = read && bench_eeprom_read(0x50, from, data, sizeof data) == 0;
        for (unsigned i = 0; i < sizeof data; i++) { blank = blank && data[i] == 0xFFu; }
    }
    tell(!read ? "But reading bytes 96 to 223 fails"
         : blank ? "Bytes 96 to 223 are blank. Nothing was written"
                 : "Bytes 96 to 223 hold data. Nothing was written");
}

static void statistics(void)
{
    line_t l = {.len = 0};
    put(&l, "steps "); put_int(&l, (int32_t)seen.ticks);
    put(&l, ", missed samples "); put_int(&l, (int32_t)seen.missed);
    put(&l, ", false edges "); put_int(&l, (uint16_t)(now.false_edges - seen.edges_at));
    put(&l, ", from step to step "); put_int(&l, seen.gap_least);
    put(&l, " to "); put_int(&l, seen.gap_most);
    put(&l, " us");
    say(&l);
    l.len = 0;
    put(&l, "longest step of this program "); put_int(&l, seen.took);
    put(&l, " us");
    say(&l);
}

static void tell_delay(void)
{
    const bench_delay_result_t r = bench_delay_result(&delay);
    line_t l = {.len = 0};
    if (r.pulses == 0) { tell("No push of a reaction wheel yet"); return; }
    put(&l, "The gyro is "); put_tenths(&l, r.half_ms * 5);
    put(&l, " ms behind the wheel ("); put_int(&l, r.pulses);
    put(&l, " pushes, fit "); put_int(&l, r.percent);
    put(&l, " %)");
    say(&l);
    if (r.percent < DELAY_PERCENT) { tell("The fit is too poor: the body must be free to rock a little. Send delay clear, then repeat the pushes"); }
    else if (r.pulses < DELAY_PULSES) { tell("It counts from eight pushes on"); }
    else if (r.half_ms <= DELAY_GOOD) { tell("GOOD: at most 10 ms"); }
    else { tell("TOO LATE: more than 10 ms. Do not go on to the balance firmware"); }
}

/* ---- pushes ---- */

static void judge_push(void)
{
    const int w = (int)push.which;
    const bool fly = w != BENCH_DRIVE;
    int32_t own = 0, other = 0;
    line_t l = {.len = 0};
    put(&l, "Push over: ");
    put(&l, END_TEXT[ended]);
    if (on_ticks == 0) { say(&l); return; }
    for (int k = LEAD_TICKS; k < n_rows; k++) {
        own += rows[k].turned[w];
        if (fly) { other += rows[k].turned[1 - w]; }
    }
    put(&l, ", "); put_int(&l, on_ticks * 5);
    put(&l, " ms, encoder "); put_int(&l, own);
    say(&l);
    if (now.battery_mv < POWERED_MV) { tell("The battery is off: this was a dry run and says nothing"); return; }
    if (!fly && push.power > drive_most) { drive_most = push.power; } /* only a push that really ran is a step upward */
    if (fly && size(other) > FULL_TURN / 8 && size(other) > 4 * size(own)) { tell("The OTHER wheel's encoder counted. Stop here and report it"); return; }
    if (size(own) < (fly ? FULL_TURN / 8 : 10)) {
        tell(fly ? "It did not turn. Try the other level: enable 0 or enable 1" : "It did not turn. Send the same with 100 more, at most 800");
        return;
    }
    if (fly) {
        found.fly_enable = push.fly_enable;
        define("FLY_ENABLE_ACTIVE", found.fly_enable);
        bench_delay_add(&delay, rows, n_rows, LEAD_TICKS, w);
    }
    if (found.sign[w] == OPEN) { tell("It turns. Its encoder's sign is missing for the direction: do the hand turns, then push again"); return; }
    const bool positive = own * found.sign[w] > 0;
    if (fly) {
        found.dir[w] = positive == push.side ? 1 : 0;
        define(w == BENCH_A ? "FLY_A_DIR_POSITIVE" : "FLY_B_DIR_POSITIVE", found.dir[w]);
    } else {
        found.ch1 = positive == push.side ? 1 : 0;
        define("DRIVE_FWD_IS_CH1", found.ch1);
    }
}

static void prepare(int which, int side, int power, int ms)
{
    const bool fly = which != BENCH_DRIVE;
    const int least = fly ? BENCH_FLY_LEAST : BENCH_DRIVE_LEAST, most = fly ? BENCH_FLY_MOST : BENCH_DRIVE_MOST;
    line_t l = {.len = 0};
    if (!start.motors) { tell("This build has no motor code"); return; }
    if (start.by_watchdog) { tell("Refused: the watchdog had to reset this program. Switch off and on"); return; }
    if (!start.sensor_ok || !now.sample) { tell("Refused: no angle sensor"); return; }
    if (phase != IDLE && phase != READY) { tell("Refused: one push at a time"); return; }
    if (side != 0 && side != 1) { tell("Refused. It goes: pulse a|b|d 0|1 power ms"); return; }
    if (power < least || power > most) { tell(fly ? "Refused: power 100 to 300" : "Refused: power 400 to 800"); return; }
    if (!fly && power > drive_most + BENCH_DRIVE_STEP) { tell("Refused: at most 100 more than the strongest push so far"); return; }
    if (ms < BENCH_MS_LEAST || ms > BENCH_MS_MOST) { tell("Refused: 50 to 500 ms"); return; }
    if (fly && tried == OPEN) { tell("Refused: first say which level to try: enable 0 or enable 1"); return; }
    if (rest < REST_TICKS) { tell("Refused: one second of rest between two pushes"); return; }
    const uint32_t lock = bench_lock();
    push = (bench_motor_t){(bench_which_t)which, side == 1, (int16_t)power, (uint8_t)(fly ? tried : 0)};
    push_ticks = ms / 5;
    code = 10 + (int)((tick * 7u + (uint32_t)power) % 90u);
    ready_left = READY_TICKS;
    phase = READY;
    bench_unlock(lock);
    put(&l, "READY: ");
    put(&l, which == BENCH_A ? "wheel A" : which == BENCH_B ? "wheel B" : "drive wheel");
    put(&l, fly ? ", direction pin " : ", channel ");
    put_int(&l, fly ? side : side == 1 ? 1 : 2);
    put(&l, ", power "); put_int(&l, power);
    put(&l, ", "); put_int(&l, push_ticks * 5);
    put(&l, " ms. Hands clear? Within 10 s: go "); put_int(&l, code);
    say(&l);
}

static void go(int with)
{
    const uint32_t lock = bench_lock();
    const bool ok = phase == READY && with == code;
    if (ok) {
        at = on_ticks = n_rows = 0;
        trace_next = ROWS;
        phase = LEAD;
    } else if (phase == READY) {
        phase = IDLE;
    }
    bench_unlock(lock);
    if (!ok) { tell("Refused: nothing is ready, or another number. Send the pulse line again"); }
}

/* ---- commands ---- */

static int number(const char *s)
{
    int v = 0;
    if (*s == '\0') { return -1; }
    for (; *s != '\0'; s++) {
        if (*s < '0' || *s > '9' || v > 99999) { return -1; }
        v = v * 10 + (*s - '0');
    }
    return v;
}

static void zero(void)
{
    const uint32_t lock = bench_lock();
    memset(way, 0, sizeof way);
    memset(&seen, 0, sizeof seen);
    seen.gap_least = 0xFFFF;
    seen.edges_at = now.false_edges;
    bench_unlock(lock);
    tell("Counters at 0");
}

static void take_pose(char name)
{
    const uint32_t lock = bench_lock();
    pose_name = name;
    memset(pose_sum, 0, sizeof pose_sum);
    pose_moved = false;
    pose_left = POSE_TICKS + 1;
    bench_unlock(lock);
    tell("Hold still ...");
}

static void help(void)
{
    static const char *const TEXT[] = {
        "zero                 counters and statistics to 0",
        "up, forward, left    the three poses: the sensor's axes",
        "turn a, turn b       after one turn of that wheel along its arrow",
        "roll 5               after five forward turns of the drive wheel",
        "eeprom               is there one? (reads only)",
        "stats                step time, missed samples, false edges",
        "board                every value found so far",
        "enable 0|1           level to try for the reaction wheels' drivers",
        "pulse a|b|d 0|1 power ms    prepares ONE push; then: go <number>",
        "delay, delay clear   how late the gyro is",
        "stop                 or any key: ends a push at once"};
    for (unsigned i = 0; i < sizeof TEXT / sizeof TEXT[0]; i++) {
        if (i < 7u || start.motors) { tell(TEXT[i]); }
    }
}

static void try_level(int level)
{
    if (!start.motors) { tell("This build has no motor code"); return; }
    if (level != 0 && level != 1) { tell("It goes: enable 0 or enable 1"); return; }
    tried = level;
    tell(level == 0 ? "The reaction wheels will be tried with enable = low" : "The reaction wheels will be tried with enable = high");
}

static bool same(const char *a, const char *b)
{
    while (*a != '\0' && *a == *b) { a++; b++; }
    return *a == *b;
}

static void obey(char *text)
{
    const char *w[5] = {"", "", "", "", ""};
    int n = 0;
    for (char *p = text; *p != '\0' && n < 5;) {
        while (*p == ' ') { *p++ = '\0'; }
        if (*p == '\0') { break; }
        w[n++] = p;
        while (*p != '\0' && *p != ' ') { p++; }
    }
#define IS(i, s) same(w[i], s)
    if (IS(0, "?") || IS(0, "help")) {
        help();
    } else if (IS(0, "stop")) {
        const uint32_t lock = bench_lock();
        if (phase == READY) { phase = IDLE; }
        bench_unlock(lock);
        tell("Stopped");
    } else if (IS(0, "zero")) {
        zero();
    } else if (IS(0, "up") || IS(0, "forward") || IS(0, "left")) {
        take_pose(w[0][0]);
    } else if (IS(0, "turn") && (IS(1, "a") || IS(1, "b"))) {
        judge_turn(IS(1, "a") ? BENCH_A : BENCH_B);
    } else if (IS(0, "roll")) {
        judge_roll(number(w[1]));
    } else if (IS(0, "eeprom")) {
        look_for_eeprom();
    } else if (IS(0, "stats")) {
        statistics();
    } else if (IS(0, "board")) {
        all_values();
    } else if (IS(0, "enable")) {
        try_level(number(w[1]));
    } else if (IS(0, "pulse") && (IS(1, "a") || IS(1, "b") || IS(1, "d"))) {
        prepare(IS(1, "a") ? BENCH_A : IS(1, "b") ? BENCH_B : BENCH_DRIVE, number(w[2]), number(w[3]), n > 4 ? number(w[4]) : 200);
    } else if (IS(0, "go")) {
        go(number(w[1]));
    } else if (IS(0, "delay") && IS(1, "clear")) {
        memset(&delay, 0, sizeof delay);
        tell("The delay is measured anew");
    } else if (IS(0, "delay")) {
        tell_delay();
    } else {
        tell("Not understood. ? = help");
    }
#undef IS
}

static void live_line(line_t *l)
{
    const uint32_t lock = bench_lock();
    const bench_in_t n = now;
    const int32_t w[3] = {way[0], way[1], way[2]};
    bench_unlock(lock);
    put(l, "A "); put_int(l, w[0]);
    put(l, " B "); put_int(l, w[1]);
    put(l, " drive "); put_int(l, w[2]);
    put(l, " | deg/s");
    for (int i = 0; i < 3; i++) { put(l, " "); put_tenths(l, n.gyro[i] * 100 / 164); }
    put(l, " | mg");
    for (int i = 0; i < 3; i++) { put(l, " "); put_int(l, n.accel[i] * 1000 / ONE_G); }
    put(l, " | "); put_tenths(l, n.temperature * 10 / 340 + 365); put(l, " C");
    put(l, " | "); put_tenths(l, (n.battery_mv + 50) / 100);
    put(l, n.sample ? " V" : " V, NO SENSOR");
}

/* The push tick by tick, USB only: T tick, gyro x y z, A B drive. The motor went on at the end of tick 0. */
static void trace(void)
{
    while (trace_next < n_rows && RING - usb.len > 256u) {
        line_t l = {.len = 0};
        put(&l, "T ");
        put_int(&l, trace_next - LEAD_TICKS + 1);
        for (int i = 0; i < 3; i++) { put(&l, " "); put_int(&l, rows[trace_next].gyro[i]); }
        for (int i = 0; i < 3; i++) { put(&l, " "); put_int(&l, rows[trace_next].turned[i]); }
        queue(&usb, &l);
        trace_next++;
    }
}

void bench_loop(uint32_t ms)
{
    if (phase == DONE) {
        judge_push();
        trace_next = 0;
        phase = IDLE; /* the rows stay until the next "go" */
    }
    if (pose_left == 1) {
        pose_left = 0;
        judge_pose();
    }
    if (typed_ready) {
        typed[typed_len] = '\0';
        obey(typed);
        typed_len = 0;
        typed_ready = false;
    }
    if (phase != LEAD && phase != ON && phase != TAIL) { trace(); }
    if (ms - last_usb >= 200u) {
        line_t l = {.len = 0};
        last_usb = ms;
        live_line(&l);
        queue(&usb, &l);
        if (ms - last_bt >= 2000u && bt.len == 0u) {
            last_bt = ms;
            queue(&bt, &l);
        }
    }
    drain(&usb, bench_send_usb);
    drain(&bt, bench_send_bt);
}
