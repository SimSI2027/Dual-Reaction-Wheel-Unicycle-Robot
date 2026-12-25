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
import math

import numpy as np

import body

DT = .005

FLY = ('kw', 'b', 'c', 'kb', 'cb', 'f', 'f0')
SIDE = ('lagf', 'w2r', 'tk', 'tr', 'kr', 'dr', 'kz', 'cz', 'dz', 'czv', 'kyr', 'kyv')
PITCH = ('w2', 'c', 'cv', 'kv', 'tau', 'us', 'uc', 'vs', 'lag', 'ta', 'cu', 'ng', 'play')
BELT = ('kv', 'tau', 'us', 'uc', 'vs', 'lag', 'ta', 'slack', 'coast', 'stretch', 'c', 'cv', 'free')

def twisting(side, v):
    """The speed the rolling wheel's twist (kyv) answers to. Flight 1 (2026-12-24): rolling winds the reaction wheels by the second, the same at 0.10, 0.20 and
    0.26 m/s, so the twist grows with the speed only up to side['kyv_most'] counts a tick and stays there. Without that entry, or with 0: as before, no bound."""
    most = side.get('kyv_most', 0.)
    return np.clip(v, -most, most) if most > 0 else v


def driver(acts, u, rise):
    """A reaction wheel's driver, one tick: what it acts on, from what it acted on and the command now (PWM). The size follows a larger
    command by `rise` PWM a tick and a smaller one at once; after a reversal it begins at nothing. rise <= 0: it follows at once (the
    model as it was until 2026-12-20). Seen in the recordings of the open firmware 2.0.0, whose commands change sign almost every tick;
    the older programs' never did, and for them it changes nothing (scripts/motors.py, results/motors.md). It sits in front of the
    delay (lagf): plant.py applies it to the command as it comes in."""
    if rise <= 0: return u * 1.
    had = np.where(u * acts < 0, 0., np.abs(acts))
    return np.sign(u) * np.minimum(np.abs(u), had + rise)

def ring(vib, state, opposed_acc):
    """The frame's own swing at the angle sensor, one tick: vib = (Hz, damping ratio, deg/s2 of it per unit/s2 of A - B). state = (deg, deg/s),
    added to what the sensor reads sideways; opposed_acc: the reaction wheels' accelerations apart over this tick, taken as steady. Exact
    for that, so 5 ms steps are fine at 50 Hz. The body itself does not feel it."""
    hz, damping, gain = vib; w = 2 * math.pi * hz; q, dq = state
    rest = gain * opposed_acc / (w * w)                              # where it would settle
    wd = w * math.sqrt(max(1 - damping * damping, 1e-9)); e = math.exp(-damping * w * DT); c, s = math.cos(wd * DT), math.sin(wd * DT)
    x, v = q - rest, dq
    return (rest + e * (x * c + (v + damping * w * x) / wd * s), e * (v * c - (w * w * x + damping * w * v) / wd * s))

def sway(P, st, v, h):
    """What the body feels of the drive: with P['sway'] = (Hz, damping ratio) the motor's speed v (what the encoder counts) through a second-order
    answer, one substep, exact for a speed that is steady over it: the drive train is springy (results/motors.md: the pitch gyro answers a count
    of encoder speed 2.4 times as strongly at 15 Hz as at 5, and hardly at 30), and the slack that the encoder shows is none for the body. st['vr'],
    st['ar']: that speed and how fast it changes. Without P['sway']: None, and the belt's stretch stays a plain lag behind the wheel.
    Returns (new vr, new ar)."""
    if 'sway' not in P: return None
    hz, damping = P['sway']; w = 2 * math.pi * hz
    wd = w * math.sqrt(max(1 - damping * damping, 1e-9)); e = math.exp(-damping * w * h); c, s = math.cos(wd * h), math.sin(wd * h)
    x, dx = st.get('vr', 0.) - v, st.get('ar', 0.)
    return v + e * (x * c + (dx + damping * w * x) / wd * s), e * (dx * c - (w * w * x + damping * w * dx) / wd * s)

def tyre(P, st, v, h):
    """How the tyre resists rolling, one substep, exact: with P['tyre'] = (deg/s2 the body gets once it rolls, counts) the resistance builds up over
    about that many counts after every reversal, like a spring, and then stays (Dahl's friction). st['roll_z']: how far it is built up, counts.
    The body gets it against the way the drive's encoder turns. Without P['tyre']: none, as the model was until 2026-12-21. Fitted by
    scripts/tyre.py from every long run (results/tyre.md). A third number (S25): the speed, counts a tick, at which half of it is left; the drives of
    bench day 6 ran as if it were less than half of what standing needs. Returns (new roll_z, deg/s2)."""
    if 'tyre' not in P: return st.get('roll_z', 0.), 0.
    most, reach, fades = (*P['tyre'], 0.)[:3]; end = np.sign(v) * reach
    z = end + (st.get('roll_z', 0.) - end) * np.exp(-np.abs(v) * h / DT / reach) if v else st.get('roll_z', 0.)
    return z, -most * z / reach / (1 + (v / fades) ** 2 if fades else 1)

