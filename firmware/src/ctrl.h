/* 16 kHz current controller: hardware-free, used by main.c and by the plant simulation. */
#ifndef CTRL_H
#define CTRL_H

#include <stdbool.h>
#include "foc.h"

typedef struct {
    pi_t pid, piq;
    float id_fw;                 /* field-weakening d-current */
    float last_duty[3];
    float id_f, iq_f, vd_f, vq_f; /* filtered for the 1 kHz supervisor */
    bool  oc_latched;             /* software overcurrent: PWM stays off until cc_clear_fault() */
    bool  ov_regen_block;         /* bus above regen-zero voltage this cycle */
    float regen_zero_v;           /* from the battery pack in use; cc_init() sets the 72 V value */
} cc_t;

typedef struct {
    float iu, iv, iw;            /* measured phase currents, A (+ into motor), all three sampled */
    float vbus;                  /* V */
    float theta, omega;          /* electrical angle (rad) and speed (rad/s) */
    float id_ref, iq_ref;        /* A peak */
    bool  enable;                /* closed-loop current control */
    bool  lock_zero;             /* anti-theft: all low sides on */
    bool  learn;                 /* hall learn: id_ref forced, no field weakening */
} cc_in_t;

typedef struct {
    float da, db, dc;            /* high-side duties 0..1 */
    bool  pwm_on;
    bool  overcurrent;           /* software trip this cycle */
} cc_out_t;

void cc_init(cc_t *c);
void cc_step(cc_t *c, const cc_in_t *in, cc_out_t *out);
void cc_clear_fault(cc_t *c);

#endif
