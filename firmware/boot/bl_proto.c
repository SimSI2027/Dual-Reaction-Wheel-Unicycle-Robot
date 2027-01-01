/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "bl_proto.h"

#include <string.h>

#include "bl_decide.h"
#include "crc.h"
#include "sha256.h"

#define LOADER_VERSION_MAJOR 1u
#define LOADER_VERSION_MINOR 1u   /* 1.1: one slot of 220 KB (3.9.0, F30) */
#define LOADER_VERSION_PATCH 0u

enum { T_HELLO = 0x01, T_BEGIN, T_DATA, T_END, T_ACTIVATE, T_ABORT, T_STATUS, T_LEAVE };
enum { T_INFO = 0x81, T_ACK, T_REFUSED, T_VERIFIED, T_FAILED, T_BUSY };

static uint32_t le32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void put32(uint8_t *p, uint32_t v)
{
    for (int i = 0; i < 4; i++) { p[i] = (uint8_t)(v >> (8 * i)); }
}

static uint16_t frame_crc(const uint8_t *frame, uint16_t payload) { return crc16_ccitt_false(&frame[2], 4u + payload); }

/* ---- answers ---- */

static uint16_t build(uint8_t *dst, uint8_t type, uint8_t seq, const uint8_t *payload, uint16_t len)
{
    uint16_t crc;
    dst[0] = 0xA5;
    dst[1] = 0x5A;
    dst[2] = type;
    dst[3] = seq;
    dst[4] = (uint8_t)len;
    dst[5] = (uint8_t)(len >> 8);
    if (len != 0u) { memcpy(&dst[6], payload, len); }
    crc = frame_crc(dst, len);
    dst[6u + len] = (uint8_t)crc;
    dst[7u + len] = (uint8_t)(crc >> 8);
    return (uint16_t)(8u + len);
}

static void answer(bl_proto_t *p, uint8_t type, const uint8_t *payload, uint16_t len)
{
    p->answer_len = build(p->answer, type, p->done_seq, payload, len);
    p->cfg.send(p->cfg.ctx, p->answer, p->answer_len);
}

static void ack(bl_proto_t *p)
{
    uint8_t b[5] = {p->done_seq};
    put32(&b[1], p->next);
    answer(p, T_ACK, b, sizeof b);
}

static void refuse(bl_proto_t *p, bl_refusal_t code)
{
    uint8_t b[6] = {p->done_seq, (uint8_t)code};
    put32(&b[2], p->next);
    answer(p, T_REFUSED, b, sizeof b);
}

static void busy(bl_proto_t *p, uint8_t percent, uint32_t now_ms)
{
    uint8_t frame[9];
    p->last_busy_ms = now_ms;
    p->cfg.send(p->cfg.ctx, frame, build(frame, T_BUSY, p->done_seq, &percent, 1));
}

static bool key_built_in(const bl_proto_t *p)
{
    uint8_t any = 0;
    for (int i = 0; i < 32; i++) { any |= p->cfg.public_key[i]; }
    return any != 0u;
}

