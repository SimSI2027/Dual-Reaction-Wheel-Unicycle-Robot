/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Roll, pitch and heading from raw gyro and accelerometer (CT-2 to CT-4, HW-6).
 * Design and figures: docs/firmware/CONTROL.md, "Attitude".
 *
 * The state is one vector: "up", seen from the body. The gyro turns it, the
 * accelerometer pulls it slowly towards what it feels, and the angles are read
 * off it. A vector has no singular pose, so the filter works the same lying
 * down as upright; only the two angles taken from it are delicate there.
 *
 * Body axes: x backward, y right, z up, right-handed. With roll r (positive =
 * leaning left) and pitch p (positive = leaning forward) up reads
 * (sin p cos r, sin r, cos p cos r).
 *
 * The drive wheel's acceleration would tilt the accelerometer's "up" by several
 * degrees. It is known from the wheel's encoder and taken out. What is added to
 * the state over any time is then proportional to the change of wheel speed,
 * so the encoder's coarse steps cancel instead of piling up.
 */
#include "fw_math.h"
#include <string.h>

#include "modules.h"

#define DT_S            0.005f
#define G               9.81f
#define DEG             57.2957795f
#define RAD_PER_COUNT   (1.0f / (GYRO_COUNTS_PER_DEG_S * DEG))
#define G_PER_COUNT     (1.0f / 16384.0f)  /* +-2 g */

/* Pull of the accelerometer, 1/s: its error fades with the time constant 1 / PULL. */
#define PULL_RUNNING    0.2f   /* 5 s: little of what the drive wheel does gets in, and still ahead of the gyro's drift */
#define PULL_SIDEWAYS   0.8f   /* roll while running: the drive wheel does not push that way, so the accelerometer may say more */
#define BIAS_SIDEWAYS   0.01f  /* 1/s2 */
#define SIDEWAYS_TURN   82.0f  /* counts, 5 deg/s: driving through a faster turn, the body is pushed sideways too */
#define PULL_IDLE       1.0f
#define PULL_QUIET      3.0f   /* motors off and nothing moves: CT-3, 0.1 deg after 2 s */
#define BIAS_RUNNING    0.01f  /* 1/s2: roll and pitch bias tracked while running; critically damped with PULL_RUNNING */
#define FORCE_LO        0.49f  /* squared specific force, g2: outside 0.7 to 1.3 g it says nothing about "up" */
#define FORCE_HI        1.69f

/* Stillness, judged over one second at a time (CT-4). */
#define BLOCK           200
#define STILL_SPREAD    30.0f  /* standard deviation of each gyro axis, counts */
#define STILL_DRIFT     8.0f   /* between the two halves of the second, counts */
#define STILL_TILT      0.01f  /* "up" must not have moved by more than this (0.6 deg) between the halves */
#define BIAS_MAX        410.0f /* 25 deg/s: more than the sensor's datasheet allows is motion, not bias */
#define BLOCKS_AVERAGED 8
/*
 * The heading's bias while running, from the seconds in which the floor holds the body. The drive wheel rolls to and fro
 * even then and takes the heading along a slight arc (data pack: about 0.001 deg a count). So a line is followed through
 * those seconds, mean rate against counts rolled: where nothing rolls, what is left is the bias. Never by much, so that
 * a body that really creeps round is still seen to.
 * S11: a sensor that gets warm drifts far more than that, and nothing in the rate tells such a drift from a slow creep of the
 * body. Its own thermometer does: for every degree away from the rest the bias may be off by what the datasheet allows.
 * The line is a Kalman filter with two states, the bias against the one found at rest and the arc. Variances in units of the
 * scatter of one second's mean rate (about a count).
 */
#define HELD_RATE       2.0f   /* counts, 0.12 deg/s: more than that off the line is motion */
#define HELD_COUNTS     250    /* of the drive wheel in that second: more is driving */
#define HELD_SHIFT      0.5f   /* counts, 0.03 deg/s: at most this far from what was measured at rest, as long as it stays as warm */
#define HELD_WARMER     5.0f   /* counts, 0.3 deg/s, more for each degree: datasheet, 20 deg/s from a warm room to either end of its range */
#define HELD_MOST       50.0f  /* counts, 3 deg/s, however warm: twice what 10 degrees of warming were taken to do */
#define HELD_REST       3.0f   /* a second at rest is worth three held ones */
#define HELD_ARC_PRIOR  500.0f /* the arc starts at 0 and is believed from some counts squared on */
#define HELD_WANDER     1e-4f  /* a second: the bias is the mean of about the last 100 seconds */
#define HELD_ARC_WANDER 6e-8f  /* and so is the arc */
#define TEMP_STEP       0.2f   /* raw counts a tick, 0.12 degrees a second: no sensor warms faster, so noise and nonsense do little */
#define TEMP_LEAST      (-26027) /* -40 degrees, raw; below it or above the next it is no reading */
#define TEMP_HIGHEST    16480    /* 85 degrees */
/*
 * 2.8.0 (F12, CT-26; data pack results/restless.md): the misfit between the sensor's two halves is not what it was on the bench. Flights 1 to 3:
 * after every turn the roll and the pitch were off by the turn's direction. The robot leant on that, rolled away, came back, and its reaction wheels
 * ran apart. So the misfit is learnt while it runs, on top of what board_config.h says. As in 2.0.3 it is the gyro that is turned to fit: the angles
 * stay the accelerometer's, so the stored balance point holds, and a step that is learnt moves no angle: only the next turn leaves less.
 *
 * 2.9.0 (F13, data pack results/upright.md): what a turn leaves is not a share of the angle turned. This filter keeps a direction in the room, so an
 * upright that is off by a fixed small angle in the body goes round in the body as it turns: after a quarter turn the pitch's part is in the roll and
 * the roll's part in the pitch, with the turn's sign, and each angle has lost its own part whichever way it went; after a half turn it is twice its
 * own. Read so, flights 1 to 3 have one error (0.7 deg), where the share was another on each day. So both parts are learnt, from the roll alone (the
 * drive wheel does not push that way): left[] is what the turns so far would leave in the roll and the pitch for a unit of each part that is still
 * missing, by the filter's own equation; in the calm after a turn the roll that the accelerometer says is wrong is held against it. A turn tells
 * one mix of the two parts, a turn the other way (or of another size) the other mix: after two the two are known.
 */
