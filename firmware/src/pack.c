#include "pack.h"
#include <stdbool.h>
#include <stddef.h>
#include "params_default.h"

#define N_PACKS 2
static const pack_t PACKS[N_PACKS] = {
    /* 72 V: a bus too high for this pack is already caught by the overvoltage stop, so no extra check */
    { PACK_SETTING_72V, 72, VBUS_UV_V, VBUS_UV_DERATE_V, VBUS_REGEN_TAPER_V, VBUS_REGEN_ZERO_V, VBUS_OV_FW_V, 0.0f },
    { PACK60_SERIES, 60, VBUS60_UV_V, VBUS60_UV_DERATE_V, VBUS60_REGEN_TAPER_V, VBUS60_REGEN_ZERO_V, VBUS60_OV_FW_V,
      VBUS60_REGEN_ZERO_V },
};

const pack_t *pack_default(void) { return &PACKS[0]; }

const pack_t *pack_from_setting(uint8_t setting)
{
    for (int i = 0; i < N_PACKS; i++) if (PACKS[i].setting == setting) return &PACKS[i];
    return NULL;
}

const pack_t *pack_from_name(int32_t name_v)
{
    for (int i = 0; i < N_PACKS; i++) if (PACKS[i].name_v == name_v) return &PACKS[i];
    return NULL;
}

static bool possible(const pack_t *p, float vbus) { return vbus >= p->uv_v && vbus <= p->regen_zero_v; }

enum pack_fit pack_check(const pack_t *p, float vbus)
{
    if (!possible(p, vbus)) return PACK_IMPOSSIBLE;
    for (int i = 0; i < N_PACKS; i++) if (&PACKS[i] != p && possible(&PACKS[i], vbus)) return PACK_FITS_BOTH;
    return PACK_FITS;
}
