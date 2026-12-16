"""The plant's equations, many lanes at once (numpy). Our own model, fitted to our own recordings; no vendor content.

Units are the firmware's: angles in degrees, rates in deg/s, flywheel speed in status-line units (counts per 5 ms / 20),
drive wheel in counts per 5 ms, commands in PWM (flywheels +-3500, drive +-6000).

Sideways (roll) and heading (yaw), two flywheels A and B:
    flywheels: see fly_step (a motor that pushes but does not hold back, plus friction)
    d2r/dt2 = w2 (r - tk clip(r, +-tr)) + kr (dsA - dsB)/dt - dr dr/dt + kyr yawrate * (sA + sB)/100
              r = lean away from balance; the tyre is wide, so within +-tr the fall is slower by the share tk
    d2y/dt2 = -kz (dsA + dsB)/dt - floor(yawrate)    floor = Coulomb cz (less while the drive wheel rolls) + viscous dz
Front to back (pitch), drive wheel: motor lag, Stribeck friction (the dead zone), play between motor and wheel:
    see pitch_step. With a slack belt between the motor (and its encoder) and the wheel: see belt_step.
Sideways, heading and front to back are three separate motions here, with sin x = x and cos x = 1. full_step has the same motors and
the body without these shortcuts (body.py).
"""
import numpy as np

import body

DT = .005

FLY = ('kw', 'b', 'c', 'kb', 'cb', 'f', 'f0')
SIDE = ('lagf', 'w2r', 'tk', 'tr', 'kr', 'dr', 'kz', 'cz', 'dz', 'czv', 'kyr', 'kyv')
PITCH = ('w2', 'c', 'cv', 'kv', 'tau', 'us', 'uc', 'vs', 'lag', 'ta', 'cu', 'ng', 'play')
BELT = ('kv', 'tau', 'us', 'uc', 'vs', 'lag', 'ta', 'slack', 'coast', 'stretch', 'c', 'cv', 'free')

def fly_step(p, s, u, en, h):
    """One flywheel, one substep. The motor only pushes: forward once the command is above what the present speed needs
    (b |s| + c), backward (braking) when the command is reversed; in between the wheel only feels its friction f.
    p = (kw, b, c, kb, cb, f, f0): push gain, speed term, dead band, brake gain, brake dead band, friction with the driver
    on, friction with it off (all friction as deceleration, units/s2). Returns new speed and its acceleration."""
    kw, b, c, kb, cb, f, f0 = p
    moving = np.abs(s) > 1e-9; d = np.where(moving, np.sign(s), np.sign(u)); ud = u * d; sp = np.abs(s)
    m = np.where(ud >= 0, kw * np.maximum(ud - b * sp - c, 0), -kb * np.maximum(-ud - cb, 0))
    m = np.where(en, m, 0.); fr = np.where(en, f, f0)
    a = np.where(moving, m - fr, np.maximum(m - fr, 0))          # in the direction d
    nsp = sp + a * h; nsp = np.maximum(nsp, 0)                    # friction and braking stop it at zero, never reverse it
    ns = d * nsp
    return ns, (ns - s) / h