static void info(bl_proto_t *p)
{
    uint8_t b[BL_INFO_SIZE] = {LOADER_VERSION_MAJOR, LOADER_VERSION_MINOR, LOADER_VERSION_PATCH};
    uint8_t digest[32];
    const bl_state_t *st = &p->journal->state;
    sha256_t sha;

    put32(&b[BL_INFO_CHIP], p->cfg.chip_id);
    b[BL_INFO_FLASH_KB] = (uint8_t)p->cfg.flash_kb;
    b[BL_INFO_FLASH_KB + 1u] = (uint8_t)(p->cfg.flash_kb >> 8);
    for (uint8_t slot = BL_SLOT_A; slot <= BL_SLOT_A; slot++) {   /* one slot; the five bytes that told of slot B stay 0 */
        uint8_t *s = &b[BL_INFO_SLOTS + 5u * slot];
        bl_header_t h;
        if (bl_slot_check(p->cfg.flash->read, p->cfg.flash->ctx, slot, &h) == BL_IMG_OK) {
            s[0] = 1u;
            put32(&s[1], h.version);
        }
        s[0] |= (uint8_t)((st->confirmed == slot ? 2u : 0u) | ((st->slot_flags[slot] & BL_FLAG_BAD) != 0u ? 4u : 0u)
                          | ((st->slot_flags[slot] & BL_FLAG_NEVER_CONFIRMED) != 0u ? 8u : 0u));
    }
    b[BL_INFO_TRIAL] = st->trial;
    b[BL_INFO_ROLLED] = p->cfg.rolled_back ? 1u : 0u;
    if (key_built_in(p)) {
        sha256_init(&sha);
        sha256_update(&sha, p->cfg.public_key, 32);
        sha256_final(&sha, digest);
        memcpy(&b[BL_INFO_KEY], digest, 4);
    }
    answer(p, T_INFO, b, sizeof b);
}

/* ---- the transfer ---- */

/* Nothing half done survives this: no transfer, nothing verified, no slot open in the flash driver. */
static void forget(bl_proto_t *p)
{
    p->begun = false;
    p->erasing = false;
    p->next = 0;
    p->verified = BL_SLOT_NONE;
    p->cfg.open_slot(p->cfg.ctx, BL_SLOT_NONE);
}

static void begin(bl_proto_t *p, const uint8_t *b, uint16_t len, uint32_t now_ms)
{
    bl_state_t st = p->journal->state;

    forget(p);
    if (len != 9u) { refuse(p, BL_REF_FORMAT); return; }
    if (!key_built_in(p)) { refuse(p, BL_REF_NO_KEY); return; } /* BL-6: it could only destroy a program, perhaps the only one */
    p->total = le32(&b[1]);
    p->header_crc = le32(&b[5]);
    if (p->total < BL_HEADER_SIZE + 8u || p->total > BL_SLOT_SIZE || (p->total & 3u) != 0u) { refuse(p, BL_REF_SIZE); return; }
    if (!bl_state_begin(&st, b[0])) { refuse(p, BL_REF_SLOT); return; } /* BL-6 */
    /* On flash first: from here the slot counts as never confirmed, whatever a power cut leaves in it. */
    if (bl_journal_append(p->cfg.flash, p->journal, &st) != 0) { refuse(p, BL_REF_FLASH); return; }
    p->slot = b[0];
    p->cfg.open_slot(p->cfg.ctx, p->slot);
    p->erasing = true;
    p->erased = 0;
    busy(p, 0, now_ms);
}

static void erase_some(bl_proto_t *p, uint32_t now_ms)
{
    const uint32_t pages = BL_SLOT_SIZE / BL_PAGE_SIZE;

    if (p->cfg.flash->erase_page(p->cfg.flash->ctx, bl_slot_base(p->slot) + p->erased * BL_PAGE_SIZE) != 0) {
        forget(p);
        refuse(p, BL_REF_FLASH);
        return;
    }
    p->erased++;
    p->last_frame_ms = now_ms;
    if (p->erased == pages) {
        p->erasing = false;
        p->begun = true;
        ack(p);
    } else if (now_ms - p->last_busy_ms >= BL_BUSY_MS) {
        busy(p, (uint8_t)(100u * p->erased / pages), now_ms);
    }
}