#define FIT_TURNED      0.3f   /* with less of a turn left in the roll (a unit of misfit would leave less than 0.3 of itself), nothing is learnt from it */
#define FIT_HEARD       0.4f   /* s of such calm: then one step may be learnt ... */
#define FIT_WINDOW      0.8f   /* ... at the latest after so much of it, or when the next sweep begins */
#define FIT_CALM        246.0f /* counts, 15 deg/s: the calm may still turn so fast (a sweep is 100 and more) */
#define FIT_SWEEP       492.0f /* counts, 30 deg/s: a sweep */
#define FIT_SHARE       0.8f   /* ... eight tenths of what the calm says is missing, along the mix it has heard of, weighed against all it heard before ... */
#define FIT_KEEPS       0.9f   /* ... (a calm counts nine tenths at the next one: about the last ten are remembered) ... */
#define FIT_RIDGE       0.02f  /* ... (a mix it has heard little of moves little) ... */
#define FIT_STEP        0.008f /* ... and never more than 0.8 per cent of a turn at once, 0.46 deg */
#define FIT_MOST        0.03f  /* rad, 1.7 deg: with what board_config.h has, the datasheet's 50 mg */
#define FIT_WHEEL       12     /* counts a tick: slower than a dash (the drive wheel does not push sideways: a walk does not spoil what the roll says) */
#ifndef FIT_LEARNS
#define FIT_LEARNS      1      /* a study may set 0: nothing is learnt, as until 2.7.0 */
#endif
#define QUIET_COUNTS    60.0f
#define QUIET_TICKS     50
#define MISSED_MOST     3      /* ticks turned by the last rate; from the fourth on nobody knows (SF-8 stops a run there) */
#define ROLLING_TICKS   100    /* the wheel turned within the last half second, motors on or not */

static attitude_config_t cfg = {0, 1, 1, -1, 6.652073e-5f, 0.165f, 0.0384f, -0.0087f}; /* the simulation's sensor, sizes as measured; the robot's comes from board_config.h */

static struct {
    bool  have, settled;
    float up[3];
    float bias[3];            /* counts, body axes */
    float heading;            /* deg */
    float rate[3];            /* counts, body axes, bias-corrected; kept over a missing sample */
    int   missed;             /* ticks since the last sample that were turned by its rate */
    int16_t last_drive;
    int   quiet, rolling;
    /* the second being judged */
    int   n;
    float sum[2][3], square[3], accel[2][3];
    int   blocks;
    /* the same while running */
    bool  held;
    int   held_n, held_counts;
    float held_sum, held_shift, held_arc;  /* the line: the bias against the one at rest, counts per count rolled */
    float var_shift, var_both, var_arc;    /* how uncertain the two are */
    /* the sensor's thermometer, raw, smoothed */
    bool  have_temp;
    float temp, temp_rest, temp_line;      /* now; when the bias was found at rest; at the last second that went into the line */
    /* 2.8.0: the misfit learnt on top of board_config.h's, rad: [0] what a turn about z adds to the gyro's rate about the roll axis, [1] about the pitch axis.
       Kept from run to run, not over a power-off. 2.9.0: left[angle 0 roll, 1 pitch][part]: what the turns so far leave in that angle for a unit of that part still
       missing; done[angle]: what is still in the angles of parts that were learnt since (it fades and goes round like the rest); heard: the calm's sums. */
    float fit[2];
    float left[2][2], done[2];
    float heard_ss[3], heard_sy[2], heard;   /* sums over the calm of: left x left (00, 01, 11), left x what the roll is off, time (s) */
    float known[3];                          /* heard_ss of every calm so far, the older the less (kept from run to run) */
} a;

static struct { float way[3]; int8_t told[2]; bool known; } scale;   /* CT-33: the gyro's scale as calibrated, below: to the left, to the right, and set 7's one for both */

/*
 * 3.6.0 (F27, CT-53; algorithm/forward.py): which way is forward. Only while the hold's set asks for it (set 7): with it off every line is as it was.
 *
 * The owner's yardstick (he stands the robot up facing the same way at every start, and the heading runs on between runs) said 19 and 41 deg after flight 10's
 * two long runs. Simulated, with a gyro without a fault, the line above leaves 5 deg after nine minutes in the middle robot and 17 in the worst, and with a gyro
 * that warms it is worse than no line at all (104 deg for 62): once the sensor's thermometer has moved, the line may follow by 0.3 deg/s a degree, and what it
 * follows then is the body's own small turns. Two other lines were tried in its place (each held second a vote; the mean rate against what A + B gained in the
 * second) and were no better: a body that stands is never still about the vertical (flown: from one standing second to the next its rate scatters by 0.4 to
 * 0.9 deg/s; 5 deg in 12 minutes is 0.007), and the hold's own small turns back are in every mean. So, while it runs:
 *
 * 1. Nothing is learnt about the vertical from a body that balances. The bias is what the rest before the run found (the body lies dead still there), and it
 *    goes with the sensor's own temperature along a slope: every rest is a point of that line, bias against temperature, and two rests FWD_APART degrees apart
 *    give the slope, kept until power-off. Until then the slope is nothing, and a gyro that warms in the first run after switch-on is not seen.
 * 2. The accelerometer no longer moves the bias about the vertical: near upright it says nothing about that axis, and what came in was the product of two errors.
 * 3. With the motors off the heading is no longer summed from a formula that leaves out the turn about the axle (lying on a side that IS the turn about the
 *    vertical: 11 of 42 starts of flights 6 to 10 were 76 deg off in the middle after hands that rolled it beyond 45 deg). A second direction, level and fixed
 *    in the room, is turned with the body as "up" is; the heading is the angle from it to where the wheel points, read whenever the axle is within 60 deg of level.
 */
