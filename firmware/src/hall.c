#include "hall.h"
#include "foc.h"

bool hall_state_valid(uint8_t s) { return s >= 1 && s <= 6; }

/* Default table: the classic 120-degree hall sequence 1-3-2-6-4-5 with edges every 60 degrees.
   Real angles must be learned on the bike (hall learn routine) because they depend on sensor
   placement and magnet alignment. */
void hall_cal_default(hall_cal_t *cal)
{
    static const uint8_t seq[6] = {1, 3, 2, 6, 4, 5};
    for (int i = 0; i < 8; i++) { cal->fwd[i] = 0; cal->rev[i] = 0; cal->next_fwd[i] = -1; }
    for (int i = 0; i < 6; i++) {
        uint8_t s = seq[i], n = seq[(i + 1) % 6];
        cal->next_fwd[s] = (int8_t)n;
        cal->fwd[s] = foc_wrap(i * (FOC_PI / 3.0f));                /* entering state s going forward */
        cal->rev[s] = foc_wrap((i + 1) * (FOC_PI / 3.0f));          /* entering state s going backward */
    }
    cal->valid = 0;
}

void hall_init(hall_t *h, uint8_t state)
{
    h->state = hall_state_valid(state) ? state : 0;
    h->dir = 0; h->t_last = 0; h->pidx = 0; h->nvalid = 0;
    h->angle_edge = 0; h->omega_e = 0; h->bad_count = 0; h->seq_errors = 0;
    for (int i = 0; i < 6; i++) h->period_us[i] = 0;
}

void hall_edge(hall_t *h, const hall_cal_t *cal, uint8_t s, uint32_t t)
{
    if (!hall_state_valid(s)) { if (h->bad_count < 255) h->bad_count++; return; }
    h->bad_count = 0;
    if (s == h->state) return;                       /* glitch filtered upstream */
    int8_t dir;
    if (h->state && cal->next_fwd[h->state] == (int8_t)s)       dir = +1;
    else if (h->state && cal->next_fwd[s] == (int8_t)h->state)  dir = -1;
    else dir = 0;
    uint32_t dt = t - h->t_last;
    if (h->state && dir == 0) {                      /* impossible jump: ignore, keep estimates */
        h->seq_errors++;   /* wraps; main uses the difference */
        return;
    }
    /* bounce-back: direction reverses much faster than the running period -> undo the previous edge */
    if (h->nvalid >= 2 && dir == -h->dir && h->omega_e != 0.0f) {
        float per_us = (FOC_PI / 3.0f) / (h->omega_e > 0 ? h->omega_e : -h->omega_e) * 1e6f;
        if ((float)dt < 0.25f * per_us && s == h->s_state) {
            h->state = h->s_state; h->dir = h->s_dir; h->t_last = h->s_t_last; h->angle_edge = h->s_angle_edge;
            h->omega_e = h->s_omega_e; h->nvalid = h->s_nvalid; h->pidx = h->s_pidx;
            h->period_us[h->pidx] = h->s_slot;
            h->seq_errors++;   /* wraps; main uses the difference */
            return;
        }
    }
    h->s_state = h->state; h->s_dir = h->dir; h->s_t_last = h->t_last; h->s_angle_edge = h->angle_edge;
    h->s_omega_e = h->omega_e; h->s_nvalid = h->nvalid; h->s_pidx = h->pidx; h->s_slot = h->period_us[h->pidx];
    if (dir != 0 && dir == h->dir && h->t_last != 0) {
        h->period_us[h->pidx] = dt;
        h->pidx = (uint8_t)((h->pidx + 1) % 6);
        if (h->nvalid < 6) h->nvalid++;
    } else {
        h->nvalid = 0;                               /* direction change: restart averaging */
    }
    h->dir = dir;
    h->state = s;
    h->t_last = t;
    h->angle_edge = (dir >= 0) ? cal->fwd[s] : cal->rev[s];

    if (h->nvalid > 0) {
        /* average over the last full electrical revolution when available (removes sensor spacing errors) */
        uint32_t sum = 0;
        for (int i = 0; i < h->nvalid; i++) sum += h->period_us[(h->pidx + 6 - 1 - i) % 6];
        float per = (float)sum / (float)h->nvalid;
        h->omega_e = (float)h->dir * (FOC_PI / 3.0f) / (per * 1e-6f);
    } else {
        h->omega_e = 0.0f;
    }
}

float hall_omega(hall_t *h, uint32_t t, uint32_t timeout_us)
{
    uint32_t since = t - h->t_last;
    if (h->t_last == 0 || since > timeout_us) { h->omega_e = 0.0f; h->nvalid = 0; return 0.0f; }
    /* if the wheel is slowing, the time since the last edge bounds the speed */
    if (h->omega_e != 0.0f) {
        float wmax = (FOC_PI / 3.0f) / (since * 1e-6f + 1e-6f);
        if (h->omega_e > wmax) return wmax;
        if (h->omega_e < -wmax) return -wmax;
    }
    return h->omega_e;
}

float hall_angle(const hall_t *h, const hall_cal_t *cal, uint32_t t)
{
    if (!h->state) return 0.0f;
    if (h->omega_e == 0.0f || h->nvalid < 2) {
        /* standstill / very low speed: use the centre of the current 60-degree sector */
        float a0 = cal->fwd[h->state];
        float a1 = cal->rev[h->state];
        float mid = a0 + 0.5f * foc_wrap(a1 - a0);
        return foc_wrap(mid);
    }
    float dt = (float)(t - h->t_last) * 1e-6f;
    float adv = h->omega_e * dt;
    const float lim = FOC_PI / 3.0f;
    if (adv > lim) adv = lim;
    if (adv < -lim) adv = -lim;
    return foc_wrap(h->angle_edge + adv);
}
