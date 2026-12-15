/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * T1: the 15 gains, the drive belt, the zeros and the features (CT-16 to CT-18, ST-3 bounds).
 * Built-in values lie within their bounds, a refused value changes nothing,
 * and no built-in page equals a page of the robot's original settings.
 */
#include <string.h>

#include "modules.h"
#include "t.h"

/* The pages the robot's original settings show (protocol/devices/unicycle.yaml). */
static const uint32_t ORIGINAL[3][5] = {{700, 3, 33, 5, 25}, {40, 8, 3, 1550, 3}, {50, 390, 100, 25, 30}};

int main(void)
{
    settings_t s, before;
    uint32_t lo, hi, def;

    settings_init();
    s = *settings_get();
    CHECK(settings_in_bounds(&s));
    CHECK_EQ(s.zero_roll_cd, 300);
    CHECK_EQ(s.zero_pitch_cd, 100);
    CHECK_EQ(s.features, 7); /* CT-17: all on after power-on */

    for (int page = 0; page < 3; page++) {
        CHECK(memcmp(&s.gain[5 * page], ORIGINAL[page], sizeof ORIGINAL[page]) != 0);
        CHECK(memcmp(&s.gain[5 * page], ORIGINAL[0], sizeof ORIGINAL[0]) != 0);
    }

    for (uint8_t slot = 0; slot < SETTINGS_GAINS; slot++) {
        settings_bounds(slot, &lo, &hi, &def);
        CHECK(lo <= def && def <= hi);
        CHECK(hi < 100000); /* CT-16: the settings frame carries five digits */
        CHECK_EQ(s.gain[slot], def);

        settings_init();
        CHECK(settings_set_gain(slot, lo));
        CHECK(settings_set_gain(slot, hi));
        CHECK_EQ(settings_get()->gain[slot], hi);
        before = *settings_get();
        CHECK(!settings_set_gain(slot, hi + 1u));
        if (lo > 0u) { CHECK(!settings_set_gain(slot, lo - 1u)); }
        CHECK(memcmp(settings_get(), &before, sizeof before) == 0);
    }
    CHECK(!settings_set_gain(SETTINGS_GAINS, 0));
    CHECK(!settings_set_gain(255, 0));

    /* the drive belt (CT-18): built-in values in use, the bounds hold, one step outside refuses the whole record */
    settings_init();
    for (uint8_t slot = 0; slot < SETTINGS_BELT; slot++) {
        settings_belt_bounds(slot, &lo, &hi, &def);
        CHECK(lo <= def && def <= hi && hi <= 65535u - 1u);
        CHECK_EQ(settings_get()->belt[slot], def);
        before = *settings_get();
        s = before; s.belt[slot] = (uint16_t)(hi + 1u); CHECK(!settings_apply(&s));
        if (lo > 0u) { s.belt[slot] = (uint16_t)(lo - 1u); CHECK(!settings_apply(&s)); }
        CHECK(memcmp(settings_get(), &before, sizeof before) == 0);
        s = before; s.belt[slot] = (uint16_t)lo; CHECK(settings_apply(&s));
        s.belt[slot] = (uint16_t)hi; CHECK(settings_apply(&s));
        CHECK_EQ(settings_get()->belt[slot], hi);
    }
    settings_factory(); /* command 32 */
    CHECK_EQ(settings_get()->belt[0], (settings_belt_bounds(0, &lo, &hi, &def), def));
    CHECK_EQ(settings_get()->belt[1], (settings_belt_bounds(1, &lo, &hi, &def), def));

    /* zeros within 2 deg of 3.00 and 1.00 */
    settings_init();
    CHECK(settings_set_zeros(100, -100));
    CHECK(settings_set_zeros(500, 300));
    before = *settings_get();
    CHECK(!settings_set_zeros(99, 300));
    CHECK(!settings_set_zeros(501, 300));
    CHECK(!settings_set_zeros(300, -101));
    CHECK(!settings_set_zeros(300, 301));
    CHECK(memcmp(settings_get(), &before, sizeof before) == 0);

    /* features: three bits */
    settings_init();
    CHECK(settings_set_features(0));
    CHECK(settings_set_features(7));
    CHECK(!settings_set_features(8));
    CHECK_EQ(settings_get()->features, 7);

    /* command 32: gains and zeros back, the features stay */
    settings_init();
    settings_set_features(2);
    settings_set_gain(0, 0);
    settings_set_zeros(350, 50);
    settings_factory();
    CHECK_EQ(settings_get()->gain[0], (settings_bounds(0, &lo, &hi, &def), def));
    CHECK_EQ(settings_get()->zero_roll_cd, 300);
    CHECK_EQ(settings_get()->zero_pitch_cd, 100);
    CHECK_EQ(settings_get()->features, 2);

    /* a whole record (from the EEPROM) is taken only if every value is within bounds */
    settings_init();
    s = *settings_get();
    s.gain[3] += 1;
    s.zero_roll_cd = 310;
    CHECK(settings_apply(&s));
    CHECK_EQ(settings_get()->zero_roll_cd, 310);
    before = *settings_get();
    s.gain[14] = 99999;
    CHECK(!settings_apply(&s));
    s = before;
    s.features = 8;
    CHECK(!settings_apply(&s));
    s = before;
    s.zero_pitch_cd = 1000;
    CHECK(!settings_apply(&s));
    CHECK(memcmp(settings_get(), &before, sizeof before) == 0);

    return t_done("settings");
}
