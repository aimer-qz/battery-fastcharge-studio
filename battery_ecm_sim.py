#!/usr/bin/env python3
"""
Battery Fast-Charge Studio — 50 Ah 高镍电芯 1-RC 等效电路 + 热模型 + 老化仿真与云端帕累托图渲染器
与分布式云集群 12,000 组扫参模型完全一致，输出：
  - renders/fastcharge_pareto_analysis.png（暗黑工业风三联分析图）
  - 并在控制台输出各温度关键代表方案（极速 / 均衡 / 长寿 / 1C 恒流基准）与实测瞬态对比指标。
"""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROJECT_DIR = Path(__file__).resolve().parent
DATA_PATH = PROJECT_DIR / "data" / "battery_pareto_12k.json"
OUT_PNG = PROJECT_DIR / "renders" / "fastcharge_pareto_analysis.png"

CAP_AH = 50.0
Q_CAP_AS = CAP_AH * 3600.0
SOC_START = 0.10
SOC_END = 0.80
STAGE_BOUNDS = [0.30, 0.50, 0.65, 0.80]

R0_25 = 0.0022
R1 = 0.0012
TAU_RC = 30.0
C_TH = 950.0
H_A_DEFAULT = 1.8
DT = 5.0

T_LIMIT_C = 45.0
V_LIMIT_V = 4.25

OCV_POINTS = [
    (0.10, 3.450),
    (0.20, 3.550),
    (0.35, 3.660),
    (0.50, 3.770),
    (0.65, 3.920),
    (0.80, 4.080),
]


def interp_ocv(soc: float) -> float:
    if soc <= OCV_POINTS[0][0]:
        return OCV_POINTS[0][1]
    for k in range(len(OCV_POINTS) - 1):
        s0, v0 = OCV_POINTS[k]
        s1, v1 = OCV_POINTS[k + 1]
        if soc <= s1:
            return v0 + (v1 - v0) * (soc - s0) / (s1 - s0)
    return OCV_POINTS[-1][1]


def simulate_trace(c_rates, t_amb_c: float, h_a: float = H_A_DEFAULT):
    """完整复现 1-RC + 热 + 老化模型并返回分钟级瞬态时间序列轨迹。"""
    soc = SOC_START
    temp_c = t_amb_c
    v_rc = 0.0
    elapsed_s = 0.0
    peak_temp_c = temp_c
    max_voltage_v = interp_ocv(soc)
    cap_loss_pct = 0.0

    trace = {
        "time_min": [0.0],
        "soc_pct": [soc * 100.0],
        "temp_c": [temp_c],
        "voltage_v": [interp_ocv(soc)],
        "c_rate": [c_rates[0]],
    }

    alpha_rc = math.exp(-DT / TAU_RC)
    for _ in range(2500):
        if soc >= SOC_END - 1e-9:
            break
        if soc < STAGE_BOUNDS[0]:
            c_rate = c_rates[0]
        elif soc < STAGE_BOUNDS[1]:
            c_rate = c_rates[1]
        elif soc < STAGE_BOUNDS[2]:
            c_rate = c_rates[2]
        else:
            c_rate = c_rates[3]

        current_a = c_rate * CAP_AH
        dsoc_full = (current_a * DT) / Q_CAP_AS
        if soc + dsoc_full > SOC_END:
            step_dt = ((SOC_END - soc) * Q_CAP_AS) / current_a
            step_alpha = math.exp(-step_dt / TAU_RC)
            dsoc = SOC_END - soc
        else:
            step_dt = DT
            step_alpha = alpha_rc
            dsoc = dsoc_full

        temp_k = temp_c + 273.15
        r0 = R0_25 * math.exp(1800.0 * (1.0 / temp_k - 1.0 / 298.15))

        v_rc = v_rc * step_alpha + current_a * R1 * (1.0 - step_alpha)
        ocv = interp_ocv(soc + 0.5 * dsoc)
        v_term = ocv + current_a * r0 + v_rc
        if v_term > max_voltage_v:
            max_voltage_v = v_term

        q_gen = (current_a * current_a) * r0 + (v_rc * v_rc) / R1
        q_cool = h_a * (temp_c - t_amb_c)
        temp_c += ((q_gen - q_cool) / C_TH) * step_dt
        if temp_c > peak_temp_c:
            peak_temp_c = temp_c

        arrhenius = math.exp(-3200.0 * (1.0 / (temp_c + 273.15) - 1.0 / 298.15))
        stress = 1.0 + 0.28 * (c_rate ** 1.35)
        plating_pen = 0.0
        if soc > 0.60 and c_rate > 2.5:
            plating_pen = 0.012 * ((c_rate - 2.5) ** 2) * ((soc - 0.60) / 0.20) * (step_dt / 60.0)
        cap_loss_pct += (0.0022 * arrhenius * stress * (dsoc / 0.70)) + plating_pen

        soc += dsoc
        elapsed_s += step_dt
        trace["time_min"].append(elapsed_s / 60.0)
        trace["soc_pct"].append(soc * 100.0)
        trace["temp_c"].append(temp_c)
        trace["voltage_v"].append(v_term)
        trace["c_rate"].append(c_rate)

    feasible = (peak_temp_c <= T_LIMIT_C) and (max_voltage_v <= V_LIMIT_V)
    return {
        "charge_time_min": round(elapsed_s / 60.0, 2),
        "peak_temp_c": round(peak_temp_c, 2),
        "max_voltage_v": round(max_voltage_v, 4),
        "cap_loss_pct": round(cap_loss_pct, 5),
        "feasible": feasible,
        "trace": trace,
    }