def side_step(P, st, ua, ub, en, v=0., sub=2, hold=0., push_r=0., push_y=0., floor=1.):
    """Roll, yaw and both flywheels, one 5 ms tick. st = dict(sa, sb, r, wr, wy, y); r is the lean away from balance.
    v: drive wheel speed (counts per tick). hold: 1 = the robot is held (angles do not answer). floor: friction scale."""
    h = DT / sub; sa, sb, r, wr, wy, y = st['sa'], st['sb'], st['r'], st['wr'], st['wy'], st['y']
    for _ in range(sub):
        sa, aa = fly_step(P['fa'], sa, ua, en, h)
        sb, ab = fly_step(P['fb'], sb, ub, en, h)
        acc_r = P['w2r'] * (r - P['tk'] * np.clip(r, -P['tr'], P['tr'])) + P['kr'] * (aa - ab) - P['dr'] * wr + P['kyr'] * wy * (sa + sb) / 100 + push_r
        drive = -P['kz'] * (aa + ab) + P['kyv'] * v + push_y
        cz = floor * P['cz'] / (1 + P['czv'] * np.abs(v)); dz = floor * P['dz']
        stuck = (np.abs(wy) < .5) & (np.abs(drive) < cz)
        acc_y = np.where(stuck, -wy / h, drive - cz * np.where(np.abs(wy) < .5, np.sign(drive), np.sign(wy)) - dz * wy)
        nwy = wy + acc_y * h; nwy = np.where((nwy * wy < 0) & (np.abs(drive) < cz), 0., nwy)
        wr = (wr + acc_r * h) * (1 - hold); r = r + wr * h
        wy = nwy * (1 - hold); y = y + wy * h
    return dict(sa=sa, sb=sb, r=r, wr=wr, wy=wy, y=y)

def drive_substep(P, st, u, h, block=0.):
    """The drive motor and its wheel for h seconds, without a belt. Returns the new state, how fast the wheel's speed changes (counts per
    tick, per second) and what else this does to the pitch rate (deg/s2). th and om are not touched."""
    v, ua, gap, vm = st['v'], st['ua'], st['gap'], st['vm']
    ua = ua + (u - ua) * h / np.maximum(P['ta'], h)
    F = P['uc'] + np.maximum(P['us'] - P['uc'], 0) * np.exp(-(v / P['vs']) ** 2)
    slow = np.abs(v) < .06; stick = slow & (np.abs(ua) < P['us'])
    s = np.where(slow, np.sign(ua), np.sign(v)); a = (P['kv'] * (ua - s * F) - v) / P['tau']
    a = np.where(stick, -v / h, a); nv = v + a * h; a = np.where((nv * v < 0) & (np.abs(ua) < P['us']), -v / h, a)
    v = (v + a * h) * (1 - block)
    gap = gap + v * h / DT; over = np.abs(gap) > P['play'] / 2
    nvm = np.where(over, v, vm * np.exp(-h / .05)); gap = np.clip(gap, -P['play'] / 2, P['play'] / 2)
    am = np.clip((nvm - vm) / h, -400, 400); vm = vm + am * h
    return dict(st, v=v, ua=ua, gap=gap, vm=vm), am, P['cv'] * vm + P['cu'] * ua / 1000 * over

def pitch_step(P, st, u, sub=4, hold=0., push=0., block=0.):
    """Pitch and the drive wheel, one 5 ms tick. st = dict(th, om, v, ua, gap, vm); u = the command that reaches the motor
    now (PWM, sign: positive drives the encoder positive). th is the lean away from balance.
    block: 1 = the wheel cannot turn."""
    h = DT / sub
    for _ in range(sub):
        st, am, more = drive_substep(P, st, u, h, block)
        om = (st['om'] + (P['w2'] * st['th'] + P['c'] * am + more + push) * h) * (1 - hold)
        st = dict(st, om=om, th=st['th'] + om * h)
    return st

def belt_substep(P, st, u, h, block=0.):
    """As drive_substep, with a slack belt between the motor and the wheel: see belt_step."""
    v, ua, gap, vm, vb = (st[k] for k in ('v', 'ua', 'gap', 'vm', 'vb'))
    share = lambda tc: 1 - np.exp(-h / np.maximum(tc, 1e-5))
    half = P['slack'] / 2
    ua = ua + (u - ua) * share(P['ta'])
    F = P['uc'] + np.maximum(P['us'] - P['uc'], 0) * np.exp(-(v / P['vs']) ** 2)
    slow = np.abs(v) < .06; weak = np.abs(ua) < P['us']
    goal = P['kv'] * (ua - np.where(slow, np.sign(ua), np.sign(v)) * F)
    tau = P['tau'] * np.where(np.abs(gap) < half - 1e-9, P['free'], 1.)
    nv = goal + (v - goal) * np.exp(-h / tau)
    v = np.where(weak & (slow | (nv * v < 0)), 0., nv) * (1 - block)
    vm = vm * np.exp(-h / P['coast']) * (1 - block)
    gap = gap + (v - vm) * h / DT
    over = np.where(np.abs(gap) > half, gap - np.sign(gap) * half, 0.) * (1 - block)
    vm = vm + over * DT / h; gap = np.clip(gap, -half, half)
    nvb = vb + (vm - vb) * share(P['stretch'])
    return dict(st, v=v, ua=ua, gap=gap, vm=vm, vb=nvb), (nvb - vb) / h, P['cv'] * nvb