def patch(S, side, v, h, floor):
    """How the floor holds the heading, one substep: with S['patch'] = (most, reach, counts, viscous, twist) the tyre's patch is twisted by the turning
    body like a spring (deg/s2: most x twisted / reach), gives way after about `reach` deg of turning, and lets go of its twist while the wheel
    rolls, within about `counts` of it. So a steady twisting push (twist, deg/s2: cable, floor, a leaning wheel; its cause is open) that a
    standing wheel holds for ever turns a robot that rocks on its wheel slowly round. It takes the place of cz, dz and czv; without it they
    stay. Fitted by scripts/tyre.py (results/tyre.md). side['patch_z']: deg twisted. Returns (new patch_z, deg/s2, viscous).
    S['patch_rocks'] (counts; flights 1 and 2, results/flights-1-2-fit.md): fresh rubber comes under the wheel only as it rolls on one way, so a wheel that
    rocks to and fro within so many counts lets little go. side['patch_u'] (written here): counts rolled one way, up to that.
    Without the entry, or with 0: every count lets go, as before."""
    most, reach, counts, viscous, twist = S['patch']; wy = side['wy']
    rolling = np.abs(v) / DT / counts
    rocks = S.get('patch_rocks', 0.)
    if rocks > 0:
        u = side.get('patch_u', 0.); end = np.where(v > 0, rocks, np.where(v < 0, -rocks, u))
        u = side['patch_u'] = end + (u - end) * np.exp(-np.abs(v) * h / DT / rocks)
        rolling = rolling * (u / rocks) ** 2
    if floor <= 0: return wy * 0., 0., 0.
    z = (side.get('patch_z', 0.) + wy * h) / (1 + (np.abs(wy) / reach + rolling) * h)
    return z, twist - floor * most * z / reach, floor * viscous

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
    h = DT / sub; sa, sb, r, wr, wy, y, z = st['sa'], st['sb'], st['r'], st['wr'], st['wy'], st['y'], st.get('patch_z', 0.)
    tyre_state = dict(patch_u=st.get('patch_u', 0.))
    for _ in range(sub):
        sa, aa = fly_step(P['fa'], sa, ua, en, h)
        sb, ab = fly_step(P['fb'], sb, ub, en, h)
        acc_r = P['w2r'] * (r - P['tk'] * np.clip(r, -P['tr'], P['tr'])) + P['kr'] * (aa - ab) - P['dr'] * wr + P['kyr'] * wy * (sa + sb) / 100 + push_r
        drive = -P['kz'] * (aa + ab) + P['kyv'] * twisting(P, v) + push_y
        cz = floor * P['cz'] / (1 + P['czv'] * np.abs(v)); dz = floor * P['dz']
        if 'patch' in P: tyre_state.update(wy=wy, patch_z=z); z, held, dz = patch(P, tyre_state, v, h, floor); drive = drive + held; cz = 0.
        stuck = (np.abs(wy) < .5) & (np.abs(drive) < cz)
        acc_y = np.where(stuck, -wy / h, drive - cz * np.where(np.abs(wy) < .5, np.sign(drive), np.sign(wy)) - dz * wy)
        nwy = wy + acc_y * h; nwy = np.where((nwy * wy < 0) & (np.abs(drive) < cz), 0., nwy)
        wr = (wr + acc_r * h) * (1 - hold); r = r + wr * h
        wy = nwy * (1 - hold); y = y + wy * h
    return dict(sa=sa, sb=sb, r=r, wr=wr, wy=wy, y=y, patch_z=z, patch_u=tyre_state['patch_u'])

def ground(P, resist, slope, lever=body.BODY['lever']):
    """What a floor asks of the drive wheel, for drive_substep, belt_substep and full_step (load). Not fitted: no recording has it. resist: rolling
    resistance, given as the lean (deg) it can hold, which is also the lean it takes to roll on (the robot once stood still 2.9 deg off
    its balance point on carpet). slope: deg, positive uphill. Returns (drag, pull, react): drag and pull as the change of wheel speed they
    are worth (counts per tick, per second), drag against the motion, pull always backward; react: deg/s2 the body gets, backward, for each of
    it that the motor carries. The motor's torque on the wheel acts on the body too: (1 - lever) of P['c'] is that share."""
    react = -P['c'] * (1 - lever)
    return P['w2'] * resist / react, P['w2'] * slope / (-P['c'] * lever), react