#define FWD_SLOPE_MOST  2.0f   /* counts a degree, 0.12 deg/s: the datasheet's worst is HELD_WARMER; boards of this kind are measured at a tenth of it */
#define FWD_APART       0.5f   /* degrees the rests must lie apart (root mean square): less, and their differences are the rests' own scatter */
#define FWD_LEVEL       0.25f  /* 1 - sin2 of the axle's tilt: beyond 60 deg the wheel points nowhere level */
/*
 * 3.9.0 (F30, CT-67; set 10 only): how the zero goes with the warmth, from the first run on, and how sure that is.
 *
 * FLOWN, flight 13: the first run after switch-on ended 15.9 deg off (377 s, the sensor 3.0 deg warmer at its end, 640 degree-seconds in all: 0.025 deg/s a degree); the
 * second, with the slope of its two rests (0.041), 3.7 deg off after 460 s that turned 7,700 deg. Until two rests lay half a degree apart 3.8.0 had no slope at all, and
 * the first run is the one in which the sensor warms most. And a rest after a fall found the zero 0.5 to 2.9 deg/s away from the one before (2.71, -0.22, 0.18 deg/s on
 * flight 13; 1.88, 1.36 on flight 12): a knock moves it, and the line through all rests then had a slope that was the knock's (flight 12's second rest: -0.33 deg/s a
 * degree, bounded to -0.12, three times the true one the wrong way).
 * So: 1. the slope begins at FWD_PRIOR, the robot's own as flown, and the rests move it as much as they lie apart (the prior counts as rests FWD_PRIOR_APART apart);
 * 2. a rest that lies FWD_JUMP off the line is a zero that was knocked: the line begins again there, with the slope it had before any rest (FWD_PRIOR);
 * 3. attitude_zero_unsure() says how far off the zero may be now, deg/s: FWD_UNSURE_REST always (the rest's own scatter and what the hold's turns leave), and
 *    FWD_UNSURE a degree of warmth away from the rest, the less the more the rests have said about the slope. The fence's doubt of the heading grows by it (CT-64).
 */
#define FWD_PRIOR        0.57f  /* counts a degree: 0.035 deg/s a degree (flown: 0.025 by the first run's drift, 0.041 by its two rests, 0.048 by the second run's) */
#define FWD_PRIOR_APART  1.0f   /* degrees squared */
#define FWD_JUMP         2.5f   /* counts, 0.15 deg/s: what three degrees of warmth do at the slope's bound is 0.36; flown knocks: 0.5 and more */
#define FWD_UNSURE       0.013f /* deg/s a degree: the slope is known to about a third (the three readings above) */
#define FWD_UNSURE_REST  0.006f /* deg/s: flown, a warm run with its slope known: 3.7 deg in 460 s, the hands' own few degrees among them */
/* 3.9.1 (F32, CT-71; set 11 only). What the line by the thermometer cannot know, and two readings that say what the real chip feels (note 38).
   A thermometer whose raw reading is the very same for FWD_STUCK samples does not move (a live one flickers by its own noise): the zero is then unsure as a cold
   sensor's is (FWD_COLD: the doubt of the fence is at its old end after 2.5 minutes and grows on from there; it bites slowly, and every fix at home takes it back).
   A hard knock (the accelerometer feels more than FWD_HARD in three samples of four, in free flight: the hands have let go for a second) has moved the zero by nobody
   knows what (flown: 0.5 to 2.9 deg/s): unsure by FWD_KNOCKED, so that the fence brings the robot home at once. It is forgiven by a still second with the motors off,
   which finds the zero again, or by the owner's fix at home (command 6A: "until a flown peak is known, a felt knock makes it come home and ask, not end the day").
   The attacker's faults of F30 are mended so: the knock is cleared where a still block is taken with the motors off, not at the start of the next run; nothing is
   counted in the hands or in the first second after them; the count begins again when the motors go off; a lower set is refused while a knock stands, whatever the
   fence's doubt says; the thermometer's stillness is counted before its range is asked. */
#define FWD_STUCK        2000u  /* samples: 10 s */
#define FWD_STILL_MOST   6000u  /* samples: what note 38 tells at most */
#define FWD_COLD         0.25f  /* deg/s: 5 degrees at FWD_PRIOR and FWD_UNSURE */
#define FWD_HARD         3.0f   /* g squared: 1.73 g (simulated healthy flights stay below 1.41 g; no flown peak is known: note 38 tells it) */
#define FWD_KNOCKED      1000.0f /* deg/s: the doubt is at its end within a quarter of a second */
static struct {
    bool  on, hands, ten;
    bool  eleven, free, knocked, ran; /* 3.9.1: set 11; in free flight; a knock stands; the motors were on in the sample before */
    int16_t raw; uint16_t still, still_most; uint8_t hard; /* ... the thermometer's last raw reading, the samples it has stayed and the longest such time since the last note; the last four samples: beyond FWD_HARD */
    float peak, peak_start;          /* ... g squared: the most the accelerometer felt since the last note, and between motors-on and free flight */
    float slope, applied;            /* counts a degree; what of it is in a.bias[2] now */
    float slope9;                    /* 3.9.0: the slope as the sets before 10 have it (nothing until two rests lie apart): theirs again once one of them is chosen */
    float n, t0, b0, st, sb, stt, stb; /* the rests so far: how many, the first one's temperature (raw) and bias (counts), and the sums of the others against it (degrees, counts) */
    int   ticks;
    float north[3], faced;           /* with the motors off: the room's own direction, seen from the body; the angle the wheel pointed from it, deg */
} fwd;

