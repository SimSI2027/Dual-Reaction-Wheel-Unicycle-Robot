// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The test conductor (app/src/BalanceControl.Core/Conductor/TestConductor.cs): leads through a hands-on test, one short instruction at a time. The scripts are the
// Windows app's own files. As there it can neither arm nor start the robot: it reads the session's state and says what comes next, nothing more.

const plain = v => `${v < -0.05 ? 'minus ' : ''}${Math.abs(v).toFixed(1)}`, whole = v => `${v < 0 ? 'minus ' : ''}${Math.abs(v).toFixed(0)}`;

export class Conductor {
  /** state(): what the checks look at. say(text): the app's voice. */
  constructor(scripts, state, say) {
    Object.assign(this, { scripts, state, say, script: null, at: 0, note: '', result: null, outcomes: [] });
  }

  get step() { return this.script?.steps[this.at] ?? null; }

  begin(id) {
    this.script = this.scripts.find(s => s.id === id) ?? null;
    Object.assign(this, { at: 0, note: '', result: null, outcomes: [] });
    if (this.step) this.say(this.step.say);
  }

  end() { this.script = null; this.note = ''; }

  /** One of the words the Windows app listens for. */
  word(word) {
    const now = this.state();
    if (word === 'angle') { this.tell(now.live ? `Sideways ${plain(now.lean[0])}, front to back ${plain(now.lean[1])}.` : 'No live readings.'); return; }
    if (word === 'wheels') { this.tell(now.live ? `Wheel A ${whole(now.wheels[0])}, wheel B ${whole(now.wheels[1])}, drive ${whole(now.wheels[2])}.` : 'No live readings.'); return; }
    if (word === 'status') {
      this.tell([!now.connected ? 'Not connected' : now.live ? 'Connected' : 'Connected, but no live readings', now.running ? 'running' : now.armed ? 'armed' : 'disarmed',
        ...(now.live ? [`battery ${now.volts.toFixed(1)} volts`] : []), ...(now.running ? [`${now.left.toFixed(0)} seconds left`] : [])].join(', ') + `.${this.script ? ` ${this.progress}.` : ''}`);
      return;
    }
    if (!this.step) return;
    if (word === 'ready') {
      const missing = this.missing(this.step.check, now);
      if (missing) this.tell(missing); else this.move('done', 1);
    } else if (word === 'skip') this.move('skipped', 1);
    else if (word === 'back' && this.at > 0) this.move(null, -1);
    else { this.note = ''; this.say(this.step.say); }
  }

  tell(text) { this.note = text; this.say(text); }

  move(outcome, by) {
    if (by > 0) this.outcomes[this.at] = outcome; else this.outcomes.length = this.at - 1;
    this.at += by;
    this.note = '';
    if (this.step) { this.say(this.step.say); return; }
    const skipped = this.script.steps.filter((_, i) => this.outcomes[i] === 'skipped');
    this.result = { title: this.script.title, done: this.script.steps.length - skipped.length, of: this.script.steps.length, skipped: skipped.map(s => s.say) };
    this.script = null;
    this.say('That was all. Thank you.');
  }

  /** Steps that go on by themselves: the app sees that it happened. */
  watch() { if (this.step?.auto && this.missing(this.step.check, this.state()) === null) this.move('done', 1); }

  get progress() { return `Step ${Math.min(this.at + 1, this.script.steps.length)} of ${this.script.steps.length}`; }

  /** Why the step is not done yet, in words that can be spoken; null when it is. */
  missing(check, now) {
    if (!check) return null;
    if (check === 'disconnected') return now.connected ? 'It is still connected.' : null;
    if (check === 'run-over') return now.running ? 'It is still running.' : null;
    if (check === 'disarmed') return now.armed ? 'It is still armed. Disarm first.' : null;
    if (!now.connected) return 'The robot is not connected.';
    if (!now.live) return 'No live readings from the robot.';
    return {
      lying: now.lies ? null : 'It does not look as if it is lying down.',
      upright: now.upright ? null : 'Not near upright yet.',
      'settings-read': now.lies && !now.running ? null : 'The app is still reading its settings. Leave it lying.',
      'record-point': now.held ? null : 'It is not held still at its balance point.',
      supervised: now.supervised ? null : 'Supervised verification is off.',
      armed: now.armed ? null : 'It is not armed. That needs the key at the computer.',
      running: now.running ? null : 'It does not run.',
    }[check] ?? null;
  }
}