def carried(P, ua, v, load, stick):
    """The part of the load that goes through the motor while it is tight: all of it while it rolls, what the motor gives while it sticks."""
    drag, pull, _ = load
    return np.where(stick, np.clip(P['kv'] * ua / P['tau'], pull - drag, pull + drag), pull + np.sign(v) * drag)

def drive_substep(P, st, u, h, block=0., load=(0., 0., 0.)):
    """The drive motor and its wheel for h seconds, without a belt. Returns the new state, how fast the wheel's speed changes (counts per
    tick, per second) and what else this does to the pitch rate (deg/s2). th and om are not touched. load: see ground."""
    v, ua, gap, vm = st['v'], st['ua'], st['gap'], st['vm']
    ua = ua + (u - ua) * h / np.maximum(P['ta'], h)
    if load[2]: return _drive_loaded(P, st, ua, h, block, load)
    F = P['uc'] + np.maximum(P['us'] - P['uc'], 0) * np.exp(-(v / P['vs']) ** 2)
    slow = np.abs(v) < .06; stick = slow & (np.abs(ua) < P['us'])
    s = np.where(slow, np.sign(ua), np.sign(v)); a = (P['kv'] * (ua - s * F) - v) / P['tau']
    a = np.where(stick, -v / h, a); nv = v + a * h; a = np.where((nv * v < 0) & (np.abs(ua) < P['us']), -v / h, a)
    v = (v + a * h) * (1 - block)
    gap = gap + v * h / DT; over = np.abs(gap) > P['play'] / 2
    nvm = np.where(over, v, vm * np.exp(-h / .05)); gap = np.clip(gap, -P['play'] / 2, P['play'] / 2)
    am = np.clip((nvm - vm) / h, -400, 400); vm = vm + am * h
    return dict(st, v=v, ua=ua, gap=gap, vm=vm), am, P['cv'] * vm + P['cu'] * ua / 1000 * over

def _loaded_speed(P, ua, v, h, load, tau):
    """The motor's speed after h seconds with a load on it, and whether it sticks: as without one, but the load takes its share of the push."""
    drag, pull, _ = load
    F = P['uc'] + np.maximum(P['us'] - P['uc'], 0) * np.exp(-(v / P['vs']) ** 2)
    push = P['kv'] * ua - tau * pull                  # in counts per tick, as kv x PWM
    slow = np.abs(v) < .06; weak = np.abs(push) < P['kv'] * P['us'] + tau * drag
    goal = push - np.where(slow, np.sign(push), np.sign(v)) * (P['kv'] * F + tau * drag)
    nv = goal + (v - goal) * np.exp(-h / tau); stick = weak & (slow | (nv * v < 0))
    return np.where(stick, 0., nv), stick

def _drive_loaded(P, st, ua, h, block, load):
    v, stick = _loaded_speed(P, ua, st['v'], h, load, P['tau']); v = v * (1 - block); vm = st['vm']
    gap = st['gap'] + v * h / DT; over = np.abs(gap) > P['play'] / 2
    nvm = np.where(over, v, vm * np.exp(-h / .05)); gap = np.clip(gap, -P['play'] / 2, P['play'] / 2)
    am = np.clip((nvm - vm) / h, -400, 400); vm = vm + am * h
    return dict(st, v=v, ua=ua, gap=gap, vm=vm), am, P['cv'] * vm + P['cu'] * ua / 1000 * over - load[2] * carried(P, ua, v, load, stick)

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

def _belt_loaded(P, st, ua, h, block, load):
    """As belt_substep, with a load: on the motor while the belt is tight, on the loose wheel alone while it is not."""
    drag, pull, react = load; half = P['slack'] / 2; gap = st['gap']; loose = np.abs(gap) < half - 1e-9
    nothing = (0., 0., react)
    free, _ = _loaded_speed(P, ua, st['v'], h, nothing, P['tau'] * P['free']); tight, stick = _loaded_speed(P, ua, st['v'], h, load, P['tau'])
    v = np.where(loose, free, tight) * (1 - block); vm = st['vm'] * np.exp(-h / P['coast'])
    rolls = vm - pull * h; slower = np.sign(rolls) * np.maximum(np.abs(rolls) - drag * h, 0.)
    vm = np.where(loose, slower, vm) * (1 - block)
    gap = gap + (v - vm) * h / DT
    over = np.where(np.abs(gap) > half, gap - np.sign(gap) * half, 0.) * (1 - block)
    vm = vm + over * DT / h; gap = np.clip(gap, -half, half)
    nvb = st['vb'] + (vm - st['vb']) * (1 - np.exp(-h / np.maximum(P['stretch'], 1e-5)))
    felt = sway(P, st, v, h); z, held_back = tyre(P, st, v, h)
    if felt:
        return (dict(st, v=v, ua=ua, gap=gap, vm=vm, vb=nvb, vr=felt[0], ar=felt[1], roll_z=z), (felt[0] - st.get('vr', 0.)) / h,
                P['cv'] * nvb + held_back - np.where(loose, 0., react * carried(P, ua, v, load, stick)))
    return (dict(st, v=v, ua=ua, gap=gap, vm=vm, vb=nvb, roll_z=z), (nvb - st['vb']) / h,
            P['cv'] * nvb + held_back - np.where(loose, 0., react * carried(P, ua, v, load, stick)))

