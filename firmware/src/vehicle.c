#include "vehicle.h"
#include "params_default.h"

/* ---- per-mode limits (Pakistani market style 3-speed switch) ---- */
typedef struct { float vmax_kmh, iq_max, ibatt_max; } mode_lim_t;
static const mode_lim_t MODES[4] = {
    {0, 0, 0},
    {35.0f, 120.0f, 30.0f},              /* 1: eco */
    {50.0f, 160.0f, 42.0f},              /* 2: normal */
    {TOP_SPEED_KMH, PHASE_I_MAX_A, BATT_I_MAX_A},  /* 3: sport */
};
#define REVERSE_VMAX_KMH   6.0f
#define REVERSE_IQ_MAX     60.0f
#define SPEED_FADE_KMH     3.0f
#define IQ_SLEW_UP         600.0f   /* A/s */
#define IQ_SLEW_DOWN       2000.0f  /* A/s, fast release */
#define STALL_SPEED_KMH    1.0f
#define STALL_IQ_A         100.0f
#define STALL_TIME_S       1.0f    /* review 3: FET-to-case 5 K/W, Tj limit at 225 A locked rotor */
#define STALL_IQ_LIMIT_A   80.0f
#define CRUISE_MIN_KMH     15.0f
#define CRUISE_HOLD_S      1.0f
#define REGEN_MIN_KMH      5.0f
#define REGEN_FULL_KMH     15.0f
#define PARK_MAX_KMH       3.0f
#define PACK_MISMATCH_S    0.5f