def belt_step(P, st, u, sub=2, hold=0., push=0., block=0.):
    """Pitch and a drive wheel behind a slack belt, one 5 ms tick. st = dict(th, om, v, ua, gap, vm, vb): v the motor's speed
    (what the encoder counts), vm the wheel's, vb the wheel's after the belt's stretch (what the body feels and the floor sees).
    The motor runs free (with its lag shortened by `free`) until the slack is used up; a wheel that nobody drives slows down
    with the time constant `coast`. u, th, block as in pitch_step. Fitted by scripts/belt.py (belt.json)."""
    h = DT / sub
    for _ in range(sub):
        st, am, more = belt_substep(P, st, u, h, block)
        om = (st['om'] + (P['w2'] * st['th'] + P['c'] * am + more + push) * h) * (1 - hold)
        st = dict(st, om=om, th=st['th'] + om * h)
    return st

def full_step(S, P, B, side, pitch, ua, ub, uc, en, hold=0., push_r=0., push_y=0., push_p=0., floor=1., block=0., stuck=(False, False)):
    """side_step and belt_step or pitch_step together, with the body as body.py has it. One robot, not many lanes. S, P: the side's and
    the pitch's parameters; B: body.BODY or like it; side, pitch: their states. stuck: reaction wheel A, B cannot turn against the body, and
    so does not push it either (in side_step it still does). Returns the new states."""
    belt = 'slack' in P; sub = 2 if belt else 4; h = DT / sub; H = DT / 2; s, p = dict(side), dict(pitch)
    for i in range(sub):
        if i % (sub // 2) == 0:                      # the reaction wheels' motors in halves of a tick, as fitted
            s['sa'], aa = fly_step(S['fa'], s['sa'], ua, en, H)
            s['sb'], ab = fly_step(S['fb'], s['sb'], ub, en, H)
            if stuck[0]: s['sa'], aa = 0., 0.
            if stuck[1]: s['sb'], ab = 0., 0.
        p, am, more = (belt_substep if belt else drive_substep)(P, p, uc, h, block)
        v = p['vb' if belt else 'vm']; r, wr, wy = s['r'], s['wr'], s['wy']
        extra = (-S['w2r'] * S['tk'] * np.clip(r, -S['tr'], S['tr']) - S['dr'] * wr + S['kyr'] * wy * (s['sa'] + s['sb']) / 100 + push_r,
                 more + push_p, S['kyv'] * v + push_y)
        coulomb = floor * S['cz'] / (1 + S['czv'] * abs(v))
        ar, ap, ay, drive = body.accelerations((S['w2r'], P['w2'], S['kr'], S['kz'], P['c']), B, (r, p['th'], wr, p['om'], wy),
                                               (v, am), (s['sa'], s['sb']), (aa, ab), extra, (coulomb, floor * S['dz'], h))
        nwy = wy + ay * h; nwy = 0. if nwy * wy < 0 and abs(drive) < coulomb else nwy
        s['wr'] = (wr + ar * h) * (1 - hold); s['r'] = r + s['wr'] * h
        s['wy'] = nwy * (1 - hold); s['y'] = s['y'] + s['wy'] * h
        p['om'] = (p['om'] + ap * h) * (1 - hold); p['th'] = p['th'] + p['om'] * h
    return s, p
