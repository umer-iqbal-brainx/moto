/* Hall-sensor rotor angle and speed estimation. No hardware access, host-testable. */
#ifndef HALL_H
#define HALL_H

#include <stdint.h>
#include <stdbool.h>

/* Learned electrical angle (rad) of each hall transition, indexed by the NEW hall state (1..6)
   for forward rotation. The reverse-direction angles are stored separately because hall edges
   have hysteresis. */
typedef struct {
    float fwd[8];
    float rev[8];
    int8_t next_fwd[8];   /* expected next state in forward direction, -1 = invalid */
    uint8_t valid;        /* 1 when learned or loaded */
} hall_cal_t;

typedef struct {
    uint8_t  state;          /* last valid hall state 1..6 */
    int8_t   dir;            /* +1 forward, -1 reverse, 0 unknown */
    uint32_t t_last;         /* timestamp (us) of last transition */
    uint32_t period_us[6];   /* last six transition intervals */
    uint8_t  pidx;
    uint8_t  nvalid;         /* number of valid intervals in period_us */
    float    angle_edge;     /* angle at the last transition */
    float    omega_e;        /* electrical rad/s (signed) */
    uint8_t  bad_count;      /* consecutive invalid states (000 / 111) */
    uint8_t  seq_errors;     /* rejected transitions (out of sequence or glitch bounce), saturating */
    /* snapshot before the last accepted edge, to undo a glitch bounce */
    uint8_t  s_state; int8_t s_dir; uint32_t s_t_last; float s_angle_edge, s_omega_e; uint8_t s_nvalid, s_pidx; uint32_t s_slot;
} hall_t;

void  hall_cal_default(hall_cal_t *cal);
void  hall_init(hall_t *h, uint8_t state);
/* Call on every hall edge with the new raw state (bit0=A, bit1=B, bit2=C) and a us timestamp. */
void  hall_edge(hall_t *h, const hall_cal_t *cal, uint8_t state, uint32_t t_us);
/* Angle estimate at time t_us (electrical rad). Extrapolates at most 60 deg past the last edge. */
float hall_angle(const hall_t *h, const hall_cal_t *cal, uint32_t t_us);
/* Electrical speed, decays to 0 if no edge for timeout_us. */
float hall_omega(hall_t *h, uint32_t t_us, uint32_t timeout_us);
bool  hall_state_valid(uint8_t s);

#endif
