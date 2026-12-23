# CD 70 Electric Conversion: Hub Motor and Controller

Internal draft, 2026-11-16. **Not reviewed, not built, not tested.** Everything here is an engineering design package for a qualified engineer to review, prototype and test. Nothing here should be presented as production-ready or quoted to a client without the BrainX review and sign-off steps.

## What this is

A design for a 72 V hub motor and controller to convert a Honda CD 70 (Pakistan) to electric, planned for 1,000 units per month. **Revision B** (2026-12-09).

| | Value |
|---|---|
| Motor | Rear 17 inch integrated cast-wheel hub motor, 36/32, stator 244 mm, N38UH, 1500 W nameplate, **2.5 kW continuous, 169 Nm peak (FEA, 225 A)** |
| Speed / climb | 60 km/h (firmware limit); 15 % hill start with two riders |
| Battery | 72 V: 24S LiFePO4 30 Ah (bought complete), 60 A BMS. Option: 60 V, 20S, 70 A BMS, chosen by a controller setting (`integration/README.md` section 4.1) |
| Controller | 72 V, 55 A battery / 225 A phase, sine-wave FOC, STM32G431, 24 x 150 V MOSFETs |
| Frame | New swingarm rear (stock pivot tube and shock brackets re-used), 154 mm dropouts |
| Brake | Stock CD 70 rear drum, shoes, rod and pedal |

## Where to start

1. `production/drawings/CD70-EV_drawings.pdf`: dimensioned manufacturing drawings for every part.
2. `docs/revB-design-and-verification.md`: final numbers, what was simulated and verified, what is not done.
3. `motor/winding-procedure.md`, `integration/README.md`, `production/test-procedures.md`: build and test steps.
4. `docs/open-issues.md`: everything still open.

## Folders

| Folder | Content |
|---|---|
| `docs/` | Phase reports 0 to 10, assumptions, open issues, measurement list |
| `calc/` | Python calculations (`phase1` vehicle, `phase2` motor EM, `phase3` thermal/mechanical, `pack_performance` 72 V and 60 V packs, `phase5` controller), `params.py` inputs, `out/` results, `fea/` FEMM script |
| `motor/` | Build package, winding procedure, `cad/` generator plus STEP / DXF / PNG outputs |
| `controller/` | Controller README with layout rules, `kicad/` schematic generator, schematic, symbols, BOM, netlist checker |
| `firmware/` | STM32G431 firmware source, host unit tests, Makefile, linker script, vendor headers |
| `integration/` | Vehicle integration guide, dropout plates, enclosure, wiring diagram, wire list |
| `production/` | Process flow, tooling, test procedures, consolidated BOM |

## Regenerating everything

```bash
cd calc && ../.venv/bin/python phase1_vehicle.py && ../.venv/bin/python phase2_motor_em.py && ../.venv/bin/python phase3_thermal_mech.py && ../.venv/bin/python pack_performance.py && ../.venv/bin/python phase5_controller.py
```

```bash
.venv/bin/python motor/cad/build_motor_cad.py && .venv/bin/python motor/cad/winding_diagram.py
```

```bash
.venv/bin/python controller/kicad/gen_schematic.py && .venv/bin/python controller/kicad/check_netlist.py
```

```bash
.venv/bin/python integration/build_integration.py && .venv/bin/python production/build_bom.py
```

```bash
make -C firmware params test check all
```

The Python environment needs numpy, scipy, matplotlib, ezdxf and cadquery 2.8 (with cadquery-ocp 7.9 and multimethod 1.x).