void attitude_forward(bool on) { fwd.on = on; }
static float forward_slope(void)
{
    if (!fwd.ten) { return fwd.slope9; }
    const float spread = fwd.n > 0.0f ? fwd.stt - fwd.st * fwd.st / fwd.n : 0.0f, with = fwd.n > 0.0f ? fwd.stb - fwd.st * fwd.sb / fwd.n : 0.0f;
    return clampf((FWD_PRIOR * FWD_PRIOR_APART + with) / (FWD_PRIOR_APART + fmaxf(0.0f, spread)), FWD_SLOPE_MOST);
}
void attitude_forward_ten(bool on) { if (on != fwd.ten || (on && fwd.n == 0.0f)) { fwd.ten = on; fwd.slope = forward_slope(); } }
void attitude_forward_eleven(bool on, bool free) { fwd.eleven = on; fwd.free = free; if (!free) { fwd.hard = 0u; } }
uint8_t attitude_zero_lost(void) { return !fwd.eleven ? 0u : fwd.knocked ? 1u : fwd.still >= FWD_STUCK ? 2u : 0u; } /* 1: a knock, 2: a thermometer that does not move */
bool attitude_knocked(void) { return fwd.knocked; }
void attitude_zero_forgiven(void) { fwd.knocked = false; fwd.hard = 0u; }
void attitude_felt(bool start, int16_t *peak, int16_t *still) /* note 38: 0.01 g and samples; what it tells begins again */
{
    *peak = (int16_t)(100.0f * sqrtf(start ? fwd.peak_start : fwd.peak) + 0.5f);
    *still = (int16_t)fwd.still_most;
    fwd.peak = 0.0f;
    fwd.still_most = fwd.still;
}
float attitude_zero_unsure(void)
{
    if (attitude_zero_lost() != 0u) { return fwd.knocked ? FWD_KNOCKED : FWD_COLD; }
    const float spread = fwd.n > 0.0f ? fwd.stt - fwd.st * fwd.st / fwd.n : 0.0f;
    return FWD_UNSURE_REST + FWD_UNSURE * fabsf(a.temp - a.temp_rest) * (1.0f / TEMP_RAW_PER_DEGREE) / sqrtf(1.0f + fmaxf(0.0f, spread) * (1.0f / FWD_PRIOR_APART));
}

void attitude_configure(const attitude_config_t *c) { cfg = *c; }

void attitude_init(void) { memset(&a, 0, sizeof a); memset(&scale, 0, sizeof scale); memset(&fwd, 0, sizeof fwd); }

static void normalise(float v[3])
{
    float n = sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
    if (n < 1e-6f) { return; }
    for (int i = 0; i < 3; i++) { v[i] /= n; }
}

/*
 * How fast the direction the body faces changes, deg/s: not the turn about the vertical. A body that leans sideways while it rocks
 * front to back turns a little about the vertical with every swing and faces the same way as before. The rates without the part
 * about the pitch axis, divided by cos2(roll); near upright only, where its series will do.
 */
/*
 * CT-33 (2.9.3): the gyro's scale. The datasheet allows it 3 per cent, and nothing the robot has can see it: a half turn then ends 5 deg off by the
 * truth, on course by the robot's own count. The owner's calibration against a wall (three full turns each way, by hand, the motors off) measures
 * it, to the left and to the right apart; command 66 tells it, in steps of 1/4000, and from then on the direction it faces turns by so much more
 * (or less). Kept until power-off: the app tells it again after each switch-on.
 */

static float heading_rate(const float rate[3], const float u[3])
{
    const float r = (rate[0] * u[0] + rate[2] * u[2]) * (1.0f + u[1] * u[1]) / GYRO_COUNTS_PER_DEG_S;
    return r * (1.0f + scale.way[fwd.on ? 2 : r < 0.0f]);
}

void attitude_scale_set(int8_t left, int8_t right)
{
    scale.told[0] = left;
    scale.told[1] = right;
    scale.way[0] = (float)left / GYRO_SCALE_STEPS;
    scale.way[1] = (float)right / GYRO_SCALE_STEPS;
    /* 3.6.0 (CT-53): one sensor has one scale. Two that differ make a run that turns as far left as right end off course by their difference times what it
     * turned (flight 10 was told +15 and 0: 11 deg in its second long run; simulated 19 deg for 5). Under set 7 both ways turn by one scale: the mean of the
     * two, or the one that was measured where the other is still nothing. What that one scale has wrong cancels in a run that turns as far left as right. */
    scale.way[2] = (float)(left == 0 ? right : right == 0 ? left : (left + right) / 2) / GYRO_SCALE_STEPS;
    scale.known = true;
}

bool attitude_scale_known(void) { return scale.known; }
void attitude_zero_told(int16_t *rate, int16_t *warmth)
{
    *rate = (int16_t)fw_round(clampf(a.bias[2] * (1000.0f / GYRO_COUNTS_PER_DEG_S), 32000.0f));
    *warmth = (int16_t)fw_round(clampf(100.0f * (a.temp / TEMP_RAW_PER_DEGREE + 36.53f), 32000.0f));
}
int8_t attitude_scale(int right) { return scale.told[right != 0]; }

void attitude_heading_held(bool held) { a.held = held; }
static bool curves; /* 3.1.0: the law steers a curve or an arc: the wheel rolls on the floor, and round */
void attitude_curves(bool on) { curves = on; }

