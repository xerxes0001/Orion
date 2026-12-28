#!/usr/bin/env python3
"""Generate ORION wiring schematic (SVG/PDF/PNG) and printable A4 orange target."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, FancyArrowPatch

OUT = os.path.dirname(os.path.abspath(__file__))

NAVY = "#17324d"; BLUE = "#1f6fb2"; RED = "#c62828"; BLACK = "#111111"
ORANGE = "#e06a00"; GREEN = "#2e7d32"; GREY = "#666666"; LIGHT = "#eef4fa"
PURPLE = "#6a3d9a"


def box(ax, x, y, w, h, title, lines=(), fc=LIGHT, ec=NAVY, tc=NAVY, fs=8.4, tfs=9.8, lw=1.8, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.2",
                                linewidth=lw, edgecolor=ec, facecolor=fc, linestyle=ls, zorder=2))
    ax.text(x + w / 2, y + h - 1.5, title, ha="center", va="top", fontsize=tfs,
            fontweight="bold", color=tc, zorder=3)
    for i, line in enumerate(lines):
        ax.text(x + 1.0, y + h - 4.2 - i * 2.15, line, ha="left", va="top", fontsize=fs,
                color=tc, zorder=3)


def wire(ax, pts, color=BLACK, lw=2.2, style="-", z=1):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    ax.plot(xs, ys, color=color, linewidth=lw, linestyle=style, solid_capstyle="round",
            solid_joinstyle="round", zorder=z)


def arrow(ax, p0, p1, color=BLUE, lw=2.0, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle=style, mutation_scale=13,
                                 linewidth=lw, color=color, linestyle=ls, zorder=4))


def dot(ax, x, y, color=BLACK):
    ax.add_patch(Circle((x, y), 0.55, color=color, zorder=5))


def clean_svg(path):
    """Matplotlib leaves trailing spaces in SVG path data; strip for clean diffs."""
    text = open(path, "r", encoding="utf-8").read()
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(line.rstrip() for line in text.splitlines()) + "\n")


def draw_schematic():
    fig, ax = plt.subplots(figsize=(19, 14.2))
    ax.set_xlim(0, 208); ax.set_ylim(0, 150); ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.text(104, 148.0, "ORION — Wiring Schematic (design reference, not a tested harness)",
            ha="center", va="top", fontsize=18, fontweight="bold", color=NAVY)
    ax.text(104, 143.8, "3S LiPo feeds motors through E-stop/relay and feeds a fused 5 V buck for the MG996R servos. ESP32 owns all logic and both PWM signals; battery/buck/ESP32/servos share a common ground star.",
            ha="center", va="top", fontsize=9.3, color=GREY)

    # ---------- Top row: laptop, ESP32, relay logic, ground note ----------
    box(ax, 4, 121, 42, 19, "LAPTOP (USB)",
        ["OpenCV target detection + tracker", "python3 -m orion run", "USB1 -> ESP32 (single serial link)",
         "USB2 -> webcam", "Starts disarmed; --arm required"],
        fc="#e3f2fd", ec=BLUE, fs=8.0, tfs=10.0)
    box(ax, 54, 121, 60, 19, "ESP32 DEVKIT (fire + PWM servo controller)",
        ["USB serial 115200 8N1: HB ARM FIRE STOP SERVO ...",
         "GPIO26 -> relay IN (active H/L configurable)",
         "GPIO18 -> pan PWM | GPIO19 -> tilt PWM (50 Hz)",
         "GPIO2 -> status LED | 5V+GND -> relay logic",
         "600 ms FIRE pulse, 700 ms cooldown, 1.5 s watchdog"],
        fc="#e8f5e9", ec=GREEN, fs=7.7, tfs=9.0)
    box(ax, 122, 121, 44, 19, "5 V RELAY MODULE",
        ["Logic: VCC, GND, IN", "Coil powered from ESP32 5V",
         "IN <- ESP32 GPIO26", "Dry contacts COM / NO >=10 A DC",
         "NO open when de-energized / boot"],
        fc="#f3e5f5", ec=PURPLE, fs=7.8, tfs=9.2)
    box(ax, 172, 121, 32, 19, "GROUND NOTE",
        ["Common star point:", "battery -, buck, ESP32,", "relay, servo GND tied.",
         "Motor return heavy wire", "straight to battery star."],
        fc="#f5f5f5", ec=GREY, tc=NAVY, fs=6.9, tfs=8.0, lw=1.3)

    arrow(ax, (46, 131), (54, 131), color=BLUE, lw=2.2)
    ax.text(50, 132.6, "USB", ha="center", fontsize=7.6, color=BLUE)
    arrow(ax, (114, 136), (122, 136), color=ORANGE, lw=2.2)
    ax.text(118, 137.6, "GPIO26", ha="center", fontsize=7.4, color=ORANGE)
    wire(ax, [(110, 121), (110, 118), (132, 118), (132, 121)], ORANGE, lw=1.7)
    arrow(ax, (132, 119), (132, 121), color=ORANGE, lw=1.7)
    ax.text(145, 119.2, "5V/GND", ha="center", fontsize=7.0, color=ORANGE)

    # ---------- Servo row ----------
    box(ax, 8, 88, 44, 22, "PAN MG996R (180-class PWM)",
        ["Signal <- ESP32 GPIO18", "VCC <- buck +5 V_SERVO",
         "GND -> common star", "0 deg = 1500 us; software -70..+70 deg"],
        fc="#fff3e0", ec=ORANGE, fs=7.8, tfs=8.8)
    box(ax, 58, 88, 44, 22, "TILT MG996R (180-class PWM)",
        ["Signal <- ESP32 GPIO19", "VCC <- buck +5 V_SERVO",
         "GND -> common star", "0 deg = 1500 us; software -12..+20 deg"],
        fc="#fff3e0", ec=ORANGE, fs=7.8, tfs=8.8)
    box(ax, 148, 88, 56, 24, "5 V 5 A BUCK / UBEC",
        ["12 V_SW -> 3 A fuse -> IN", "OUT set/verified to 5.0 V before wiring",
         "5 V_SERVO -> both MG996R VCC pins", "GND -> common star; never ESP32 5V pin"],
        fc="#fff3e0", ec=ORANGE, fs=7.8, tfs=9.2)

    # ESP32 PWM signals to servos
    wire(ax, [(64, 121), (64, 114), (30, 114), (30, 110)], ORANGE, lw=2.0)
    arrow(ax, (30, 111), (30, 110), color=ORANGE, lw=2.0)
    ax.text(38, 115.2, "GPIO18 pan PWM (50 Hz)", ha="left", fontsize=7.2, color=ORANGE)
    wire(ax, [(74, 121), (74, 117), (80, 117), (80, 110)], ORANGE, lw=2.0)
    arrow(ax, (80, 111), (80, 110), color=ORANGE, lw=2.0)
    ax.text(82, 117.8, "GPIO19 tilt PWM", ha="left", fontsize=7.2, color=ORANGE)

    # Buck 5 V output rail to servo VCC arrows
    wire(ax, [(168, 88), (168, 82), (78, 82)], RED, lw=2.2)
    wire(ax, [(28, 82), (78, 82)], RED, lw=2.2)
    arrow(ax, (28, 83), (28, 88), color=RED, lw=2.0)
    arrow(ax, (78, 83), (78, 88), color=RED, lw=2.0)
    dot(ax, 78, 82, RED)
    ax.text(104, 83.2, "5 V_SERVO rail (buck output)", ha="center", fontsize=7.3, color=RED)

    # ---------- Main power chain ----------
    box(ax, 4, 52, 34, 16, "3S LiPo 11.1 V",
        ["2200 mAh, 25C+ (XT60)", "LiPo alarm on balance lead"],
        fc="#ffebee", ec=RED, fs=7.7, tfs=9.2)
    ax.add_patch(FancyBboxPatch((44, 56), 12, 8, boxstyle="round,pad=0.2,rounding_size=0.6",
                                facecolor="#fff8e1", edgecolor=RED, lw=1.6, zorder=2))
    ax.text(50, 60, "7.5 A", ha="center", va="center", fontsize=8.2, fontweight="bold", color=RED)
    ax.add_patch(FancyBboxPatch((61, 56), 16, 8, boxstyle="round,pad=0.2,rounding_size=0.6",
                                facecolor="#fff8e1", edgecolor=RED, lw=1.6, zorder=2))
    ax.text(69, 60, "MASTER", ha="center", va="center", fontsize=7.6, fontweight="bold", color=RED)
    wire(ax, [(38, 60), (44, 60)], RED, lw=2.8)
    wire(ax, [(56, 60), (61, 60)], RED, lw=2.8)
    wire(ax, [(77, 60), (96, 60)], RED, lw=2.8)
    dot(ax, 86, 60, RED)
    ax.text(86, 58.2, "12 V_SW", ha="center", fontsize=7.4, color=RED, fontweight="bold")

    # 3 A fused buck branch from 12 V_SW node up to buck input
    wire(ax, [(86, 60), (86, 64)], RED, lw=2.2)
    ax.add_patch(FancyBboxPatch((80, 64), 12, 6, boxstyle="round,pad=0.2,rounding_size=0.6",
                                facecolor="#fff8e1", edgecolor=ORANGE, lw=1.5, zorder=3))
    ax.text(86, 67, "3 A", ha="center", va="center", fontsize=7.8, fontweight="bold", color=ORANGE, zorder=4)
    wire(ax, [(86, 70), (86, 74), (178, 74), (178, 88)], RED, lw=2.2)
    arrow(ax, (178, 86), (178, 88), color=RED, lw=2.0)
    ax.text(132, 75.2, "fused 12 V branch to buck IN", ha="center", fontsize=7.1, color=RED)

    # E-stop and relay contact path
    box(ax, 96, 52, 30, 16, "E-STOP (NC)",
        ["latching mushroom", "hardwired in motor + only"],
        fc="#ffebee", ec=RED, tc=RED, fs=7.4, tfs=8.6)
    ax.add_patch(FancyBboxPatch((134, 46), 58, 24, boxstyle="round,pad=0.25,rounding_size=1.0",
                                facecolor="#f3e5f5", edgecolor=PURPLE, lw=1.8, ls="--", zorder=2))
    ax.text(163, 69.3, "RELAY CONTACTS (dry, coil-isolated)", ha="center", va="top",
            fontsize=8.6, fontweight="bold", color=PURPLE, zorder=3)
    ax.text(163, 66.2, "SPDT COM + NO used (NC unused); rating >=10 A DC", ha="center", va="top",
            fontsize=7.0, color=GREY, zorder=3)
    ax.text(163, 62.8, "NO closes only during FIRE / coil energized", ha="center", va="top",
            fontsize=7.0, color=GREY, zorder=3)
    dot(ax, 152, 55, PURPLE)
    ax.text(145, 52.6, "COM", ha="center", va="center", fontsize=7.2, fontweight="bold", color=PURPLE, zorder=3)
    wire(ax, [(152, 55), (166, 58)], BLACK, lw=2.0, z=4)
    dot(ax, 174, 55, PURPLE)
    ax.text(181, 52.6, "NO", ha="center", va="center", fontsize=7.2, fontweight="bold", color=PURPLE, zorder=3)
    wire(ax, [(126, 60), (134, 60), (134, 55), (152, 55)], RED, lw=2.4, z=4)

    # NO output to both motors
    wire(ax, [(174, 55), (182, 55), (182, 44), (124, 44)], RED, lw=2.6, z=4)
    dot(ax, 168, 44, RED)
    arrow(ax, (124, 45), (124, 42), color=RED, lw=2.0)
    arrow(ax, (168, 45), (168, 42), color=RED, lw=2.0)

    # Motors
    box(ax, 104, 26, 40, 16, "M1 TOP 130 12 V",
        ["red + -> relay NO", "black - -> battery return", "drives TOP flywheel"],
        fc="#eceff1", ec=BLACK, fs=7.6, tfs=8.6)
    box(ax, 150, 26, 40, 16, "M2 BOTTOM 130 12 V",
        ["black + -> relay NO", "red - -> battery return", "opposite polarity -> counter-rotate"],
        fc="#eceff1", ec=BLACK, fs=7.5, tfs=8.6)

    # Ground return bus
    wire(ax, [(21, 52), (21, 19), (188, 19)], BLACK, lw=2.5)
    wire(ax, [(124, 26), (124, 19)], BLACK, lw=2.2)
    wire(ax, [(168, 26), (168, 19)], BLACK, lw=2.2)
    dot(ax, 21, 19, BLACK); dot(ax, 124, 19, BLACK); dot(ax, 168, 19, BLACK)
    ax.text(105, 16.6, "Battery - / motor return bus -> common ground STAR POINT (also buck GND, ESP32 GND, relay GND, servo GND)",
            ha="center", fontsize=7.0, color=BLACK)

    # Compact legend
    ax.add_patch(FancyBboxPatch((4, 2), 200, 12, boxstyle="round,pad=0.25,rounding_size=1.0",
                                facecolor="#fafafa", edgecolor="#b0bec5", lw=1.1, zorder=2))
    ax.text(6, 12.3, "WIRE KEY", va="top", fontsize=7.6, fontweight="bold", color=NAVY)
    items = [
        (RED, "12 V positive (fused/switched; to buck and motor path)"),
        (BLACK, "Common ground / motor return (star at battery -)"),
        (BLUE, "USB data (laptop -> ESP32 + webcam)"),
        (ORANGE, "PWM servo signal / relay logic signal / 5 V branch markup"),
        (PURPLE, "Relay coil-to-contact boundary (dry contacts)"),
        (GREEN, "ESP32 logic domain (boot DISARMED, relay OFF)"),
    ]
    for i, (c, label) in enumerate(items):
        col = i % 2; row = i // 2
        xx = 18 + col * 96; yy = 10.4 - row * 2.7
        ax.plot([xx, xx + 5], [yy, yy], color=c, lw=2.4)
        ax.text(xx + 6.5, yy, label, va="center", fontsize=6.7, color=NAVY)
    ax.text(202, 3.0, "Reference only — verify relay trigger, fuse, polarity, common ground and buck output (5.0 V) before connecting hardware.",
            ha="right", va="bottom", fontsize=6.6, color=GREY, style="italic")

    for ext in ("png", "svg", "pdf"):
        path = os.path.join(OUT, f"orion_wiring_schematic.{ext}")
        fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
        if ext == "svg":
            clean_svg(path)
        print("wrote", path)
    plt.close(fig)


def draw_target():
    # A4 portrait 210 x 297 mm
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 210); ax.set_ylim(0, 297); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 210, 297, facecolor="white", edgecolor="none"))
    cx, cy = 105, 165
    # solid orange disk tuned to OpenCV orange detector
    ax.add_patch(Circle((cx, cy), 62, facecolor=ORANGE, edgecolor="black", linewidth=2.0))
    # thin black outer ring and crosshair outside target for alignment (not detected)
    for r, lw in ((76, 1.5), (90, 0.8)):
        ax.add_patch(Circle((cx, cy), r, facecolor="none", edgecolor="black", linewidth=lw))
    ax.plot([cx - 98, cx - 80], [cy, cy], color="black", lw=1.2)
    ax.plot([cx + 80, cx + 98], [cy, cy], color="black", lw=1.2)
    ax.plot([cx, cx], [cy - 98, cy - 80], color="black", lw=1.2)
    ax.plot([cx, cx], [cy + 80, cy + 98], color="black", lw=1.2)
    # corner registration marks
    for x in (10, 200):
        for y in (10, 287):
            ax.plot([x - 5, x + 5], [y, y], color="black", lw=0.8)
            ax.plot([x, x], [y - 5, y + 5], color="black", lw=0.8)
    ax.text(105, 283, "ORION TARGET", ha="center", va="top", fontsize=17, fontweight="bold", color=NAVY)
    ax.text(105, 273, "Print at 100% scale on A4 — tape flat on cardboard", ha="center", fontsize=10, color=GREY)
    ax.text(105, 258, "Orange disk: 124 mm diameter (RGB approx 224,106,0 / #E06A00)", ha="center", fontsize=9, color=GREY)
    ax.text(105, 28, "Adjust CameraConfig.hsv_lower / hsv_upper if your printer ink differs.", ha="center", fontsize=9, color=GREY)
    ax.text(105, 20, "Use ONLY 6 mm yellow hard BBs; wear eye protection.", ha="center", fontsize=9, color=RED, fontweight="bold")
    for ext in ("png", "svg", "pdf"):
        path = os.path.join(OUT, f"printed_target_A4.{ext}")
        fig.savefig(path, dpi=200, facecolor="white")
        if ext == "svg":
            clean_svg(path)
        print("wrote", path)
    plt.close(fig)


if __name__ == "__main__":
    draw_schematic()
    draw_target()