static float clampf(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
static float absf(float x) { return x < 0 ? -x : x; }
/* 1 below a, 0 above b, linear between */
static float fade(float x, float a, float b)
{
    if (x <= a) return 1.0f;
    if (x >= b) return 0.0f;
    return (b - x) / (b - a);
}

float vehicle_throttle_demand(float vt, bool *fault)
{
    *fault = (vt < THR_MIN_VALID_V) || (vt > THR_MAX_VALID_V);
    if (*fault) return 0.0f;
    if (vt <= THR_OFF_V) return 0.0f;
    return clampf((vt - THR_OFF_V) / (THR_FULL_V - THR_OFF_V), 0.0f, 1.0f);
}

void vehicle_init(vehicle_t *v)
{
    v->state = ST_INIT; v->faults = 0; v->iq_ramped = 0; v->batt_lim_scale = 1.0f;
    v->t_air = MTH_AMBIENT_C; v->t_model = MTH_AMBIENT_C; v->t_guard = MTH_AMBIENT_C; v->guard_margin = MTH_GUARD_MARGIN_K;
    v->stall_timer = 0; v->stall_limit = false; v->fault_clear_timer = 0;
    v->init_timer = 0; v->prev_park = false; v->prev_cruise = false; v->cruise_hold_timer = 0;
    v->cruise = false; v->cruise_speed = 0; v->cruise_integ = 0; v->reverse = false;
    v->thr_bad_ms = 0; v->regen_scale = 1.0f; v->fet_ot = false; v->motor_ot = false;
    vehicle_set_pack(v, pack_default());
}

void vehicle_set_pack(vehicle_t *v, const pack_t *pack)
{
    v->pack_unknown = (pack == 0);
    v->pack = pack ? pack : pack_default();
    v->pack_mismatch = false; v->pack_timer = 0;
}

static void update_thermal_model(vehicle_t *v, const veh_in_t *in)
{
    float i2 = in->iq_meas * in->iq_meas + in->id_meas * in->id_meas;
    float p_cu = 1.5f * MOTOR_RS_OHM * 1.4f * i2;              /* R at about 120 C */
    float x = absf(in->speed_kmh) / 60.0f;
    float p_fe = 40.0f * x + 41.0f * x * x;                     /* iron + rotor loss: ~81 W at 60 km/h (phase 2) */
    float p = p_cu + p_fe;
    /* key-on: the motor sensor gives the air temperature (a warm motor reads high, which is the safe side) and
       both models start from it. A loose sensor also reads right here, because a rested motor is evenly warm */
    if (v->state == ST_INIT && in->motor_ntc_ok) {
        v->t_air = clampf(in->t_motor_ntc, -20.0f, MTH_AMBIENT_C);
        v->t_model = in->t_motor_ntc; v->t_guard = in->t_motor_ntc;
    }
    /* less airflow at low speed: a slow climb heats far more than the same current at speed */
    float rth = MTH_RTH_INT_K_PER_W + 1.0f / (MTH_G_SHELL_W_PER_K + MTH_G_SHELL_PER_KMH * absf(in->speed_kmh));
    v->t_model += in->dt * (p - (v->t_model - v->t_air) / rth) / MTH_CAP_J_PER_K;
    v->t_guard += in->dt * (p - (v->t_guard - v->t_air) / rth) / MTH_CAP_J_PER_K;
    /* follow a working sensor, so the model carries on from the real temperature if the sensor fails.
       Slow on purpose: the false readings in the milliseconds before an open or short is detected must not pull it away */
    if (in->motor_ntc_ok) v->t_model += in->dt * (in->t_motor_ntc - v->t_model) / MTH_SYNC_TAU_S;
}

void vehicle_step(vehicle_t *v, const veh_in_t *in, veh_out_t *out)
{
    const float dt = in->dt;
    const float spd = in->speed_kmh;
    const float aspd = absf(spd);
    uint8_t mode = (in->speed_mode >= 1 && in->speed_mode <= 3) ? in->speed_mode : 2;
    const mode_lim_t *ml = &MODES[mode];
    const pack_t *pk = v->pack;
    uint16_t f = v->faults & (F_LATCHING | F_THR_NOT_ZERO);   /* latched bits survive; others re-evaluated */

    /* ---------------- fault detection ---------------- */
    if (in->hw_break) f |= F_OC_HW;
    if (in->vbus > pk->ov_v) f |= F_OV;
    if (in->vbus < pk->uv_v && v->state != ST_INIT) f |= F_UV;
    if (in->hall_fault) f |= F_HALL;
    if (!in->offsets_ok && v->state != ST_INIT) f |= F_OFFSET;
    if (!in->params_ok) f |= F_PARAM;
    /* a higher-voltage pack on this setting, seen at rest (at speed a high bus is regen, not a wrong pack) */
    if (pk->mismatch_v > 0.0f && in->vbus > pk->mismatch_v && aspd < 1.0f && v->state != ST_READY) {
        v->pack_timer += dt;
        if (v->pack_timer > PACK_MISMATCH_S) v->pack_mismatch = true;
    } else v->pack_timer = 0;
    if (v->pack_unknown || v->pack_mismatch) f |= F_PACK | F_PARAM;   /* F_PARAM too: the display frame has no F_PACK bit */
    bool thr_bad;
    float demand = vehicle_throttle_demand(in->throttle_v, &thr_bad);
    /* a single noisy sample must not drop the bike into PARK: fault after 20 ms continuous */
    if (thr_bad) { if (v->thr_bad_ms < 1000) v->thr_bad_ms = (uint16_t)(v->thr_bad_ms + (uint16_t)(dt * 1000.0f + 0.5f)); }
    else v->thr_bad_ms = 0;
    bool thr_fault = v->thr_bad_ms >= 20;
    if (thr_fault) f |= F_THROTTLE;
    bool fet_sensor_bad = in->t_fet < -30.0f || in->t_fet > 160.0f;
    if (fet_sensor_bad) f |= F_FET_SENSOR;
    else {
        if (in->t_fet > FET_T_CUT_C) v->fet_ot = true;
        else if (in->t_fet < FET_T_CUT_C - 10.0f) v->fet_ot = false;      /* 10 K hysteresis */
        if (v->fet_ot) f |= F_FET_OT;
    }
    update_thermal_model(v, in);
    /* a working sensor decides; the backup model takes over when it is open or shorted. The guard model only acts
       when the reading is implausibly low, such as a sensor loose from the winding (OI-40) */
    float t_motor = in->motor_ntc_ok ? in->t_motor_ntc : v->t_model;
    if (v->t_guard <= t_motor) v->guard_margin = MTH_GUARD_MARGIN_K;            /* they agree again */
    if (v->t_guard - v->guard_margin > t_motor) {
        t_motor = v->t_guard - v->guard_margin;
        /* cutting power on the guard alone: trust the sensor less and less, but without a sudden loss of torque */
        if (t_motor > MOTOR_T_DERATE_C) {
            v->guard_margin -= MTH_GUARD_SHRINK_K_PER_S * dt;
            if (v->guard_margin < 0) v->guard_margin = 0;
        }
    }
    if (!in->motor_ntc_ok) f |= F_NTC_MOTOR;
    if (t_motor > MOTOR_T_CUT_C + 10.0f) v->motor_ot = true;  /* hard stop 10 K above full derate */
    else if (t_motor < MOTOR_T_CUT_C) v->motor_ot = false;    /* 10 K hysteresis */
    if (v->motor_ot) f |= F_MOTOR_OT;
    if (in->sidestand_down) f |= F_SIDESTAND;

    /* clearing of latched faults: throttle closed, stopped, conditions gone, for 2 s */
    if (f & (F_LATCHING | F_THR_NOT_ZERO)) {
        /* judged on the RAW conditions, not on the latches (which main releases only after this clears) */
        bool cond_gone = !in->hw_break_active && in->vbus < pk->ov_v - 2.0f && in->hall_ok_now && in->offsets_ok;
        if (demand == 0.0f && !thr_fault && aspd < 1.0f && cond_gone) {
            v->fault_clear_timer += dt;
            if (v->fault_clear_timer > 2.0f) { f &= (uint16_t)~(F_LATCHING | F_THR_NOT_ZERO); v->fault_clear_timer = 0; }
        } else v->fault_clear_timer = 0;
    }

    /* ---------------- state machine ---------------- */
    bool park_edge = in->park_btn && !v->prev_park;
    v->prev_park = in->park_btn;
    switch (v->state) {
    case ST_INIT:
        v->init_timer += dt;
        if (v->init_timer > 0.3f) {
            if (demand > 0.0f) f |= F_THR_NOT_ZERO;
            v->state = ST_PARK;
        }
        break;
    case ST_PARK:
        /* pack_timer running: the bus is above the pack limit and the mismatch check has not decided yet */
        if (park_edge && !(f & F_BLOCKING) && v->pack_timer == 0.0f && !in->sidestand_down && !in->antitheft) {
            if (demand > 0.0f) f |= F_THR_NOT_ZERO;
            else v->state = ST_READY;
        }
        break;
    case ST_READY:
        if (park_edge && aspd < PARK_MAX_KMH) v->state = ST_PARK;
        if (in->sidestand_down && aspd < PARK_MAX_KMH) v->state = ST_PARK;
        break;
    case ST_LOCK:
        if (!in->antitheft) v->state = ST_PARK;
        break;
    case ST_FAULT:
        if (!(f & F_TO_FAULT)) v->state = ST_PARK;
        break;
    default:
        break;
    }
    if (in->antitheft && v->state != ST_LOCK && aspd < PARK_MAX_KMH) v->state = ST_LOCK;
    if ((f & F_TO_FAULT) && v->state != ST_INIT && v->state != ST_LOCK) v->state = ST_FAULT;

    /* ---------------- torque request ---------------- */
    bool drive = (v->state == ST_READY) && !in->sidestand_down;
    float iq_target = 0.0f;
    bool regen = false;

    /* reverse: engage only near standstill */
    if (drive) {
        if (in->reverse_sw && !v->reverse && aspd < 2.0f && demand == 0.0f) v->reverse = true;
        if (!in->reverse_sw && v->reverse && aspd < 2.0f) v->reverse = false;
    } else v->reverse = false;

    /* cruise: hold button 1 s above 15 km/h; cancel on brake, park, button, or rider throttle override */
    bool cruise_btn_edge = in->cruise_btn && !v->prev_cruise;
    v->prev_cruise = in->cruise_btn;
    if (in->cruise_btn && drive && !v->reverse && spd > CRUISE_MIN_KMH && !v->cruise) {
        v->cruise_hold_timer += dt;
        if (v->cruise_hold_timer > CRUISE_HOLD_S) {
            v->cruise = true; v->cruise_speed = spd; v->cruise_integ = v->iq_ramped;
        }
    } else if (!in->cruise_btn) v->cruise_hold_timer = 0;
    if (v->cruise && (in->brake || !drive || v->reverse || spd < CRUISE_MIN_KMH - 3.0f ||
                      (cruise_btn_edge && v->cruise_hold_timer == 0))) v->cruise = false;

    float iq_max = v->reverse ? REVERSE_IQ_MAX : ml->iq_max;
    float vmax = v->reverse ? REVERSE_VMAX_KMH : ml->vmax_kmh;
    if (drive && !in->brake) {
        float req = demand * iq_max;
        if (v->cruise) {
            /* PI speed hold, rider can override upward with the throttle */
            float e = v->cruise_speed - spd;
            v->cruise_integ = clampf(v->cruise_integ + 8.0f * e * dt, 0.0f, iq_max);
            float hold = clampf(25.0f * e + v->cruise_integ, 0.0f, iq_max);
            req = (req > hold) ? req : hold;
        }
        /* speed limit fade over the last 3 km/h */
        float sdir = v->reverse ? -spd : spd;
        req *= fade(sdir, vmax - SPEED_FADE_KMH, vmax);
        iq_target = v->reverse ? -req : req;
    } else if (drive && in->brake && spd > REGEN_MIN_KMH) {
        /* EBS regenerative braking */
        regen = true;
        float k = clampf((spd - REGEN_MIN_KMH) / (REGEN_FULL_KMH - REGEN_MIN_KMH), 0.0f, 1.0f);
        float rv = REGEN_IQ_MAX_A * k * fade(in->vbus, pk->regen_taper_v, pk->regen_zero_v);
        iq_target = -rv;
    }

    /* ---------------- derating (multiplies drive torque only) ---------------- */
    float derate = 1.0f;
    float d1 = fet_sensor_bad ? 0.5f : fade(in->t_fet, FET_T_DERATE_C, FET_T_CUT_C);
    float d2 = fade(t_motor, MOTOR_T_DERATE_C, MOTOR_T_CUT_C);
    float nameplate_iq = 31.4f / iq_max;                          /* never derate below nameplate torque */
    if (d2 < nameplate_iq && t_motor <= MOTOR_T_CUT_C + 10.0f) d2 = nameplate_iq;
    /* undervoltage: 0 at cutoff, 1 at and above the derate start voltage */
    float d3 = clampf((in->vbus - pk->uv_v) / (pk->uv_derate_v - pk->uv_v), 0.0f, 1.0f);
    if (in->motor_ntc_ok == false) d2 *= 0.8f;                     /* extra margin on model only */
    derate = d1 < d2 ? d1 : d2;
    if (d3 < derate) derate = d3;
    if (iq_target > 0 || (v->reverse && iq_target < 0)) iq_target *= derate;

    /* stall protection */
    /* locked rotor heats one leg at full rate; a creeping rotor (hill start) moves the current between legs */
    if (aspd < STALL_SPEED_KMH && absf(v->iq_ramped) > STALL_IQ_A) v->stall_timer += (aspd < 0.3f) ? dt : 0.4f * dt;
    else if (aspd > 3.0f || demand == 0.0f) { v->stall_timer = 0; v->stall_limit = false; }
    if (v->stall_timer > STALL_TIME_S) v->stall_limit = true;
    if (v->stall_limit) { iq_target = clampf(iq_target, -STALL_IQ_LIMIT_A, STALL_IQ_LIMIT_A); f |= F_STALL; }

    /* battery current regulator (integral action on the excess) */
    float ib_lim = ml->ibatt_max;
    /* starts acting at 95 % of the limit; fast cut, slow recovery (keeps overshoot under about 5 %) */
    if (in->ibatt_est > 0.95f * ib_lim) v->batt_lim_scale -= 60.0f * dt * (in->ibatt_est - 0.95f * ib_lim) / ib_lim;
    else v->batt_lim_scale += 0.5f * dt;
    v->batt_lim_scale = clampf(v->batt_lim_scale, 0.05f, 1.0f);
    if (!regen) iq_target *= v->batt_lim_scale;
    /* regen battery charge limit */
    if (in->ibatt_est < -0.95f * BATT_I_REGEN_MAX_A)
        v->regen_scale -= 60.0f * dt * (-in->ibatt_est - 0.95f * BATT_I_REGEN_MAX_A) / BATT_I_REGEN_MAX_A;
    else v->regen_scale += 0.5f * dt;
    v->regen_scale = clampf(v->regen_scale, 0.0f, 1.0f);
    if (regen) iq_target *= v->regen_scale;

    iq_target = clampf(iq_target, -PHASE_I_MAX_A, PHASE_I_MAX_A);

    /* slew limiting */
    float up = (absf(iq_target) > absf(v->iq_ramped)) ? IQ_SLEW_UP : IQ_SLEW_DOWN;
    float diff = clampf(iq_target - v->iq_ramped, -up * dt, up * dt);
    v->iq_ramped += diff;
    if (!drive && !regen) v->iq_ramped = 0.0f;

    /* ---------------- outputs ---------------- */
    v->faults = f;
    out->state = v->state;
    out->faults = f;
    out->iq_ref = v->iq_ramped;
    out->id_ref = 0.0f;                       /* field weakening is handled in the current loop */
    out->pwm_enable = (v->state == ST_READY) && !(f & F_BLOCKING);
    out->lock_zero_vector = (v->state == ST_LOCK) && aspd < PARK_MAX_KMH && !(f & F_OC_HW);
    out->cruise_active = v->cruise;
    out->regen_active = regen;
    out->reverse_active = v->reverse;
    out->t_motor_est = t_motor;
    out->speed_limit_kmh = vmax;
    out->mode = mode;
}