void attitude_temperature(int16_t raw)
{
    if (raw != fwd.raw) { fwd.raw = raw; fwd.still = 0u; } else if (fwd.still < FWD_STILL_MOST) { fwd.still++; } /* (3.9.1: before the range is asked: a reading out of range that stands is stuck too) */
    if (fwd.still > fwd.still_most) { fwd.still_most = fwd.still; }
    if (raw < TEMP_LEAST || raw > TEMP_HIGHEST) { return; }
    if (!a.have_temp) {
        a.have_temp = true;
        a.temp = a.temp_rest = a.temp_line = (float)raw;
    }
    a.temp += clampf((float)raw - a.temp, TEMP_STEP);
}

/* The run begins: the line starts with what was seen at rest. */
static void line_from_rest(int seconds)
{
    a.held_shift = a.held_arc = a.var_both = 0.0f;
    a.var_shift = 1.0f / (HELD_REST * (float)seconds);
    a.var_arc = 1.0f / HELD_ARC_PRIOR;
    a.temp_line = a.temp_rest = a.temp;
}

static void watch_heading(float rate, int16_t drive)
{
    if (!a.held) { a.held_n = 0; }
    if (a.held_n == 0) { a.held_sum = 0.0f; a.held_counts = 0; }
    if (!a.held) { return; }
    a.held_sum += rate;
    a.held_counts += drive;
    if (++a.held_n < BLOCK) { return; }
    a.held_n = 0;
    const float c = (float)a.held_counts, mean = a.held_sum / (float)BLOCK;
    /* What the sensor may have drifted since the line last moved, and since the rest. */
    const float since = HELD_WARMER / TEMP_RAW_PER_DEGREE * fabsf(a.temp - a.temp_line);
    const float limit = fminf(HELD_SHIFT + HELD_WARMER / TEMP_RAW_PER_DEGREE * fabsf(a.temp - a.temp_rest), HELD_MOST);
    const float off = mean - a.held_arc * c; /* the rate already comes without the shift */
    if (fabsf(c) > (float)HELD_COUNTS || fabsf(off) > HELD_RATE + since) { return; }
    a.temp_line = a.temp;
    a.var_shift += HELD_WANDER + since; /* not its square: a warming sensor's steps all go the same way */
    a.var_arc += HELD_ARC_WANDER;
    const float by_shift = a.var_shift + c * a.var_both, by_arc = a.var_both + c * a.var_arc, all = by_shift + c * by_arc + 1.0f;
    const float shift = clampf(a.held_shift + by_shift / all * off, limit);
    a.held_arc += by_arc / all * off;
    a.var_arc -= by_arc * by_arc / all;
    a.var_both -= by_shift * by_arc / all;
    a.var_shift -= by_shift * by_shift / all;
    a.bias[2] += shift - a.held_shift;
    a.held_shift = shift;
}

/* 3.6.0 (CT-53): the run begins: what was seen at rest is the bias at this temperature, and one more point of the line through all rests (least squares). */
static void forward_from_rest(void)
{
    if (fwd.ten && fwd.n > 0.0f) { /* 3.9.0 (CT-67): a zero that a knock moved: the line begins again here, with the slope it had */
        const float line = fwd.b0 + (fwd.sb + fwd.slope * ((a.temp - fwd.t0) / TEMP_RAW_PER_DEGREE * fwd.n - fwd.st)) / fwd.n;
        if (fabsf(a.bias[2] - line) > FWD_JUMP) { fwd.n = fwd.st = fwd.sb = fwd.stt = fwd.stb = 0.0f; }
    }
    if (fwd.n == 0.0f) { fwd.t0 = a.temp; fwd.b0 = a.bias[2]; }
    const float t = (a.temp - fwd.t0) / TEMP_RAW_PER_DEGREE, b = a.bias[2] - fwd.b0; /* (the rest has mended what the slope's part was off by) */
    fwd.n += 1.0f; fwd.st += t; fwd.sb += b; fwd.stt += t * t; fwd.stb += t * b;
    const float spread = fwd.stt - fwd.st * fwd.st / fwd.n;
    if (spread >= FWD_APART * FWD_APART * fwd.n) { fwd.slope9 = clampf((fwd.stb - fwd.st * fwd.sb / fwd.n) / spread, FWD_SLOPE_MOST); }
    fwd.slope = forward_slope();
    fwd.applied = 0.0f;
}

/* ... and while it runs the bias goes with the temperature, once a second. */
static void watch_forward(void)
{
    if (++fwd.ticks < BLOCK) { return; }
    fwd.ticks = 0;
    const float want = clampf(fwd.slope * (a.temp - a.temp_rest) / TEMP_RAW_PER_DEGREE, HELD_MOST);
    a.bias[2] += want - fwd.applied;
    fwd.applied = want;
}

