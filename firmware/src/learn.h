/* Hall-sensor angle learning (wheel lifted). Hardware-free, used by main.c and the plant simulation. */
#ifndef LEARN_H
#define LEARN_H

#include <stdint.h>
#include "hall.h"

typedef struct { float sum_s[8], sum_c[8]; uint16_t n[8]; int8_t prev; int8_t next[8]; } learn_acc_t;
typedef struct {
    learn_acc_t fwd, rev;
    float theta;          /* imposed electrical angle */
    int   phase;          /* 0 idle, 1 forward, 2 reverse, 3 done, -1 failed */
} hl_t;

#define HL_FREQ_HZ 2.0f   /* electrical rotation rate of the imposed current vector */

void  hl_start(hl_t *h);
float hl_step(hl_t *h, float ts);            /* advance the imposed angle, returns it */
void  hl_edge(hl_t *h, uint8_t state);       /* call on every valid hall edge */
int   hl_finish(hl_t *h, hall_cal_t *out);   /* 1 = success, table written */

#endif
