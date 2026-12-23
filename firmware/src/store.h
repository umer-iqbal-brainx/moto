/* Persistent parameters and fault log in the last flash page, CRC-protected. */
#ifndef STORE_H
#define STORE_H

#include <stdint.h>
#include <stdbool.h>
#include "hall.h"

#define STORE_MAGIC   0x43443730u   /* "CD70" */
#define STORE_VERSION 1u
#define FAULT_LOG_N   16

typedef struct {
    uint32_t code;       /* fault bits */
    uint32_t uptime_s;
    int16_t  vbus_x10, speed_x10, t_fet_x10, t_motor_x10;
} fault_rec_t;

typedef struct {
    uint32_t magic, version;
    hall_cal_t hall;
    uint8_t  phase_swap;          /* 1: firmware swaps V and W (set by hall learn) */
    uint8_t  dir_confirmed;       /* 1: forward direction confirmed by the "spin" test */
    uint8_t  pack_setting;        /* battery pack, see pack.h. 0 = 72 V: this byte was zero padding before, so old data still loads */
    uint8_t  pad;
    float    wheel_radius_m;
    uint32_t fault_head;
    fault_rec_t log[FAULT_LOG_N];
    uint32_t seq;                 /* write sequence: the valid page with the highest seq wins */
    uint32_t crc;
} store_t;

extern store_t g_store;
bool     store_load(void);         /* false: defaults loaded */
bool     store_save(void);
void     store_log_fault(uint32_t code, uint32_t uptime_s, float vbus, float speed, float tf, float tm);
uint32_t store_crc32(const void *p, uint32_t n);

#endif
