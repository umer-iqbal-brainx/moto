/* Battery pack profiles. The pack is an explicit saved setting (CLI "pack"), never guessed from the bus voltage:
   a full 60 V pack and an empty 72 V pack read the same. No hardware access, host-testable. */
#ifndef PACK_H
#define PACK_H

#include <stdint.h>

#define PACK_SETTING_72V 0u       /* stored value of the default pack; also what stores written before this setting hold */

typedef struct {
    uint8_t setting;              /* value stored in flash: 0 = 72 V, otherwise the number of cells in series */
    uint8_t name_v;               /* 72 or 60: the name used by the CLI */
    float uv_v, uv_derate_v;      /* undervoltage stop, and where the derate starts */
    float regen_taper_v, regen_zero_v;
    float ov_v;                   /* firmware overvoltage stop */
    float mismatch_v;             /* standing still above this: the fitted pack is not this one. 0 = not checked */
} pack_t;

enum pack_fit { PACK_FITS = 0, PACK_FITS_BOTH = 1, PACK_IMPOSSIBLE = 2 };

const pack_t *pack_default(void);                  /* 72 V */
const pack_t *pack_from_setting(uint8_t setting);  /* NULL if the stored value is unknown */
const pack_t *pack_from_name(int32_t name_v);      /* 60 or 72; NULL otherwise */
/* does the resting bus voltage suit this pack? PACK_FITS_BOTH: possible, but the other pack is possible too */
enum pack_fit pack_check(const pack_t *p, float vbus);

#endif
