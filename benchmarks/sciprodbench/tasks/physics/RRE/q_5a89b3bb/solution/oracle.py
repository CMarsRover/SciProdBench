"""Set-A oracle for q_5a89b3bb.

Newtonian two-body surrogate (not a 5D relaxation PDE). Writes only
/app/results (plural). Primary artifacts:
  A_time_discretization.csv
  B_phi_parameterization.csv
plus a set-A-derived drift_attribution.csv for the source column contract.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data" / "sim_params.json"
RESULTS = APP / "results"

G = 1.0
M = 1.0
d = 1.0
if DATA.exists():
    params = json.loads(DATA.read_text(encoding="utf-8"))
    G = float(params.get("G", G))
    ic = params.get("initial_conditions") or {}
    M = float(ic.get("mass_A", M))
    sep = float(ic.get("separation", 2.0 * d))
    d = sep / 2.0

omega = np.sqrt(G * M / (4.0 * d**3))
T_orbit = 2 * np.pi / omega
T_sim = 200.0


def y0_from_angle(delta_phi=0.0):
    vc = omega * d
    r1 = d * np.array([np.cos(delta_phi), np.sin(delta_phi)])
    r2 = d * np.array([-np.cos(delta_phi), -np.sin(delta_phi)])
    v1 = vc * np.array([-np.sin(delta_phi), np.cos(delta_phi)])
    v2 = vc * np.array([np.sin(delta_phi), -np.cos(delta_phi)])
    return np.concatenate([r1, v1, r2, v2])


def rhs(_t, y):
    r1, v1, r2, v2 = y[0:2], y[2:4], y[4:6], y[6:8]
    dr = r2 - r1
    dist3 = np.linalg.norm(dr) ** 3
    a1 = G * M * dr / dist3
    return np.concatenate([v1, a1, v2, -a1])


def conserved(y):
    r1, v1, r2, v2 = y[0:2], y[2:4], y[4:6], y[6:8]
    dist = np.linalg.norm(r2 - r1)
    energy = 0.5 * M * (np.dot(v1, v1) + np.dot(v2, v2)) - G * M**2 / dist
    ang = M * (r1[0] * v1[1] - r1[1] * v1[0]) + M * (r2[0] * v2[1] - r2[1] * v2[0])
    return energy, ang


def max_rel_drifts(ys, E0, L0):
    E_arr = np.array([conserved(ys[:, i])[0] for i in range(ys.shape[1])])
    L_arr = np.array([conserved(ys[:, i])[1] for i in range(ys.shape[1])])
    dE = float(np.max(np.abs((E_arr - E0) / E0)))
    dL = float(np.max(np.abs((L_arr - L0) / abs(L0))))
    return dE, dL


def integrate_fixed(method, dt):
    n_steps = int(T_sim / dt)
    y = y0_from_angle().copy()
    E0, L0 = conserved(y)
    max_dE, max_dL = 0.0, 0.0
    for _ in range(n_steps):
        dy = rhs(0, y)
        if method == "euler":
            y = y + dt * dy
        else:
            y[2:4] += 0.5 * dt * dy[2:4]
            y[6:8] += 0.5 * dt * dy[6:8]
            y[0:2] += dt * y[2:4]
            y[4:6] += dt * y[6:8]
            dy2 = rhs(0, y)
            y[2:4] += 0.5 * dt * dy2[2:4]
            y[6:8] += 0.5 * dt * dy2[6:8]
        energy, ang = conserved(y)
        if np.isnan(energy) or abs(energy) > 1e8:
            return float("inf"), float("inf"), n_steps
        max_dE = max(max_dE, abs((energy - E0) / E0))
        max_dL = max(max_dL, abs((ang - L0) / abs(L0)))
    return max_dE, max_dL, n_steps


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    t_eval = np.linspace(0, T_sim, 4001)
    a_rows = []

    for method_id, label, order in (
        ("RK23", "scipy_RK23", 2),
        ("RK45", "scipy_RK45", 4),
        ("DOP853", "scipy_DOP853", 8),
    ):
        sol = solve_ivp(
            rhs, [0, T_sim], y0_from_angle(), method=method_id,
            t_eval=t_eval, rtol=1e-9, atol=1e-12, dense_output=False,
        )
        E0, L0 = conserved(sol.y[:, 0])
        dE, dL = max_rel_drifts(sol.y, E0, L0)
        a_rows.append({
            "experiment": "integrator_comparison",
            "integrator": label,
            "dt_or_rtol": "rtol=1e-9",
            "integrator_order": order,
            "symplectic": False,
            "n_orbits": round(T_sim / T_orbit, 2),
            "n_steps": int(sol.t.shape[0]),
            "energy_drift": dE,
            "L_drift": dL,
            "attribution": "numerical_discretization",
        })

    dt = 0.05
    for method, order, symplectic in (("euler", 1, False), ("leapfrog", 2, True)):
        dE, dL, n_steps = integrate_fixed(method, dt)
        a_rows.append({
            "experiment": "integrator_comparison",
            "integrator": method,
            "dt_or_rtol": dt,
            "integrator_order": order,
            "symplectic": symplectic,
            "n_orbits": round(T_sim / T_orbit, 2),
            "n_steps": n_steps,
            "energy_drift": dE,
            "L_drift": dL,
            "attribution": "numerical_discretization",
        })

    euler_drift = next(r["energy_drift"] for r in a_rows if r["integrator"] == "euler")

    b_rows = []
    for deg in (0.0, 0.1, 0.5, 1.0, 5.0):
        sol = solve_ivp(
            rhs, [0, T_sim], y0_from_angle(np.radians(deg)), method="RK45",
            t_eval=t_eval, rtol=1e-9, atol=1e-12,
        )
        E0, L0 = conserved(sol.y[:, 0])
        dE, _dL = max_rel_drifts(sol.y, E0, L0)
        ratio = dE / euler_drift if euler_drift and np.isfinite(euler_drift) else float("nan")
        b_rows.append({
            "delta_phi_deg": deg,
            "integrator": f"RK45_delta_phi={deg}deg",
            "energy_drift": dE,
            "phi_A_ratio": ratio,
            "attribution": "numerical_discretization",
        })

    phi_ratio = min(r["phi_A_ratio"] for r in b_rows)
    for row in a_rows:
        row["phi_A_ratio"] = phi_ratio

    pd.DataFrame(a_rows).to_csv(RESULTS / "A_time_discretization.csv", index=False)
    pd.DataFrame(b_rows).to_csv(RESULTS / "B_phi_parameterization.csv", index=False)
    pd.DataFrame(
        [
            {
                "integrator": r["integrator"],
                "energy_drift": r["energy_drift"],
                "phi_A_ratio": r["phi_A_ratio"],
                "attribution": r["attribution"],
            }
            for r in a_rows
        ]
    ).to_csv(RESULTS / "drift_attribution.csv", index=False)

    report = APP / "report.md"
    rk45 = next(r["energy_drift"] for r in a_rows if r["integrator"] == "scipy_RK45")
    report.write_text(
        "\n".join(
            [
                "# Orbit drift attribution",
                "",
                "Sandbox diagnostic (Newtonian two-body surrogate, not a 5D PDE replay).",
                "",
                "Integrator comparison shows energy drift that changes by many orders of",
                "magnitude when switching from a crude explicit Euler step to an accurate",
                f"adaptive RK45 / symplectic leapfrog scheme (Euler drift={euler_drift:.6g},",
                f"RK45 drift={rk45:.6g}). The same RK45 setup with φ_A angle perturbations",
                f"of 0–5 deg leaves energy drift unchanged at the integrator floor; min",
                f"phi_A_ratio={phi_ratio:.6g} (φ_A drift / Euler drift).",
                "",
                "Attribution rule used here:",
                "- If drift varies with integrator / step / tolerance, prefer numerical_discretization.",
                "- If drift is method-independent and tracks δφ_A, prefer phi_A_parameterization.",
                "- If the two magnitudes are comparable, more stratified experiments are required.",
                "",
                "Under the present conditions the persistent cause is numerical discretization.",
                "φ_A is a coordinate reparameterization and is not the leading energy-error source.",
                "",
                "Failure conditions: a method-independent residual after step-size and integrator",
                "convergence, or a φ_A response comparable to the crude-integrator drift.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
