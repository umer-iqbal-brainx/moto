#include "store.h"
#include "hw.h"
#include "params_default.h"
#include <stddef.h>

/* pack_setting took a spare byte: the layout of data already saved in the field must not move */
_Static_assert(offsetof(store_t, pack_setting) == offsetof(store_t, dir_confirmed) + 1 &&
               offsetof(store_t, wheel_radius_m) == offsetof(store_t, phase_swap) + 4, "store layout changed: bump STORE_VERSION");

store_t g_store;

uint32_t store_crc32(const void *p, uint32_t n)
{
    const uint8_t *b = (const uint8_t *)p;
    uint32_t c = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < n; i++) {
        c ^= b[i];
        for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (uint32_t)-(int32_t)(c & 1u));
    }
    return ~c;
}

static void defaults(void)
{
    uint8_t *d = (uint8_t *)&g_store;
    for (uint32_t i = 0; i < sizeof g_store; i++) d[i] = 0;
    g_store.magic = STORE_MAGIC;
    g_store.version = STORE_VERSION;
    hall_cal_default(&g_store.hall);
    g_store.wheel_radius_m = WHEEL_RADIUS_M;
}

static int last_page = -1;

static bool page_valid(int page)
{
    hw_flash_ecc_clear();
    const store_t *f = (const store_t *)hw_flash_page(page);
    bool ok = f->magic == STORE_MAGIC && f->version == STORE_VERSION &&
              f->crc == store_crc32(f, (uint32_t)((const uint8_t *)&f->crc - (const uint8_t *)f));
    return ok && !hw_flash_ecc_error();             /* a half-written page (ECC double error) is rejected */
}

bool store_load(void)
{
    bool v0 = page_valid(0), v1 = page_valid(1);
    if (!v0 && !v1) { defaults(); last_page = -1; return false; }
    const store_t *a = (const store_t *)hw_flash_page(0), *b = (const store_t *)hw_flash_page(1);
    int pick = (v0 && v1) ? ((int32_t)(b->seq - a->seq) > 0 ? 1 : 0) : (v1 ? 1 : 0);
    const uint8_t *s = (const uint8_t *)hw_flash_page(pick);
    uint8_t *d = (uint8_t *)&g_store;
    for (uint32_t i = 0; i < sizeof g_store; i++) d[i] = s[i];
    last_page = pick;
    return true;
}

bool store_save(void)
{
    /* always write the OTHER page: a power loss during erase/program leaves the previous copy intact */
    int page = (last_page == 0) ? 1 : 0;
    g_store.seq++;
    g_store.crc = store_crc32(&g_store, (uint32_t)((uint8_t *)&g_store.crc - (uint8_t *)&g_store));
    _Static_assert(sizeof(store_t) % 8 == 0, "flash writes are 64-bit");
    bool ok = hw_flash_write_page(page, &g_store, sizeof g_store) && page_valid(page);
    if (ok) last_page = page;
    return ok;
}

void store_log_fault(uint32_t code, uint32_t up, float vbus, float spd, float tf, float tm)
{
    fault_rec_t *r = &g_store.log[g_store.fault_head % FAULT_LOG_N];
    r->code = code; r->uptime_s = up;
    r->vbus_x10 = (int16_t)(vbus * 10); r->speed_x10 = (int16_t)(spd * 10);
    r->t_fet_x10 = (int16_t)(tf * 10); r->t_motor_x10 = (int16_t)(tm * 10);
    g_store.fault_head++;
    /* written to flash at the next safe moment (parked, stopped) by main */
}
