/* Vehicle supervisor: state machine, throttle, modes, limits, protections.
   Runs at 1 kHz. No hardware access, host-testable. */
#ifndef VEHICLE_H
#define VEHICLE_H

#include <stdint.h>
#include <stdbool.h>
#include "pack.h"

enum veh_state { ST_INIT = 0, ST_PARK, ST_READY, ST_LOCK, ST_FAULT, ST_LEARN };

/* fault and warning bits */
#define F_OC_HW         (1u << 0)   /* hardware overcurrent / overvoltage break */
#define F_OV            (1u << 1)
#define F_UV            (1u << 2)
#define F_HALL          (1u << 3)
#define F_THROTTLE      (1u << 4)   /* signal outside valid window */
#define F_THR_NOT_ZERO  (1u << 5)   /* throttle open at key-on / leaving park */
#define F_FET_OT        (1u << 6)
#define F_MOTOR_OT      (1u << 7)
#define F_NTC_MOTOR     (1u << 8)   /* motor sensor open/short: running on thermal model (warning) */
#define F_STALL         (1u << 9)   /* stall current limit active (warning) */
#define F_OFFSET        (1u << 10)  /* current-sensor offset out of range at start */
#define F_PARAM         (1u << 11)  /* parameters invalid or halls not learned: drive blocked */
#define F_SIDESTAND     (1u << 12)  /* side stand down (info) */
#define F_FET_SENSOR    (1u << 13)  /* FET NTC implausible: 50 % derate (warning) */
#define F_PACK          (1u << 14)  /* battery pack setting unknown, or it does not match the bus voltage: drive blocked */
#define F_LATCHING      (F_OC_HW | F_OV | F_HALL | F_OFFSET)
#define F_BLOCKING      (F_LATCHING | F_UV | F_THROTTLE | F_THR_NOT_ZERO | F_FET_OT | F_MOTOR_OT | F_PARAM | F_PACK)
/* faults that move the bike to ST_FAULT; F_PARAM and F_PACK only block leaving PARK so commissioning can run */
#define F_TO_FAULT      (F_BLOCKING & ~(F_PARAM | F_PACK))

typedef struct {
    float dt;                 /* s */
    float throttle_v;         /* at connector, V */
    float vbus;               /* V */
    float speed_kmh;          /* signed, + forward */
    float iq_meas, id_meas;   /* A peak */
    float ibatt_est;          /* A, + discharge */
    float t_fet;              /* C */
    float t_motor_ntc;        /* C */
    bool  motor_ntc_ok;
    bool  brake, cruise_btn, park_btn, reverse_sw, sidestand_down, antitheft;
    uint8_t speed_mode;       /* 1, 2, 3 */
    bool  hw_break;           /* break / software overcurrent EVENT (latched by main until released) */
    bool  hw_break_active;    /* RAW: break input still asserted now */
    bool  hall_fault;         /* hall fault EVENT (latched by main) */
    bool  hall_ok_now;        /* RAW: hall state valid and no recent rejects */
    bool  offsets_ok;         /* current sensor calibration done and in range */
    bool  params_ok;
} veh_in_t;

typedef struct {
    float iq_ref, id_ref;     /* A peak, to the current loop */
    bool  pwm_enable;
    bool  lock_zero_vector;   /* anti-theft: low sides on at standstill */
    uint8_t state;
    uint16_t faults;
    bool  cruise_active, regen_active, reverse_active;
    float t_motor_est;        /* C, sensor (or backup model if it failed), raised by the guard model if the sensor reads far too low */
    float speed_limit_kmh;
    uint8_t mode;
} veh_out_t;

typedef struct {
    uint8_t state;
    uint16_t faults;
    float iq_ramped;
    float batt_lim_scale;     /* 0..1, from battery-current regulator */
    float t_air;              /* C, air temperature taken from the motor sensor at key-on, 50 C at most */
    float t_model;            /* C, backup thermal model; follows a working sensor */
    float t_guard;            /* C, same model, never follows the sensor after start-up: catches a loose sensor */
    float guard_margin;       /* K, how far the guard may read above the sensor before it acts */
    float stall_timer;
    bool  stall_limit;
    float fault_clear_timer;
    float init_timer;
    bool  prev_park, prev_cruise;
    float cruise_hold_timer;
    bool  cruise;
    float cruise_speed, cruise_integ;
    bool  reverse;
    uint16_t thr_bad_ms;      /* consecutive out-of-window throttle samples */
    float regen_scale;        /* 0..1, regen battery-current regulator */
    bool  fet_ot, motor_ot;   /* over-temperature with 10 K hysteresis */
    const pack_t *pack;       /* voltage limits in use, never NULL */
    bool  pack_unknown;       /* stored pack setting not recognized */
    bool  pack_mismatch;      /* bus too high for the chosen pack; held until the setting or the key is cycled */
    float pack_timer;
} vehicle_t;

void vehicle_init(vehicle_t *v);                         /* starts with the default 72 V pack */
void vehicle_set_pack(vehicle_t *v, const pack_t *pack); /* NULL (unknown setting): 72 V limits and drive blocked */
void vehicle_step(vehicle_t *v, const veh_in_t *in, veh_out_t *out);
/* helper exposed for tests */
float vehicle_throttle_demand(float volts, bool *fault);

#endif