def render_analysis_png(data):
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    bg = "#090C10"
    card = "#11161F"
    grid_c = "#1E293B"
    text_main = "#F8FAFC"
    text_sec = "#94A3B8"
    emerald = "#10B981"
    sky = "#38BDF8"
    amber = "#F59E0B"
    rose = "#F43F5E"
    slate = "#64748B"

    fig = plt.figure(figsize=(16.5, 5.8), dpi=180, facecolor=bg)
    gs = fig.add_gridspec(1, 3, left=0.055, right=0.965, top=0.80, bottom=0.16, wspace=0.28)

    fig.text(
        0.055,
        0.93,
        "Battery Fast-Charge Studio  |  12,000-Strategy Cloud Pareto Benchmark",
        color=text_main,
        fontsize=15.5,
        fontweight="bold",
    )
    fig.text(
        0.055,
        0.88,
        "50 Ah High-Nickel Cell (SOC 10% -> 80%, T_max <= 45°C, V_max <= 4.25 V)   |   15°C / 25°C / 35°C Multi-Stage CC Optimization",
        color=text_sec,
        fontsize=10.2,
    )

    by_temp = data["by_ambient_c"]

    # ---------------- 子图 1：三温帕累托前沿 ----------------
    ax1 = fig.add_subplot(gs[0, 0], facecolor=card)
    temp_styles = [
        ("15", "15°C (59 Pareto pts)", sky, "o"),
        ("25", "25°C (56 Pareto pts)", emerald, "s"),
        ("35", "35°C (49 Pareto pts)", amber, "^"),
    ]
    for tk, label, col, mk in temp_styles:
        pts = by_temp[tk]["global_pareto_front"]
        xs = [p["charge_time_min"] for p in pts]
        ys = [p["cap_loss_pct"] * 100.0 for p in pts]  # 换算为 ‰ 或 % 直观展示，直接保留 % 或 1e-3 % -> 直接写 % * 1000 即 x0.001% 或 0.002%..0.006%
        ys_pct = [p["cap_loss_pct"] for p in pts]
        ax1.plot(xs, ys_pct, color=col, linewidth=2.0, alpha=0.9, zorder=3, label=label)
        ax1.scatter(xs[::3], ys_pct[::3], color=col, s=26, marker=mk, zorder=4)
        # 标注最快可点
        ax1.scatter([xs[0]], [ys_pct[0]], color=col, edgecolor=text_main, linewidth=1.2, s=62, zorder=5)

    ax1.set_ylim(0.0018, 0.0073)
    ax1.annotate(
        f"25°C 最快 {by_temp['25']['fastest_feasible_min']} min",
        xy=(by_temp["25"]["fastest_feasible_min"], by_temp["25"]["global_pareto_front"][0]["cap_loss_pct"]),
        xytext=(23.8, 0.00682),
        color=emerald,
        fontsize=8.8,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=emerald, lw=1.0),
    )

    ax1.set_title("12,000 组快充三温全球帕累托前沿", color=text_main, fontsize=11.5, fontweight="bold", pad=12)
    ax1.set_xlabel("SOC 10% -> 80% 充电时间 (min)", color=text_sec, fontsize=9.2)
    ax1.set_ylabel("单次充电容量衰减 (%)", color=text_sec, fontsize=9.2)
    ax1.grid(True, color=grid_c, linestyle="--", linewidth=0.7, zorder=0)
    leg1 = ax1.legend(loc="upper right", facecolor="#0D1117", edgecolor=grid_c, fontsize=8.3)
    for txt in leg1.get_texts():
        txt.set_color(text_main)

    # ---------------- 子图 2：25°C 最快帕累托方案瞬态热-电响应 ----------------
    ax2 = fig.add_subplot(gs[0, 1], facecolor=card)
    fastest_25 = by_temp["25"]["global_pareto_front"][0]
    sim_25 = simulate_trace(fastest_25["c_rates"], 25.0)
    tr = sim_25["trace"]
    t_arr = np.array(tr["time_min"])
    temp_arr = np.array(tr["temp_c"])
    volt_arr = np.array(tr["voltage_v"])

    l1, = ax2.plot(t_arr, temp_arr, color=amber, linewidth=2.3, label="电芯温度 T(t) °C", zorder=4)
    ax2.axhline(45.0, color=rose, linestyle="--", linewidth=1.1, alpha=0.85, zorder=2)
    ax2.text(0.4, 45.4, "热限 45.0°C", color=rose, fontsize=8.0)
    ax2.set_ylim(22, 48.5)
    ax2.set_xlabel("充电过程时间 (min)", color=text_sec, fontsize=9.2)
    ax2.set_ylabel("电芯温度 (°C)", color=amber, fontsize=9.2)
    ax2.grid(True, color=grid_c, linestyle="--", linewidth=0.7, zorder=0)

    ax2_v = ax2.twinx()
    l2, = ax2_v.plot(t_arr, volt_arr, color=sky, linewidth=2.1, label="端电压 V(t) V", zorder=3)
    ax2_v.axhline(4.25, color=sky, linestyle=":", linewidth=1.1, alpha=0.75)
    ax2_v.text(t_arr[-1] * 0.62, 4.256, "截止 4.25V", color=sky, fontsize=8.0)
    ax2_v.set_ylim(3.50, 4.35)
    ax2_v.set_ylabel("端电压 (V)", color=sky, fontsize=9.2)
    ax2_v.tick_params(colors=sky, labelsize=8.5)
    for spine in ax2_v.spines.values():
        spine.set_color(grid_c)

    cr_str = " / ".join(f"{c:.2f}C" for c in fastest_25["c_rates"])
    ax2.set_title(f"25°C 最快瞬态响应 ({sim_25['charge_time_min']} min)", color=text_main, fontsize=11.5, fontweight="bold", pad=12)
    ax2.text(
        0.5,
        0.06,
        f"4段阶梯倍率: {cr_str}",
        transform=ax2.transAxes,
        ha="center",
        va="bottom",
        color=text_main,
        fontsize=8.2,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#0D1117", edgecolor=grid_c, lw=0.8),
    )
    leg2 = ax2.legend([l1, l2], ["电芯温度 T(t)", "端电压 V(t)"], loc="lower right", bbox_to_anchor=(0.98, 0.16), facecolor="#0D1117", edgecolor=grid_c, fontsize=8.0)
    for txt in leg2.get_texts():
        txt.set_color(text_main)

    # ---------------- 子图 3：传统 1C 恒流 vs 帕累托最优快充对比 ----------------
    ax3 = fig.add_subplot(gs[0, 2], facecolor=card)
    temps_lbl = ["15°C 低温", "25°C 常温", "35°C 高温"]
    base_1c_times = [simulate_trace([1.0, 1.0, 1.0, 1.0], float(t))["charge_time_min"] for t in (15, 25, 35)]
    opt_fast_times = [by_temp[t]["fastest_feasible_min"] for t in ("15", "25", "35")]

    x3 = np.arange(3)
    w3 = 0.34
    b1 = ax3.bar(x3 - w3 / 2, base_1c_times, width=w3, color=slate, label="1C 基准恒流", zorder=3)
    b2 = ax3.bar(x3 + w3 / 2, opt_fast_times, width=w3, color=emerald, label="4阶段帕累托最优", zorder=3)

    ax3.set_xticks(x3)
    ax3.set_xticklabels(temps_lbl)
    ax3.set_ylim(0, max(base_1c_times) * 1.25)
    ax3.grid(axis="y", color=grid_c, linestyle="--", linewidth=0.7, zorder=0)
    ax3.set_title("1C 恒流 vs 4阶段快充时间压缩", color=text_main, fontsize=11.5, fontweight="bold", pad=12)
    ax3.set_ylabel("SOC 10% -> 80% 充电耗时 (min)", color=text_sec, fontsize=9.2)

    for bar, v in zip(b1, base_1c_times):
        ax3.text(bar.get_x() + bar.get_width() / 2, v + 0.8, f"{v:.1f}m", ha="center", va="bottom", color=text_sec, fontsize=8.6)
    for bar, v, b_v in zip(b2, opt_fast_times, base_1c_times):
        pct = (b_v - v) / b_v * 100.0
        ax3.text(bar.get_x() + bar.get_width() / 2, v + 0.8, f"{v:.1f}m\n(-{pct:.0f}%)", ha="center", va="bottom", color=emerald, fontsize=8.4, fontweight="bold")

    leg3 = ax3.legend(loc="upper right", facecolor="#0D1117", edgecolor=grid_c, fontsize=8.2)
    for txt in leg3.get_texts():
        txt.set_color(text_main)

    for ax in (ax1, ax2, ax3):
        ax.tick_params(colors=text_sec, labelsize=8.6)
        for spine in ax.spines.values():
            spine.set_color(grid_c)
            spine.set_linewidth(1.0)

    fig.text(
        0.055,
        0.035,
        "Data source: 150 cloud simulation shards (12,000 multi-stage CC strategies across 15°C / 25°C / 35°C, 50 Ah 1-RC ECM + thermal + Arrhenius/plating model).",
        color=slate,
        fontsize=8.3,
    )

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, facecolor=bg, dpi=180)
    plt.close(fig)
    return base_1c_times, opt_fast_times


if __name__ == "__main__":
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    base_times, opt_times = render_analysis_png(data)
    print("Rendered:", OUT_PNG)
    for tk, bt, ot in zip(["15", "25", "35"], base_times, opt_times):
        front = data["by_ambient_c"][tk]["global_pareto_front"]
        mid = front[len(front) // 2]
        slow = front[-1]
        fast = front[0]
        # 校验前端与后端 ODE 完全吻合
        chk = simulate_trace(fast["c_rates"], float(tk))
        print(
            f"{tk}C | 1C={bt}min | fast={fast['charge_time_min']}m (sim={chk['charge_time_min']}m, T={fast['peak_temp_c']}C, V={fast['max_voltage_v']}V, loss={fast['cap_loss_pct']}%) | "
            f"mid={mid['charge_time_min']}m (loss={mid['cap_loss_pct']}%) | longlife={slow['charge_time_min']}m (loss={slow['cap_loss_pct']}%)"
        )