static void data(bl_proto_t *p, const uint8_t *b, uint16_t len)
{
    const bl_flash_t *f = p->cfg.flash;
    uint32_t at;
    uint8_t back[BL_DATA_MAX];

    p->verified = BL_SLOT_NONE;
    if (!p->begun) { refuse(p, BL_REF_NOT_BEGUN); return; }
    if (len < 6u || len > 4u + BL_DATA_MAX || (len & 1u) != 0u) { refuse(p, BL_REF_FORMAT); return; }
    at = le32(b);
    len = (uint16_t)(len - 4u);
    if (at != p->next) { refuse(p, BL_REF_OFFSET); return; }
    if (len > p->total - p->next) { refuse(p, BL_REF_SIZE); return; }
    at += bl_slot_base(p->slot);
    for (uint16_t i = 0; i < len; i = (uint16_t)(i + 2u)) {
        if (f->program16(f->ctx, at + i, (uint16_t)(b[4u + i] | (b[5u + i] << 8))) != 0) { forget(p); refuse(p, BL_REF_FLASH); return; }
    }
    if (f->read(f->ctx, at, back, len) != 0 || memcmp(back, &b[4], len) != 0) { forget(p); refuse(p, BL_REF_FLASH); return; }
    p->next += len;
    ack(p);
}

static void end(bl_proto_t *p, uint16_t len, uint32_t now_ms)
{
    uint8_t raw[BL_HEADER_SIZE], code;
    bl_header_t h;
    bl_img_result_t r;

    p->verified = BL_SLOT_NONE;
    if (len != 0u) { refuse(p, BL_REF_FORMAT); return; }
    if (!p->begun) { refuse(p, BL_REF_NOT_BEGUN); return; }
    if (p->next != p->total) { refuse(p, BL_REF_INCOMPLETE); return; }
    busy(p, 0, now_ms);
    r = bl_slot_check(p->cfg.flash->read, p->cfg.flash->ctx, p->slot, &h);
    if (r == BL_IMG_OK && h.image_size + BL_HEADER_SIZE != p->total) { r = BL_IMG_SIZE; }
    if (r == BL_IMG_OK && p->cfg.flash->read(p->cfg.flash->ctx, bl_slot_base(p->slot), raw, sizeof raw) != 0) { r = BL_IMG_READ; }
    if (r == BL_IMG_OK && le32(&raw[BL_HEADER_SIZE - 4u]) != p->header_crc) { r = BL_IMG_HEADER_CRC; }
    if (r == BL_IMG_OK) { r = bl_signature_check(raw, p->cfg.public_key, p->cfg.verify); }
    /* Whatever the result, this transfer is over and the slot closed: what was verified cannot change any more. */
    p->begun = false;
    p->cfg.open_slot(p->cfg.ctx, BL_SLOT_NONE);
    if (r == BL_IMG_OK) { p->verified = p->slot; }
    code = (uint8_t)r;
    answer(p, r == BL_IMG_OK ? T_VERIFIED : T_FAILED, &code, 1);
}

static void reset_soon(bl_proto_t *p, uint32_t now_ms)
{
    p->reset_wanted = true;
    p->reset_at_ms = now_ms + BL_RESET_WAIT_MS;
}

static void activate(bl_proto_t *p, const uint8_t *b, uint16_t len, uint32_t now_ms)
{
    bl_state_t st = p->journal->state;

    if (len != 1u) { refuse(p, BL_REF_FORMAT); return; }
    if (!bl_is_slot(b[0])) { refuse(p, BL_REF_SLOT); return; }
    if (p->verified != b[0]) { refuse(p, BL_REF_NOT_VERIFIED); return; }
    if (!bl_state_activate(&st, b[0])) { refuse(p, BL_REF_SLOT); return; }
    if (bl_journal_append(p->cfg.flash, p->journal, &st) != 0) { refuse(p, BL_REF_FLASH); return; }
    ack(p);
    reset_soon(p, now_ms);
}

/* Erases the first page of the slot begun in this session: without its header it is no image. */
static void abort_transfer(bl_proto_t *p)
{
    const bl_flash_t *f = p->cfg.flash;
    const uint8_t slot = p->slot;
    int bad = 0;

    forget(p);
    if (bl_is_slot(slot) && slot != p->journal->state.trial && slot != p->journal->state.confirmed) {
        p->cfg.open_slot(p->cfg.ctx, slot);
        bad = f->erase_page(f->ctx, bl_slot_base(slot));
        p->cfg.open_slot(p->cfg.ctx, BL_SLOT_NONE);
    }
    if (bad != 0) { refuse(p, BL_REF_FLASH); } else { ack(p); }
}