def belt_substep(P, st, u, h, block=0., load=(0., 0., 0.)):
    """As drive_substep, with a slack belt between the motor and the wheel: see belt_step."""
    v, ua, gap, vm, vb = (st[k] for k in ('v', 'ua', 'gap', 'vm', 'vb'))
    share = lambda tc: 1 - np.exp(-h / np.maximum(tc, 1e-5))
    half = P['slack'] / 2
    ua = ua + (u - ua) * share(P['ta'])
    if load[2]: return _belt_loaded(P, st, ua, h, block, load)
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
    felt = sway(P, st, v, h); z, held_back = tyre(P, st, v, h)
    if felt: return dict(st, v=v, ua=ua, gap=gap, vm=vm, vb=nvb, vr=felt[0], ar=felt[1], roll_z=z), (felt[0] - st.get('vr', 0.)) / h, P['cv'] * nvb + held_back
    return dict(st, v=v, ua=ua, gap=gap, vm=vm, vb=nvb, roll_z=z), (nvb - vb) / h, P['cv'] * nvb + held_back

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

def hand(hands, off, rate):
    """What hands that give way do to one angle, deg/s2: hands = (Hz, damping ratio, play in deg). `off`: how far the angle is from where they took it.
    Inside the play nothing; beyond it a spring and a damper, which push back and never on."""
    hz, damping, play = hands; over = abs(off) - play / 2
    if over <= 0: return 0.
    w = 2 * math.pi * hz; way = math.copysign(1., off)
    return -way * max(0., w * w * over + 2 * damping * w * rate * way)

def full_step(S, P, B, side, pitch, ua, ub, uc, en, hold=0., push_r=0., push_y=0., push_p=0., floor=1., block=0., stuck=(False, False), load=(0., 0., 0.), air=False):
    """side_step and belt_step or pitch_step together, with the body as body.py has it. One robot, not many lanes. S, P: the side's and
    the pitch's parameters; B: body.BODY or like it; side, pitch: their states. stuck: reaction wheel A, B cannot turn against the body, and
    so does not push it either (in side_step it still does). load: the floor under the drive wheel, see ground. air: there is none, so the
    drive wheel neither pushes nor turns the body (its own small reaction is left out). Returns the new states."""
    belt = 'slack' in P; sub = 2 if belt else 4; h = DT / sub; H = DT / 2; s, p = dict(side), dict(pitch)
    for i in range(sub):
        if i % (sub // 2) == 0:                      # the reaction wheels' motors in halves of a tick, as fitted
            s['sa'], aa = fly_step(S['fa'], s['sa'], ua, en, H)
            s['sb'], ab = fly_step(S['fb'], s['sb'], ub, en, H)
            if stuck[0]: s['sa'], aa = 0., 0.
            if stuck[1]: s['sb'], ab = 0., 0.
        p, am, more = (belt_substep if belt else drive_substep)(P, p, uc, h, block, load)
        v = p['vb' if belt else 'vm']; r, wr, wy = s['r'], s['wr'], s['wy']
        if air: v = am = more = 0.
        extra = (-S['w2r'] * S['tk'] * np.clip(r, -S['tr'], S['tr']) - S['dr'] * wr + S['kyr'] * wy * (s['sa'] + s['sb']) / 100 + push_r,
                 more + push_p, S['kyv'] * twisting(S, v) + push_y)
        coulomb, viscous = floor * S['cz'] / (1 + S['czv'] * abs(v)), floor * S['dz']
        if 'patch' in S:
            s['patch_z'], held, viscous = patch(S, s, v, h, floor); coulomb = 0.; extra = (*extra[:2], extra[2] + held)
        ar, ap, ay, drive = body.accelerations((S['w2r'], P['w2'], S['kr'], S['kz'], P['c']), B, (r, p['th'], wr, p['om'], wy),
                                               (v, am), (s['sa'], s['sb']), (aa, ab), extra, (coulomb, viscous, h))
        nwy = wy + ay * h; nwy = 0. if nwy * wy < 0 and abs(drive) < coulomb else nwy
        s['wr'] = (wr + ar * h) * (1 - hold); s['r'] = r + s['wr'] * h
        s['wy'] = nwy * (1 - hold); s['y'] = s['y'] + s['wy'] * h
        p['om'] = (p['om'] + ap * h) * (1 - hold); p['th'] = p['th'] + p['om'] * h
    return s, p
