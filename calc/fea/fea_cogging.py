"""Cogging torque at fine resolution: 13 rotor positions over one cogging period (360 / LCM(36, 32) = 1.25 deg),
air-gap mesh 0.12 mm. Fixes the aliasing in the coarse sweep (18 points per electrical period = 1 per cogging period).
Run: .venv/bin/python calc/fea/fea_cogging.py"""
import json, math, os, sys
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fea_motor as F

def task(a):
    return F.solve(a, iph_override={"A": 0.0, "B": 0.0, "C": 0.0}, mesh_args={"h_gap": 0.12, "h_core": 2.5})

if __name__ == "__main__":
    period = 360.0 / (F.Q * F.P // math.gcd(F.Q, F.P))
    angles = list(np.linspace(0, period, 13))
    with Pool(8) as pool:
        rows = pool.map(task, angles)
    tq = np.array([r[1] for r in rows])
    tq -= tq.mean()
    out = {"cogging_period_deg": period, "points": len(angles), "cogging_pkpk_Nm": float(np.ptp(tq)),
           "rated_torque_Nm": 42.2, "cogging_pct_of_cruise_torque": float(100 * np.ptp(tq) / 42.2),
           "n_elem": rows[0][2]["n_elem"], "torque_by_angle": [float(x) for x in tq]}
    print(f"Cogging (fine): {np.ptp(tq):.2f} Nm pk-pk over {period:.3f} deg ({out['cogging_pct_of_cruise_torque']:.1f} % of 42 Nm cruise torque); "
          f"{out['n_elem']} elements")
    p = os.path.join(F.OUT, "fea_results.json")
    d = json.load(open(p)); d["cogging_fine"] = out; d.pop("cogging_pkpk", None)
    json.dump(d, open(p, "w"), indent=2)
