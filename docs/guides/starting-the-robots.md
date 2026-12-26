# Starting the robots

Read the [safety rules](safety.md) first. The power switch is the only sure stop.

## Bike

In the app: Dashboard > **Start guide**, and let go on "Release now". By hand:

1. Switch off. Stand the bike up and hold the frame lightly where it feels weightless.
2. Switch on and keep it still while its display shows the start-up messages (about 3.5 s).
3. **Let go the moment the normal screen (`voltage:`) appears.** Held any longer, the reaction wheel runs up to full
   speed within about a second and cannot recover.
4. If that happens: lay the bike down, switch off for a few seconds, start again.

Why, and what was ruled out: [docs/devices/bike/startup-procedure.md](../devices/bike/startup-procedure.md).

## Unicycle (experimental)

Clear floor, doors closed, stairs blocked, safety glasses, battery above 24 V. Read the
[unicycle safety rules](../devices/unicycle/safety.md) and follow the
[first start plan](../devices/unicycle/first-start-plan.md) the first time.

1. Lay it down, switch it on and take your hands off. Connect in the app and wait until the Drive page says that the
   calm settings are in and the angles stand still.
2. First time: hold it upright and record the balance point three times. The app refuses to start if it is off.
3. Lay it down again. Turn on **supervised verification**, choose a run length (3, 10 or 30 s), go through the checklist
   and arm.
4. Turn on **Start by itself** and hold the robot upright. Once it is within 2° and still for a second, the app starts
   it. **Let go at once and step back.**
   With open firmware 2.2.0 this is easier: roughly upright is enough (3.5° sideways, 4.5° front to back). A tone gets higher and faster as
   you get nearer; the robot starts gently in your hands, and two rising notes say **let go**. It catches itself. About three starts of four
   end standing in simulation; this was not tried on the robot yet.
5. Letting go of a direction keeps it balancing. Space or Esc stops it. **When it stops, it falls**: that is what the mat is for.
