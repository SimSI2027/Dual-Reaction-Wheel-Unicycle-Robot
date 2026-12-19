/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Update mode of the bootloader: the protocol of 07-bootloader (BL-5 to BL-8)
 * over the Bluetooth serial stream. Pure logic over functions for flash, link
 * and reset, so the same file runs on the PC and in the bootloader.
 *
 * Frame: A5 5A, type, sequence, payload length (2 bytes, at most 256),
 * payload, CRC-16/CCITT-FALSE of type to payload end (2 bytes), little-endian.
 *
 * Payloads, where the chapter's table leaves the layout open:
 *   02 begin      u8 slot, u32 total length, u32 the header's CRC-32 field
 *   03 data       u32 offset, then 2 to 248 bytes, an even number
 *   05 activate   u8 slot
 *   81 info       see BL_INFO_*
 *   82 ack        u8 sequence, u32 next expected offset
 *   83 refused    u8 sequence, u8 code (bl_refusal_t), u32 next expected offset
 *   84 verified   u8 0          85 failed   u8 code (bl_img_result_t)
 *   86 busy       u8 progress in percent
 * An answer carries the sequence number of the frame it answers.
 */
#ifndef BL_PROTO_H
#define BL_PROTO_H

#include "bl_image.h"
#include "bl_journal.h"

#define BL_PAYLOAD_MAX   256u
#define BL_FRAME_MAX     (6u + BL_PAYLOAD_MAX + 2u)
#define BL_DATA_MAX      248u
#define BL_ANSWER_MAX    40u

#define BL_GAP_MS        200u    /* a frame with a longer pause inside is dropped; the host repeats after 1 s */
#define BL_BUSY_MS       450u    /* at least every 0.5 s a sign of life */
#define BL_LEAVE_MS      120000u /* BL-5 */
#define BL_RESET_WAIT_MS 1500u   /* before a reset the answer may still be asked for again */

/* 81 info: offsets */
#define BL_INFO_VERSION  0u  /* 3 bytes: bootloader major, minor, patch */
#define BL_INFO_CHIP     3u  /* u32: the device id register */
#define BL_INFO_FLASH_KB 7u  /* u16 */
#define BL_INFO_SLOTS    9u  /* per slot: u8 bits (1 valid, 2 confirmed, 4 bad, 8 never confirmed), u32 version */
#define BL_INFO_TRIAL    19u /* u8 slot on trial, FF none */
#define BL_INFO_ROLLED   20u /* u8 1 = a trial was given up at this reset */
#define BL_INFO_KEY      21u /* 4 bytes: key id; 0 = no key built in */
#define BL_INFO_SIZE     25u

typedef enum {
    BL_REF_FORMAT = 1,       /* payload length or contents */
    BL_REF_SLOT = 2,         /* not a slot, or the confirmed one (BL-6) */
    BL_REF_SIZE = 3,         /* total length impossible */
    BL_REF_NOT_BEGUN = 4,    /* data or end without a running transfer */
    BL_REF_OFFSET = 5,       /* a gap: go on from the offset given */
    BL_REF_INCOMPLETE = 6,   /* end before everything arrived */
    BL_REF_FLASH = 7,        /* the flash refused or reads back wrong: begin again */
    BL_REF_NOT_VERIFIED = 8, /* activate without a successful "end" in this session */
    BL_REF_UNKNOWN = 9,      /* frame type */
    BL_REF_NO_KEY = 10       /* begin while no key is built in: no update can succeed, so nothing is erased */
} bl_refusal_t;

typedef struct {
    const bl_flash_t *flash;
    /* The flash driver's own guard (BL-6): from now on only this slot may be changed; BL_SLOT_NONE = none. */
    void     (*open_slot)(void *ctx, uint8_t slot);
    uint16_t (*receive)(void *ctx, uint8_t *dst, uint16_t max);
    void     (*send)(void *ctx, const uint8_t *data, uint16_t len); /* may wait for the link: a frame is at most 48 bytes */
    void     *ctx;
    const uint8_t *public_key;
    bl_verify_fn   verify;
    uint32_t chip_id;
    uint16_t flash_kb;
    bool     rolled_back;
} bl_proto_config_t;

typedef struct {
    bl_proto_config_t cfg;
    bl_journal_t *journal;
    /* frame being received */
    uint8_t  frame[BL_FRAME_MAX];
    uint16_t have;
    uint32_t last_byte_ms;
    /* the last frame acted on, and the answer to it: a repeat gets the same answer and changes nothing */
    uint8_t  done_type, done_seq;
    uint16_t done_crc;
    bool     done_any;
    uint8_t  answer[BL_ANSWER_MAX];
    uint16_t answer_len;
    /* transfer */
    bool     begun;
    uint8_t  slot;           /* the one begun in this session, else BL_SLOT_NONE */
    uint32_t total, next, header_crc;
    uint32_t erased;         /* pages done while erasing */
    bool     erasing;
    uint8_t  verified;       /* slot that passed "end" in this session, else BL_SLOT_NONE. Never stored (BL-7) */
    /* time */
    uint32_t last_frame_ms, last_busy_ms, reset_at_ms;
    bool     reset_wanted;
} bl_proto_t;

typedef enum { BL_STAY = 0, BL_RESET = 1 } bl_proto_next_t;

void bl_proto_init(bl_proto_t *p, const bl_proto_config_t *cfg, bl_journal_t *journal, uint32_t now_ms);

/* Call again and again; does a small piece of work (at most one page erased, one frame acted on). */
bl_proto_next_t bl_proto_poll(bl_proto_t *p, uint32_t now_ms);

#endif
