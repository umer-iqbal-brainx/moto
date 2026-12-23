#include "ctrl.h"
#include "params_default.h"

#define DMAX 0.95f
#define VLIN 0.90f     /* SVPWM linear limit with DMAX 0.95: span = Vbus (2 DMAX - 1) */
#define TS   (1.0f / 16000.0f)
#define FW_SAT      0.97f   /* field weakening acts above this share of the squared voltage limit */
#define FW_ID_MAX_A 60.0f   /* calc/pack_performance.py reads VLIN, FW_SAT and FW_ID_MAX_A from this file */

void cc_init(cc_t *c)
{
    foc_pi_init(&c->pid, CUR_KP, CUR_KI, TS);
    foc_pi_init(&c->piq, CUR_KP, CUR_KI, TS);
    c->id_fw = 0;
    c->last_duty[0] = c->last_duty[1] = c->last_duty[2] = 0.5f;
    c->id_f = c->iq_f = c->vd_f = c->vq_f = 0;
    c->oc_latched = false; c->ov_regen_block = false;
    c->regen_zero_v = VBUS_REGEN_ZERO_V;
}

void cc_clear_fault(cc_t *c) { c->oc_latched = false; c->pid.integ = 0; c->piq.integ = 0; c->id_fw = 0; }

void cc_step(cc_t *c, const cc_in_t *in, cc_out_t *out)
{
    float iu = in->iu, iv = in->iv, iw = in->iw;
    /* the phase with the highest duty has the shortest low-side window: rebuild it from the other two */
    if (c->last_duty[0] >= c->last_duty[1] && c->last_duty[0] >= c->last_duty[2]) iu = -iv - iw;
    else if (c->last_duty[1] >= c->last_duty[2]) iv = -iu - iw;
    else iw = -iu - iv;

    out->overcurrent = false;
    float ia = iu < 0 ? -iu : iu, ib = iv < 0 ? -iv : iv, ic = iw < 0 ? -iw : iw;
    float imax = ia > ib ? (ia > ic ? ia : ic) : (ib > ic ? ib : ic);
    if (imax > PHASE_I_MAX_A * 1.15f) c->oc_latched = true;
    if (c->oc_latched) {
        out->overcurrent = true; out->pwm_on = false;
        c->pid.integ = 0; c->piq.integ = 0; c->id_fw = 0;
        out->da = out->db = out->dc = 0.5f;
        return;
    }

    float sn, cs;
    foc_sincos(in->theta, &sn, &cs);
    dq_t i = foc_park(foc_clarke(iu, iv, iw), sn, cs);
    c->id_f += 0.02f * (i.d - c->id_f);
    c->iq_f += 0.02f * (i.q - c->iq_f);

    if (in->lock_zero) {
        out->da = out->db = out->dc = 0.0f; out->pwm_on = true;
        return;
    }
    if (!in->enable && !in->learn) {
        c->pid.integ = 0; c->piq.integ = 0; c->id_fw = 0;
        out->da = out->db = out->dc = 0.5f; out->pwm_on = false;
        c->vd_f += 0.02f * (0 - c->vd_f); c->vq_f += 0.02f * (0 - c->vq_f);
        return;
    }

    float vmax = VLIN * in->vbus * FOC_INV_SQRT3;
    float id_ref = in->learn ? 30.0f : in->id_ref + c->id_fw;   /* learn current; lag cancelled in hl_finish */
    float iq_ref = in->learn ? 0.0f : in->iq_ref;
    /* per-cycle regen cut: if the bus rises (BMS opened, full pack) stop charging immediately */
    c->ov_regen_block = in->vbus > c->regen_zero_v;
    if (c->ov_regen_block && iq_ref * (in->omega >= 0 ? 1.0f : -1.0f) < 0.0f) iq_ref = 0.0f;
    float w = in->learn ? 0.0f : in->omega;
    float vd_ff = -w * MOTOR_LS_H * i.q;
    float vq_ff = w * (MOTOR_LS_H * i.d + MOTOR_FLUX_WB);
    c->pid.out_max = vmax - vd_ff; c->pid.out_min = -vmax - vd_ff;
    float vd = foc_pi_run(&c->pid, id_ref - i.d) + vd_ff;
    if (vd > vmax) vd = vmax;
    if (vd < -vmax) vd = -vmax;
    float qmax = __builtin_sqrtf(vmax * vmax - vd * vd);
    c->piq.out_max = qmax - vq_ff; c->piq.out_min = -qmax - vq_ff;
    float vq = foc_pi_run(&c->piq, iq_ref - i.q) + vq_ff;
    dq_t v = foc_limit_circle((dq_t){vd, vq}, vmax);
    c->vd_f += 0.02f * (v.d - c->vd_f);
    c->vq_f += 0.02f * (v.q - c->vq_f);

    /* field weakening: push id negative while the voltage circle is saturated */
    float sat = (v.d * v.d + v.q * v.q) / (vmax * vmax);
    if (sat > FW_SAT && !in->learn) c->id_fw -= 2000.0f * TS; else c->id_fw += 1000.0f * TS;
    if (c->id_fw < -FW_ID_MAX_A) c->id_fw = -FW_ID_MAX_A;
    if (c->id_fw > 0.0f) c->id_fw = 0.0f;

    svpwm_t d = foc_svpwm(foc_ipark(v, sn, cs), in->vbus, DMAX);
    out->da = d.duty_a; out->db = d.duty_b; out->dc = d.duty_c;
    c->last_duty[0] = d.duty_a; c->last_duty[1] = d.duty_b; c->last_duty[2] = d.duty_c;
    out->pwm_on = true;
}