/* 3.6.0 (CT-53), the motors off: where the wheel points against a direction of the room that is turned with the body, by the same angle as "up" was (w, rad). */
static void forward_in_hands(const float w[3])
{
    const float *u = a.up;
    float *n = fwd.north;
    const float level = u[0] * u[0] + u[2] * u[2];
    if (!fwd.hands) { /* the motors went off: the room's direction is where the wheel points now */
        if (level < 2.0f * FWD_LEVEL) { return; }
        const float k = 1.0f / sqrtf(level);
        n[0] = -u[2] * k; n[1] = 0.0f; n[2] = u[0] * k;
        fwd.hands = true;
        fwd.faced = 0.0f;
        return;
    }
    const float d[3] = {n[1] * w[2] - n[2] * w[1], n[2] * w[0] - n[0] * w[2], n[0] * w[1] - n[1] * w[0]};
    const float along = (n[0] + d[0]) * u[0] + (n[1] + d[1]) * u[1] + (n[2] + d[2]) * u[2];
    for (int i = 0; i < 3; i++) { n[i] += d[i] - along * u[i]; } /* level again */
    normalise(n);
    if (level < FWD_LEVEL) { return; } /* on its side: it goes on turning with the body, and the heading waits */
    const float f[3] = {-u[2], 0.0f, u[0]}; /* up x axle: forward, level */
    const float x[3] = {n[1] * f[2] - n[2] * f[1], n[2] * f[0] - n[0] * f[2], n[0] * f[1] - n[1] * f[0]};
    const float faced = fw_atan2(x[0] * u[0] + x[1] * u[1] + x[2] * u[2], n[0] * f[0] + n[1] * f[1] + n[2] * f[2]) * DEG;
    float by = faced - fwd.faced;
    if (by > 180.0f) { by -= 360.0f; }
    if (by < -180.0f) { by += 360.0f; }
    a.heading += by;
    fwd.faced = faced;
}

/* Sensor axes to body axes. Two axes are told (board_config.h); the third follows, because both frames are right-handed. */
static void to_body(const int16_t s[3], float b[3])
{
    uint8_t third = (uint8_t)(3u - cfg.roll_axis - cfg.pitch_axis);
    bool even = (cfg.roll_axis + 1u) % 3u == cfg.pitch_axis;
    int sign = -cfg.roll_sign * cfg.pitch_sign * (even ? 1 : -1);
    b[0] = (float)(cfg.roll_sign * s[cfg.roll_axis]);
    b[1] = (float)(-cfg.pitch_sign * s[cfg.pitch_axis]);
    b[2] = (float)(sign * s[third]);
}

/*
 * 2.0.3 (S25, data pack results/turning.md): the two halves of the sensor do not agree about upright. The accelerometer's zero is up to 50 mg off
 * (datasheet), 2.9 degrees; every turn about the vertical then looked like a slow pitch to the gyro, 0.04 degrees for each degree turned, the drive
 * wheel rolled after it, and where it rolls the floor holds less. The angles stay the accelerometer's, so the zeros do; the gyro is turned to fit.
 */
static void fit_to_accel(float b[3])
{
    const float x = b[0], y = b[1], z = b[2];
    const float about_roll = cfg.misfit_pitch + a.fit[0], about_pitch = cfg.misfit_roll + a.fit[1];
    b[0] = x + about_roll * z;
    b[1] = y + about_pitch * z;
    b[2] = z - about_roll * x - about_pitch * y;
}

static void block_reset(void)
{
    a.n = 0;
    memset(a.sum, 0, sizeof a.sum);
    memset(a.square, 0, sizeof a.square);
    memset(a.accel, 0, sizeof a.accel);
}

/* One second of samples with the motors off: if nothing moved, its mean rate is the gyro's bias. */
static void watch_stillness(const float gyro[3], const float force[3])
{
    int half = a.n < BLOCK / 2 ? 0 : 1;
    for (int i = 0; i < 3; i++) {
        float d = gyro[i] - a.bias[i];
        a.sum[half][i] += d;
        a.square[i] += d * d;
        a.accel[half][i] += force[i];
    }
    if (++a.n < BLOCK) { return; }

    bool still = true;
    float mean[3], up[3];
    for (int i = 0; i < 3; i++) {
        mean[i] = (a.sum[0][i] + a.sum[1][i]) / (float)BLOCK;
        float variance = a.square[i] / (float)BLOCK - mean[i] * mean[i];
        float drift = (a.sum[1][i] - a.sum[0][i]) / (float)(BLOCK / 2);
        float tilt = (a.accel[1][i] - a.accel[0][i]) / (float)(BLOCK / 2);
        still = still && variance < STILL_SPREAD * STILL_SPREAD && fabsf(drift) < STILL_DRIFT && fabsf(tilt) < STILL_TILT
             && fabsf(a.bias[i] + mean[i]) < BIAS_MAX;
        up[i] = a.accel[0][i] + a.accel[1][i];
    }
    block_reset();
    if (!still) {
        a.blocks = 0;
        return;
    }
    /* Held upright by hand it may also be turning slowly, so later seconds only share in the average. */
    if (a.blocks < BLOCKS_AVERAGED) { a.blocks++; }
    fwd.knocked = false; /* (3.9.1: a still second with the motors off finds the zero again) */
    float share = a.settled && a.blocks == 1 ? 0.25f : 1.0f / (float)a.blocks;
    for (int i = 0; i < 3; i++) { a.bias[i] += share * mean[i]; }
    if (!a.settled) {
        a.settled = true;
        normalise(up);
        memcpy(a.up, up, sizeof a.up);
    }
}

/* Turn "up" by an angle (rad, body axes): up += up x w, with the second-order term, then back to length 1. */
static void turn_up(const float w[3])
{
    const float *u = a.up;
    const float d[3] = {u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]};
    const float dd[3] = {d[1] * w[2] - d[2] * w[1], d[2] * w[0] - d[0] * w[2], d[0] * w[1] - d[1] * w[0]};
    for (int i = 0; i < 3; i++) { a.up[i] += d[i] + 0.5f * dd[i]; }
    normalise(a.up);
}

/* The gyro's part of a turn: rates in counts, for this many ticks. */
static void turn_by_rates(const float rate[3], float ticks)
{
    float w[3];
    for (int i = 0; i < 3; i++) { w[i] = rate[i] * RAD_PER_COUNT * DT_S * ticks; }
    a.heading += heading_rate(rate, a.up) * ticks * DT_S;
    turn_up(w);
}

