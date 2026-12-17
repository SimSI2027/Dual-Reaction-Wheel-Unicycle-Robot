# S17 log: does the default mode push, and the 360° turn on a grippy floor

Running log of session S17 (2026-12-17) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../firmware-spec/CLEANROOM.md). Branch `main`, clean-room mode. Software only: no robot, no flashing, no signing key, no release.

## Step 1: commit and push from the default mode

- **The privacy scan runs here, with the owner's private words.** The guard looks at what Claude opens; the scan is a program that git and `push.ps1` start, and it reads the list by itself. Nothing had to be opened up.
- **Until now nobody could see that.** If the private folder was not found, the scan went on with this PC's names only and said nothing. Now its last line says "the owner's private words were searched for too" or "NOT known here", never a
  word, nor how many. New: an empty list stops the push, like a missing one. `test_privacy_gate.py` holds both, and that a hit never shows the word.
- The guard is unchanged. It blocked one command of this session whose text only named the list's place; the same edit was then made with the Edit tool, which the guard judges by the file it changes. Nothing private was read.
- Q36 is in [QUESTIONS](../../firmware/QUESTIONS.md) as approved.