/* ---- frames ---- */

static void act(bl_proto_t *p, uint32_t now_ms)
{
    const uint8_t type = p->frame[2], seq = p->frame[3], *b = &p->frame[6];
    const uint16_t len = (uint16_t)(p->frame[4] | (p->frame[5] << 8));
    const uint16_t crc = (uint16_t)(p->frame[6u + len] | (p->frame[7u + len] << 8));

    p->last_frame_ms = now_ms;
    if (p->done_any && type == p->done_type && seq == p->done_seq && crc == p->done_crc) { /* its answer got lost */
        p->cfg.send(p->cfg.ctx, p->answer, p->answer_len);
        return;
    }
    if (p->reset_wanted) { return; } /* decided: nothing new any more */
    p->done_any = true;
    p->done_type = type;
    p->done_seq = seq;
    p->done_crc = crc;
    switch (type) {
    case T_HELLO:
    case T_STATUS:   if (len == 0u) { info(p); } else { refuse(p, BL_REF_FORMAT); } break;
    case T_BEGIN:    begin(p, b, len, now_ms); break;
    case T_DATA:     data(p, b, len); break;
    case T_END:      end(p, len, now_ms); break;
    case T_ACTIVATE: activate(p, b, len, now_ms); break;
    case T_ABORT:    if (len == 0u) { abort_transfer(p); } else { refuse(p, BL_REF_FORMAT); } break;
    case T_LEAVE:
        if (len != 0u) { refuse(p, BL_REF_FORMAT); break; }
        ack(p);
        reset_soon(p, now_ms);
        break;
    default:         refuse(p, BL_REF_UNKNOWN); break;
    }
}

/* One byte; true: a whole frame with a correct checksum is in p->frame. */
static bool take(bl_proto_t *p, uint8_t byte)
{
    uint16_t len;

    if (p->have == 0u && byte != 0xA5u) { return false; }
    if (p->have == 1u && byte != 0x5Au) {
        p->have = byte == 0xA5u ? 1u : 0u;
        return false;
    }
    p->frame[p->have++] = byte;
    if (p->have < 6u) { return false; }
    len = (uint16_t)(p->frame[4] | (p->frame[5] << 8));
    if (len > BL_PAYLOAD_MAX) { p->have = 0; return false; }
    if (p->have < 8u + len) { return false; }
    p->have = 0;
    return frame_crc(p->frame, len) == (uint16_t)(p->frame[6u + len] | (p->frame[7u + len] << 8));
}

void bl_proto_init(bl_proto_t *p, const bl_proto_config_t *cfg, bl_journal_t *journal, uint32_t now_ms)
{
    memset(p, 0, sizeof *p);
    p->cfg = *cfg;
    p->journal = journal;
    if (!journal->valid) { bl_state_empty(&journal->state); }
    p->last_frame_ms = now_ms;
    p->slot = BL_SLOT_NONE;
    forget(p);
}

bl_proto_next_t bl_proto_poll(bl_proto_t *p, uint32_t now_ms)
{
    uint8_t byte;

    if (p->erasing) { erase_some(p, now_ms); return BL_STAY; } /* what arrives meanwhile waits in the link's buffer */
    if (p->have != 0u && now_ms - p->last_byte_ms > BL_GAP_MS) { p->have = 0; }
    while (p->cfg.receive(p->cfg.ctx, &byte, 1) == 1u) {
        p->last_byte_ms = now_ms;
        if (take(p, byte)) { act(p, now_ms); return BL_STAY; }
    }
    if (p->reset_wanted && (int32_t)(now_ms - p->reset_at_ms) >= 0) { return BL_RESET; }
    return now_ms - p->last_frame_ms >= BL_LEAVE_MS ? BL_RESET : BL_STAY;
}
