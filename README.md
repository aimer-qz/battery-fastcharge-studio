# Battery Fast-Charge Studio — 动力电池快充温升与老化帕累托引擎

An electro-thermal-aging **4-Stage Constant Current (MCC) Fast-Charging Optimizer** for high-nickel 50 Ah EV cells (`SOC 10% → 80%`), combining a **12,000-strategy distributed cloud Pareto sweep** (`15°C / 25°C / 35°C`) with a zero-dependency interactive browser simulator (`index.html`).

![Fast-Charge Pareto Analysis](renders/fastcharge_pareto_analysis.png)

---

## Core Highlights

### 1. 12,000-Strategy Cloud Pareto Sweep (`150` Shards)
Evaluated across three ambient temperatures (`15°C`, `25°C`, `35°C`) under strict industrial safety boundaries (**$T_{\max} \le 45.0^\circ\text{C}$**, **$V_{\max} \le 4.25\ \text{V}$**, stored in [`data/battery_pareto_12k.json`](data/battery_pareto_12k.json)):

| Ambient Temp | Evaluates / Feasible | Global Pareto Pts | Fastest Feasible (`10%→80%`) | Speedup vs. 1C CC (`42.0m`) | Lowest Single-Cycle Loss |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **`15°C`** | `4,050 / 1,246` (`30.77%`) | `59` | **`20.94 min`** (`3.07 / 3.35 / 1.97 / 1.01 C`) | **`-50.1%`** | **`0.00207%`** (`52.12 min`) |
| **`25°C`** | `4,050 / 1,464` (`36.15%`) | `56` | **`20.72 min`** (`3.05 / 2.51 / 2.18 / 1.14 C`) | **`-50.7%`** | **`0.00293%`** (`53.73 min`) |
| **`35°C`** | `3,900 / 666` (`17.08%`) | `49` | **`26.19 min`** (`2.11 / 1.59 / 1.64 / 1.19 C`) | **`-37.6%`** | **`0.00407%`** (`53.60 min`) |

### 2. Coupled Electro-Thermal-Aging ODE Model (`battery_ecm_sim.py`)
- **1-RC Equivalent Circuit**: Temperature-dependent ohmic resistance $R_0(T) = R_{0,25}\exp\left(1800\left(\frac{1}{T_K}-\frac{1}{298.15}\right)\right)$, polarization branch ($R_1 = 1.2\ \text{m}\Omega, \tau = 30\ \text{s}$), and piecewise-linear $\text{OCV}(\text{SOC})$.
- **Lumped Thermal Model**: Cell heat capacity $C_{\text{th}} = 950\ \text{J/K}$ with liquid-cooling dissipation $Q_{\text{cool}} = hA(T - T_{\text{amb}})$ driven by $I^2 R_0 + V_{\text{rc}}^2/R_1$.
- **Arrhenius + Lithium-Plating Degradation**: Accumulates SEI thermal stress and high-SOC (`> 60%`) high-rate (`> 2.5C`) plating penalties per step.

### 3. Zero-Dependency Interactive Workbench (`index.html`)
- **Clickable Global Pareto Front**: Click any non-dominated strategy point on the upper canvas to immediately load its `[C1, C2, C3, C4]` schedule.
- **Real-Time 5 ms ODE Re-Simulation**: Drag any C-rate slider or cooling coefficient `hA` slider and observe live temperature/voltage safety badges (`≤ 45°C` / `≤ 4.25V`) and dual-axis transient curves.

---

## Quick Start

```bash
# 1. Render 3-panel Pareto & transient figure from cloud sweep dataset
python battery_ecm_sim.py

# 2. Launch interactive workbench locally
python -m http.server 8769
# Visit http://127.0.0.1:8769/index.html
```

## License
Apache License 2.0