void attitude_update(const int16_t gyro[3], const int16_t accel[3], int16_t enc_drive, bool sample_new, bool motors_on, attitude_t *out)
{
    if (sample_new) {
        float raw[3], force[3], felt, w[3];
        to_body(gyro, raw);
        fit_to_accel(raw);
        to_body(accel, force);
        for (int i = 0; i < 3; i++) { force[i] *= G_PER_COUNT; }
        felt = force[0] * force[0] + force[1] * force[1] + force[2] * force[2];
        if (!a.have) {
            a.have = true;
            memcpy(a.up, force, sizeof a.up);
            normalise(a.up);
            a.last_drive = enc_drive;
        }

        /* What the accelerometer would feel without the drive wheel's push. Forward is level and towards -x. One count a
           tick more is 0.8 g for that one tick: wrong now, right on average, so nothing below may cut it off. */
        const float ticks = (float)(a.missed + 1); /* after a gap this sample stands for all of it: nothing the wheel did gets lost */
        const float push = (float)(enc_drive - a.last_drive) * cfg.metres_per_count / (DT_S * DT_S * G * ticks);
        a.last_drive = enc_drive;
        /* Sideways the body swings about the floor, and the sensor with it, some way up. The gyro tells how fast that
           changes; its noise cancels over time as the encoder's steps do. (The same front to back was tried: it made the
           drive's loop a little worse, S7-LOG.) */
        const float side = motors_on ? cfg.height * RAD_PER_COUNT / (DT_S * G * ticks) * (raw[0] - a.bias[0] - a.rate[0]) : 0.0f;
        /* 3.1.0 (F20): a wheel that rolls round a curve pushes the body towards the curve's middle with v w: at 0.5 m/s round a circle of 15 cm that is
           0.17 g sideways, and the accelerometer's "up" then lies along the leaning body, as a rider's does: left in, the roll was pulled to nothing
           within seconds, and the law leant further to make up for it. v is the encoder's (forward positive, towards -x), w the gyro's about the body's
           own z (to the left positive): the push is towards -y in a curve to the left. Nothing on the spot (no v) and nothing straight on (no w). Only
           while the law steers a curve (attitude_curves): a wheel that spins in the air, in a hand that turns the robot, rolls round nothing (M19: the
           stop of a lifted robot came 1.2 s later with it). */
#ifndef CURVE_FELT
#define CURVE_FELT 1.0f
#endif
        const float curve = motors_on && curves ? CURVE_FELT * (float)enc_drive * cfg.metres_per_count / (DT_S * G * ticks) * a.rate[2] * RAD_PER_COUNT : 0.0f;
        force[0] += push * a.up[2];
        force[1] += (side + curve) * a.up[2];
        force[2] -= push * a.up[0] + (side + curve) * a.up[1];

        if (motors_on) {
            if (a.blocks > 0) { forward_from_rest(); line_from_rest(a.blocks); }
            if (!fwd.ran) { fwd.ran = true; fwd.peak = fwd.peak_start = 0.0f; fwd.hard = 0u; }
            if (!fwd.free) {
                if (felt > fwd.peak_start) { fwd.peak_start = felt; }
            } else {
                if (felt > fwd.peak) { fwd.peak = felt; }
                if (fwd.eleven) { /* 3.9.1 (CT-71): three samples of the last four beyond FWD_HARD are a knock */
                    fwd.hard = (uint8_t)((((unsigned)fwd.hard << 1) | (felt > FWD_HARD ? 1u : 0u)) & 0x0Fu);
                    if (fwd.hard == 0x0Fu || fwd.hard == 0x0Eu || fwd.hard == 0x0Du || fwd.hard == 0x0Bu || fwd.hard == 0x07u) { fwd.knocked = true; fwd.hard = 0u; }
                }
            }
            block_reset();
            a.blocks = 0;
            if (fwd.on) { watch_forward(); } else { watch_heading(raw[2] - a.bias[2], enc_drive); }
        } else {
            a.held = false;
            fwd.ran = false;
            fwd.hard = 0u;
            watch_stillness(raw, force);
        }

        /* Over missed ticks the body was turned by the rate before them. Its way to the new rate was rather a straight line:
           add the other half. */
        if (a.missed > 0) {
            float more[3];
            for (int i = 0; i < 3; i++) { more[i] = raw[i] - a.bias[i] - a.rate[i]; }
            turn_by_rates(more, 0.5f * (float)a.missed);
            a.missed = 0;
        }

        bool calm = true;
        for (int i = 0; i < 3; i++) {
            a.rate[i] = raw[i] - a.bias[i];
            calm = calm && fabsf(a.rate[i]) < QUIET_COUNTS;
        }
        if (!calm || motors_on) { a.quiet = 0; }
        else if (a.quiet < QUIET_TICKS) { a.quiet++; }

        /* Turn "up" by the rates, plus the pull towards the measured force. */
        if (motors_on || enc_drive != 0) { a.rolling = ROLLING_TICKS; }
        else if (a.rolling > 0) { a.rolling--; }
        float pull = a.rolling > 0 ? PULL_RUNNING : a.quiet >= QUIET_TICKS ? PULL_QUIET : PULL_IDLE;
        if (felt < FORCE_LO || felt > FORCE_HI) { pull = 0.0f; }
        const float *u = a.up;
        const float err[3] = {force[1] * u[2] - force[2] * u[1], force[2] * u[0] - force[0] * u[2],
                              force[0] * u[1] - force[1] * u[0]};
        /* err is about the body's axes: 0 is roll. */
        const bool sideways = pull == PULL_RUNNING && fabsf(a.rate[2]) < SIDEWAYS_TURN;
        for (int i = 0; i < 3; i++) {
            const bool roll = i == 0 && sideways;
            if (motors_on && pull > 0.0f && !(fwd.on && i == 2)) { a.bias[i] -= (roll ? BIAS_SIDEWAYS : BIAS_RUNNING) * DT_S / RAD_PER_COUNT * err[i]; }
            w[i] = (a.rate[i] * RAD_PER_COUNT + (roll ? PULL_SIDEWAYS : pull) * ticks * err[i]) * DT_S;
        }
        /* 2.8.0 and 2.9.0 (CT-26): what a turn leaves in the roll is the misfit that is still missing, gone round with the turn. */
        if (motors_on && FIT_LEARNS) {
            const int16_t wheel = (int16_t)(enc_drive < 0 ? -enc_drive : enc_drive);
            const bool calm_now = pull > 0.0f && fabsf(a.rate[2]) < FIT_CALM && wheel <= FIT_WHEEL;
            const float turn = a.rate[2] * RAD_PER_COUNT, dt = DT_S * ticks, fades_roll = sideways ? PULL_SIDEWAYS : pull, fades_pitch = pull;
            /* the filter's own equation for what is wrong in "up" (roll: its y, pitch: its x), for a unit of each part and for what was learnt since */
            for (int k = 0; k < 2; k++) {
                const float roll = a.left[0][k], pitch = a.left[1][k];
                a.left[0][k] += dt * (-turn * pitch - (k == 0 ? turn : 0.0f) - fades_roll * roll);
                a.left[1][k] += dt * (turn * roll + (k == 1 ? turn : 0.0f) - fades_pitch * pitch);
            }
            const float done_roll = a.done[0], done_pitch = a.done[1];
            a.done[0] += dt * (-turn * done_pitch - fades_roll * done_roll);
            a.done[1] += dt * (turn * done_roll - fades_pitch * done_pitch);
            const float s0 = a.left[0][0], s1 = a.left[0][1];
            if (calm_now && s0 * s0 + s1 * s1 > FIT_TURNED * FIT_TURNED) {
                const float off = -err[0] - a.done[0];   /* how much further the filter's roll is than the accelerometer's, less what is already mended */
                a.heard_ss[0] += DT_S * s0 * s0; a.heard_ss[1] += DT_S * s0 * s1; a.heard_ss[2] += DT_S * s1 * s1;
                a.heard_sy[0] += DT_S * s0 * off; a.heard_sy[1] += DT_S * s1 * off;
                a.heard += DT_S;
            }
            if (a.heard >= FIT_WINDOW || (a.heard >= FIT_HEARD && fabsf(a.rate[2]) >= FIT_SWEEP)) {   /* less than FIT_HEARD is kept for the calm after the next turn */
                for (int k = 0; k < 3; k++) { a.known[k] = FIT_KEEPS * a.known[k] + a.heard_ss[k]; }   /* all that was heard so far of each mix: the more, the less one calm moves */
                const float p = a.known[0] + FIT_RIDGE, q = a.known[1], r = a.known[2] + FIT_RIDGE, det = p * r - q * q;
                const float step[2] = {clampf(FIT_SHARE * (r * a.heard_sy[0] - q * a.heard_sy[1]) / det, FIT_STEP),
                                       clampf(FIT_SHARE * (p * a.heard_sy[1] - q * a.heard_sy[0]) / det, FIT_STEP)};
                for (int k = 0; k < 2; k++) {
                    const float now = clampf(a.fit[k] + step[k], FIT_MOST), by = now - a.fit[k];
                    a.fit[k] = now;
                    a.done[0] += a.left[0][k] * by;   /* what is in the angles of this step's part was left before it was learnt: it is not missing any more */
                    a.done[1] += a.left[1][k] * by;
                }
                a.heard = a.heard_ss[0] = a.heard_ss[1] = a.heard_ss[2] = a.heard_sy[0] = a.heard_sy[1] = 0.0f;
            }
        } else {
            memset(a.left, 0, sizeof a.left);
            a.done[0] = a.done[1] = a.heard = a.heard_ss[0] = a.heard_ss[1] = a.heard_ss[2] = a.heard_sy[0] = a.heard_sy[1] = 0.0f;
        }
        const bool hands = fwd.on && !motors_on; /* 3.6.0 (CT-53) */
        if (!hands) { a.heading += heading_rate(a.rate, u) * DT_S; fwd.hands = false; }
        turn_up(w);
        if (hands) { forward_in_hands(w); }
    } else if (a.have && a.missed < MISSED_MOST) {
        a.missed++;
        turn_by_rates(a.rate, 1.0f);
    }

    const float *u = a.up;
    float y = u[1] > 1.0f ? 1.0f : u[1] < -1.0f ? -1.0f : u[1];
    out->roll_deg = fw_asin(y) * DEG;
    out->pitch_deg = fw_atan2(u[0], u[2]) * DEG;
    out->heading_deg = a.heading;
    out->roll_cd = fw_round(out->roll_deg * 100.0f);
    out->pitch_cd = fw_round(out->pitch_deg * 100.0f);
    out->heading_cd = fw_round(a.heading * 100.0f);
    out->rate_roll = a.rate[0];
    out->rate_pitch = -a.rate[1];
    out->rate_yaw = a.rate[2];
    /* How fast the angles themselves change: a body that turns while it leans shows part of the turn in the other two
       axes. Near upright only (the control law's range): the division by cos(roll) is replaced by its series. */
    const float yy = y * y, turn = heading_rate(a.rate, u);
    out->roll_rate = (a.rate[0] * u[2] - a.rate[2] * u[0]) * (1.0f + 0.5f * yy) / GYRO_COUNTS_PER_DEG_S;
    out->pitch_rate = turn * y - a.rate[1] / GYRO_COUNTS_PER_DEG_S;
    out->turn_rate = turn;
    out->settled = a.settled;
    out->misfit_learnt[0] = a.fit[0];
    out->misfit_learnt[1] = a.fit[1];
}
