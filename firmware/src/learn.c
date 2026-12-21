#include "learn.h"
#include "foc.h"

static void acc_reset(learn_acc_t *a)
{
    for (int s = 0; s < 8; s++) { a->sum_s[s] = a->sum_c[s] = 0; a->n[s] = 0; a->next[s] = -1; }
    a->prev = -1;
}

void hl_start(hl_t *h) { acc_reset(&h->fwd); acc_reset(&h->rev); h->theta = 0; h->phase = 1; }

float hl_step(hl_t *h, float ts)
{
    h->theta = foc_wrap(h->theta + ((h->phase == 1) ? 1.0f : -1.0f) * FOC_2PI * HL_FREQ_HZ * ts);
    return h->theta;
}

void hl_edge(hl_t *h, uint8_t s)
{
    if (!hall_state_valid(s) || (h->phase != 1 && h->phase != 2)) return;
    learn_acc_t *a = (h->phase == 1) ? &h->fwd : &h->rev;
    float sn, cs;
    foc_sincos(h->theta, &sn, &cs);
    a->sum_s[s] += sn; a->sum_c[s] += cs; a->n[s]++;
    if (a->prev > 0 && a->prev != (int8_t)s) a->next[a->prev] = (int8_t)s;
    a->prev = (int8_t)s;
}

int hl_finish(hl_t *h, hall_cal_t *out)
{
    hall_cal_t cal;
    hall_cal_default(&cal);
    for (int s = 1; s <= 6; s++) {
        if (h->fwd.n[s] == 0 || h->rev.n[s] == 0 || h->fwd.next[s] < 1) { h->phase = -1; return 0; }
        cal.fwd[s] = foc_atan2(h->fwd.sum_s[s], h->fwd.sum_c[s]);
        cal.rev[s] = foc_atan2(h->rev.sum_s[s], h->rev.sum_c[s]);
        cal.next_fwd[s] = h->fwd.next[s];
    }
    /* Each sector boundary is crossed forward (recorded as fwd[next]) and backward (recorded as rev[prev]).
       Any rotor lag or oscillation biases the two in opposite directions: use their circular mean for both. */
    for (int a = 1; a <= 6; a++) {
        int b = cal.next_fwd[a];
        if (b < 1) break;
        float sx, cx;
        float s1, c1, s2, c2;
        foc_sincos(cal.fwd[b], &s1, &c1);
        foc_sincos(cal.rev[a], &s2, &c2);
        sx = s1 + s2; cx = c1 + c2;
        float mid = foc_atan2(sx, cx);
        cal.fwd[b] = mid;
        cal.rev[a] = mid;
    }
    /* sanity: forward sequence must visit all six states in one cycle */
    int s = 1, seen = 0;
    for (int k = 0; k < 6; k++) { s = cal.next_fwd[s]; if (s < 1) { h->phase = -1; return 0; } seen |= 1 << s; }
    if (seen != 0x7E || s != 1) { h->phase = -1; return 0; }
    cal.valid = 1;
    *out = cal;
    h->phase = 3;
    return 1;
}
