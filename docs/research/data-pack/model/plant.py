"""The unicycle as a plant: motor commands in, sensor readings out, one call per 5 ms tick. PC only; nothing here touches
hardware. The equations are in dyn.py, the fitted numbers in params.json, how well it fits in MODEL.md.

    p = Plant(load())                      # nominal; load('spread')[i] for one of the fitted variants
    p = Plant(load(belt=True))             # the same with the drive belt's measured slack (belt.json), closer to the robot
    p = Plant(load(belt=True, full=True))  # and with the body's full motion, no small-angle shortcuts (body.py)
    p.reset(roll=3.0, pitch=1.0)           # standing at these readings (not necessarily in balance)
    s = p.step(pwm_a, pwm_b, pwm_c, enabled=True)
    s['roll'], s['pitch'], s['yaw']        degrees, as the firmware reads them
    s['gyro_roll'], ...                    raw counts, 16.4 per deg/s
    s['enc_a'], s['enc_b']                 flywheel speed in status-line units (counts per tick / 20, cut towards 0)
    s['enc_c']                             drive wheel, counts per tick
    s['cnt_a'], s['cnt_b']                 the same flywheels in raw counts per tick (what the timers hold)

Signs are those of the data pack: the arguments are its pwm_a, pwm_b and pwm_c columns.

Faults and conditions (attributes, change them at any time):
    held        True: hands hold the robot on the floor: the angles do not answer and the drive wheel cannot roll;
                'air': held off the floor, the drive wheel turns freely. The flywheels turn in both cases
    hands       None: they hold like a clamp. (Hz, damping ratio, play in deg): they give way, like a spring with a damper and some play, on all three
                angles, from where they took it (dyn.hand). Only with the body's full motion; set together with held
    block_a, block_b, block_c   True: that wheel cannot turn
    floor       scale of the floor's friction against turning (1 = the recorded hard floor; a held spin gains about 60 a second)
    resist, slope   the floor under the drive wheel (dyn.ground): rolling resistance as the lean it can hold, deg (carpet: about 3), and the
                slope, deg, positive uphill. Both 0 = the recorded floor. Only with the body's full motion
    push(roll=, pitch=, yaw=, seconds=)   an outside push, in deg/s2
    roll_balance, pitch_balance           where it really balances (the zeros stored in the robot are 3.0 and 1.0)
    fallen      set once it lies on the floor; it stays there
"""
import json
import math
import os
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import body
import dyn

ROOT = pathlib.Path(__file__).resolve().parent
NUMBERS = pathlib.Path(os.environ.get('UNICYCLE_MODEL') or ROOT)   # another folder with params.json and belt.json: a fit on trial
DT = dyn.DT

def load(which='nominal', belt=False, full=False):
    """'nominal' -> one parameter set; 'spread' -> list of all fitted variants (the nominal first). belt: the drive with a
    slack belt, each variant with its own fit of it. full: the body as in body.py, with its reasoned ratios."""
    j = json.loads((NUMBERS / 'params.json').read_text()); sets = [j['nominal']] + j['spread']
    if belt:
        b = json.loads((NUMBERS / 'belt.json').read_text())
        for p, q in zip(sets, [b['nominal']] + b['spread']): p['pitch'] = {'w2': p['pitch']['w2'], 'ng': p['pitch']['ng'], **q}
    if full:
        for p in sets: p['body'] = dict(body.BODY)
    return sets[0] if which == 'nominal' else sets

class Plant:
    def __init__(self, params=None, seed=0):
        self.P = json.loads(json.dumps(params or load())); self.rng = np.random.default_rng(seed)
        self.side = {k: (tuple(v) if isinstance(v, list) else float(v)) for k, v in self.P['side'].items()}
        self.pit = {k: (tuple(v) if isinstance(v, list) else float(v)) for k, v in self.P['pitch'].items()}
        self.body = self.P.get('body'); self.belt = 'slack' in self.pit; self.sen = self.P['sense']; self.place = self.P['place']
        self.roll_balance = self.place['roll_balance']; self.pitch_balance = self.place['pitch_balance']
        self.held = False; self.hands = self.grip = None; self.block_a = self.block_b = self.block_c = False; self.floor = 1.0; self.resist = self.slope = 0.0
        self.reset()

    def reset(self, roll=None, pitch=None, yaw=0.0, sa=0.0, sb=0.0, v=0.0):
        """Upright and still at these readings. Default: exactly in balance."""
        self.x = 0.0; self.arc = 0.0                   # drive wheel position, counts; heading change of this tick from rolling
        self.p = dict(th=0.0, om=0.0, v=float(v), ua=0.0, gap=0.0, vm=float(v), vb=float(v), vr=float(v), ar=0.0, roll_z=0.0)
        r = 0.0 if roll is None else roll - self.balance_roll(); th = 0.0 if pitch is None else pitch - self.pitch_balance
        self.s = dict(sa=float(sa), sb=float(sb), r=float(r), wr=0.0, wy=0.0, y=float(yaw), patch_z=0.0, patch_u=0.0)
        self.p = dict(th=float(th), om=0.0, v=float(v), ua=0.0, gap=0.0, vm=float(v), vb=float(v), vr=float(v), ar=0.0, roll_z=0.0)
        self.line = [(0.0, 0.0, 0.0)] * 12             # commands on their way to the motors
        self.acts = [0.0, 0.0]                         # what the reaction wheels' drivers act on
        self.unrest = [0.0, 0.0]                       # the slow pushes now, in units of their sd
        self.wander = 0.0                              # the wandering twist now, in units of its sd
        self.ring = (0.0, 0.0)                         # the frame's own swing at the sensor: deg, deg/s
        self.frac = [0.0, 0.0, 0.0]; self.grip = None; self.pushes = []; self.fallen = False; self.lying = None; self.t = 0
        return self.sense(0, 0, 0)

    def rolling(self):
        """The wheel's own speed, counts per tick: the encoder's, unless a slack belt is between them."""
        return self.p['vb' if self.belt else 'v']

    def balance_roll(self):
        """The sideways balance point moves with the place on the floor and a little with the driving speed (seen in every
        recorded run; cause open: tyre, floor, or the recorder's USB cable)."""
        q = self.place; w = 2 * math.pi / q['wob_counts']
        return self.roll_balance + q['wob_roll'] * (math.sin(w * self.x + q['wob_phase']) - math.sin(q['wob_phase'])) + q['wob_speed'] * self.rolling()

    def push(self, roll=0.0, pitch=0.0, yaw=0.0, seconds=0.1):
        self.pushes.append([roll, pitch, yaw, int(round(seconds / DT))])

    def delayed(self, lag, k):
        i = int(lag); f = lag - i; a = self.line[-1 - i][k]; b = self.line[-2 - i][k]; return a * (1 - f) + b * f

    def step(self, pwm_a, pwm_b, pwm_c, enabled=True):
        en = bool(enabled); self.t += 1
        rise = self.side.get('rise', (0.0, 0.0))                  # the drivers let a command rise only so fast (dyn.driver)
        self.acts = [float(dyn.driver(np.float64(a), np.float64(u if en else 0.0), r)) for a, u, r in zip(self.acts, (pwm_a, pwm_b), rise)]
        self.line.append((self.acts[0], self.acts[1], float(pwm_c) if en else 0.0)); self.line.pop(0)
        ua, ub = self.delayed(self.side['lagf'], 0), self.delayed(self.side['lagf'], 1); uc = -self.delayed(self.pit['lag'], 2)
        pr, pp, py = (float(self.rng.normal(0, self.sen[k])) for k in ('jolt_roll', 'jolt_pitch', 'jolt_yaw'))   # small jolts: floor, bearings, cables
        if 'unrest' in self.sen:                       # slow pushes nothing in the equations explains, made from the same jolts: sd front to back, sideways (deg/s2), Hz
            sd_p, sd_r, hz = self.sen['unrest']; keep = math.exp(-2 * math.pi * hz * DT); new = math.sqrt(1 - keep * keep)
            self.unrest = [keep * q + new * x / (self.sen[k] or 1.0) for q, x, k in zip(self.unrest, (pr, pp), ('jolt_roll', 'jolt_pitch'))]
            pr += sd_r * self.unrest[0]; pp += sd_p * self.unrest[1]
        if 'wander' in self.sen:                       # a twist about the vertical that wanders, and more so the faster the wheel rolls: deg/s2, deg/s2 per count a tick, Hz (bench day 6)
            still, roll, hz = self.sen['wander']; keep = math.exp(-2 * math.pi * hz * DT)
            self.wander = keep * self.wander + math.sqrt(1 - keep * keep) * py / (self.sen['jolt_yaw'] or 1.0)
            py += (still + roll * abs(self.rolling())) * self.wander
        for q in self.pushes: pr += q[0]; pp += q[1]; py += q[2]; q[3] -= 1
        self.pushes = [q for q in self.pushes if q[3] > 0]
        hold = 1.0 if (self.held or self.fallen) else 0.0; soft = bool(self.held and self.hands); air = soft and self.held == 'air'
        if soft:
            now = (self.s['r'] + self.balance_roll(), self.p['th'] + self.pitch_balance, self.s['y'])
            self.grip = self.grip or now; hold = 1.0 if self.fallen else 0.0
            pr += dyn.hand(self.hands, now[0] - self.grip[0], self.s['wr']); pp += dyn.hand(self.hands, now[1] - self.grip[1], self.p['om'])
            py += dyn.hand(self.hands, now[2] - self.grip[2], self.s['wy'])
        else: self.grip = None
        b0 = self.balance_roll(); s0 = self.s
        if self.block_a: s0['sa'] = 0.0
        if self.block_b: s0['sb'] = 0.0
        stuck = 1.0 if (self.block_c or self.held is True) else 0.0
        if self.body:
            on_floor = (self.resist or self.slope) and self.held != 'air'
            load = dyn.ground(self.pit, self.resist, self.slope, self.body['lever']) if on_floor else (0., 0., 0.)
            s, p = dyn.full_step(self.side, self.pit, self.body, s0, self.p, ua, ub, uc, en, hold, pr, py, pp, 0.0 if air else self.floor, stuck, (self.block_a, self.block_b), load, air)
        else:
            s = dyn.side_step(self.side, s0, ua, ub, en, v=self.rolling(), hold=hold, push_r=pr, push_y=py, floor=self.floor)
            p = (dyn.belt_step if self.belt else dyn.pitch_step)(self.pit, self.p, uc, hold=hold, push=pp, block=stuck)
        if self.block_a: s['sa'] = 0.0
        if self.block_b: s['sb'] = 0.0
        if 'vib' in self.side:                         # the frame rings under the reaction wheels' torque, and the angle sensor sits on it (dyn.ring)
            self.ring = dyn.ring(self.side['vib'], self.ring, ((s['sa'] - s0['sa']) - (s['sb'] - s0['sb'])) / DT)
        self.s = {k: float(v) for k, v in s.items()}; self.p = {k: float(v) for k, v in p.items()}
        self.x += self.rolling(); self.arc = 0.0 if air else self.place['arc'] * self.rolling()          # rolling carries the heading along a slight arc
        self.s['y'] += self.arc
        self.s['r'] += b0 - self.balance_roll()        # the reading stays, the balance point moved under it
        if not self.fallen and (abs(self.s['r']) > 22 or abs(self.p['th']) > 22):
            self.fallen = True; side = abs(self.s['r']) > 22
            self.lying = (math.copysign(75.0, self.s['r']), self.p['th']) if side else (self.s['r'], math.copysign(95.0, self.p['th']))
        if self.fallen:
            self.s['r'], self.p['th'] = self.lying; self.s['wr'] = self.s['wy'] = self.p['om'] = 0.0
        return self.sense(*self.counts())

    def counts(self):
        out = []
        for k, v in enumerate((self.s['sa'] * 20, self.s['sb'] * 20, self.p['v'])):
            self.frac[k] += v; c = round(self.frac[k]); self.frac[k] -= c; out.append(c)
        return out

    def sense(self, ca, cb, cc):
        n = self.rng.normal; q = self.sen; on = 1.0 if self.t else 0.0
        g = lambda rate, scale, sd: float(round(rate / scale * 16.4 + n(0, 1.0 + on * sd)))
        return dict(roll=self.s['r'] + self.ring[0] + self.balance_roll() + n(0, q['angle']), pitch=self.p['th'] + self.pitch_balance + n(0, q['angle']),
                    yaw=self.s['y'] + n(0, q['angle']),
                    gyro_roll=g(self.s['wr'] + self.ring[1], q['scale_roll'], q['gyro_roll']), gyro_pitch=g(self.p['om'], q['scale_pitch'], self.pit['ng']),
                    gyro_yaw=g(self.s['wy'] + self.arc / DT, q['scale_yaw'], q['gyro_yaw']),
                    enc_a=float(int(ca / 20)), enc_b=float(int(cb / 20)), enc_c=float(cc), cnt_a=int(ca), cnt_b=int(cb))
