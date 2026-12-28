#!/usr/bin/env python3
"""Generate ORION wiring schematic (SVG/PDF/PNG) and printable A4 orange target."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, FancyArrowPatch, Polygon
from matplotlib.lines import Line2D

OUT = os.path.dirname(os.path.abspath(__file__))

NAVY = "#17324d"; BLUE = "#1f6fb2"; RED = "#c62828"; BLACK = "#111111"
ORANGE = "#e06a00"; GREEN = "#2e7d32"; GREY = "#666666"; LIGHT = "#eef4fa"
PURPLE = "#6a3d9a"


def box(ax, x, y, w, h, title, lines=(), fc=LIGHT, ec=NAVY, tc=NAVY, fs=10.5, tfs=11.5, lw=1.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.2",
                                linewidth=lw, edgecolor=ec, facecolor=fc, zorder=2))
    ax.text(x + w / 2, y + h - 1.7, title, ha="center", va="top", fontsize=tfs,
            fontweight="bold", color=tc, zorder=3)
    for i, line in enumerate(lines):
        ax.text(x + 1.2, y + h - 4.4 - i * 2.35, line, ha="left", va="top", fontsize=fs,
                color=tc, zorder=3)


def wire(ax, pts, color=BLACK, lw=2.2, style="-", z=1):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    ax.plot(xs, ys, color=color, linewidth=lw, linestyle=style, solid_capstyle="round",
            solid_joinstyle="round", zorder=z)


def arrow(ax, p0, p1, color=BLUE, lw=2.0, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle=style, mutation_scale=14,
                                 linewidth=lw, color=color, linestyle=ls, zorder=4))


def dot(ax, x, y, color=BLACK):
    ax.add_patch(Circle((x, y), 0.55, color=color, zorder=5))


def draw_schematic():
    fig, ax = plt.subplots(figsize=(19, 14.2))
    ax.set_xlim(0, 208); ax.set_ylim(0, 150); ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.text(104, 147.5, "ORION — Wiring Schematic (design reference, not a tested harness)",
            ha="center", va="top", fontsize=18, fontweight="bold", color=NAVY)
    ax.text(104, 143.5, "3S LiPo power path is isolated from laptop/USB logic. Verify polarities, servo voltage and relay trigger level on the bench before connecting the motors.",
            ha="center", va="top", fontsize=10.5, color=GREY)

    # ---------- Top row: laptop, servo adapter, ESP32, relay logic ----------
    box(ax, 4, 122, 44, 18, "LAPTOP (USB)",
        ["OpenCV target detection + tracker", "Python: python3 -m orion run",
         "USB1 -> servo bus adapter", "USB2 -> ESP32 fire controller", "Webcam on a separate USB port"],
        fc="#e3f2fd", ec=BLUE, tc=NAVY, fs=8.8, tfs=11)
    box(ax, 60, 122, 38, 18, "USB-BUS SERVO ADAPTER",
        ["Feetech/Waveshare TTL adapter", "USB data from laptop",
         "DC IN: fused 12 V servo branch", "3-pin bus out -> pan -> tilt"],
        fc="#fff3e0", ec=ORANGE, tc=NAVY, fs=8.5, tfs=9.6)
    box(ax, 108, 122, 48, 18, "ESP32 DEVKIT (fire controller)",
        ["USB serial 115200 8N1: HB / ARM / FIRE / STOP", "GPIO26 -> relay IN (verify active H/L)",
         "GPIO2 -> status LED | 5V+GND -> relay logic", "600 ms pulse, 700 ms cooldown, 1.5 s watchdog",
         "Boot state: DISARMED, relay OFF"],
        fc="#e8f5e9", ec=GREEN, tc=NAVY, fs=8.4, tfs=9.8)
    box(ax, 166, 122, 38, 18, "5 V RELAY MODULE",
        ["Logic: VCC, GND, IN", "Opto-isolated 5 V coil", "IN <- ESP32 GPIO26",
         "Contacts: COM / NO, >=10 A DC", "NO = off when de-energized"],
        fc="#f3e5f5", ec=PURPLE, tc=NAVY, fs=8.4, tfs=9.8)

    # USB links
    arrow(ax, (48, 135), (60, 135), color=BLUE, lw=2.2)
    ax.text(54, 136.6, "USB1", ha="center", fontsize=8.2, color=BLUE)
    wire(ax, [(48, 127), (53, 127), (53, 118), (104, 118), (104, 130)], BLUE, lw=2.0)
    arrow(ax, (104, 130), (108, 130), color=BLUE, lw=2.0)
    ax.text(90, 119.3, "USB2: ESP32 serial (115200)", ha="center", fontsize=7.8, color=BLUE)

    # ESP32 -> relay logic
    arrow(ax, (156, 135), (166, 135), color=ORANGE, lw=2.2)
    ax.text(161, 136.6, "GPIO26", ha="center", fontsize=8.0, color=ORANGE)
    wire(ax, [(148, 122), (148, 117.5), (178, 117.5), (178, 122)], ORANGE, lw=1.8)
    arrow(ax, (178, 120), (178, 122), color=ORANGE, lw=1.8)
    ax.text(158, 118.8, "5V/GND", ha="center", fontsize=7.4, color=ORANGE)

    # ---------- Servo row ----------
    box(ax, 22, 94, 34, 14, "PAN SERVO ID 1",
        ["STS3215 12 V", "inside central tower", "range -120..+120 deg (SW)"],
        fc="#fff3e0", ec=ORANGE, tc=NAVY, fs=8.4, tfs=9.6)
    box(ax, 86, 94, 34, 14, "TILT SERVO ID 2",
        ["STS3215 12 V", "right yoke pocket", "range -12..+20 deg"],
        fc="#fff3e0", ec=ORANGE, tc=NAVY, fs=8.4, tfs=9.6)
    # 3-pin bus from adapter bottom to pan, daisy-chain to tilt
    wire(ax, [(74, 122), (74, 111), (39, 111), (39, 108)], ORANGE, lw=2.2)
    arrow(ax, (39, 109), (39, 108), color=ORANGE, lw=2.0)
    ax.text(80, 112.4, "3-pin servo bus: VCC / GND / DATA (1 Mbps; verify pin order)", ha="left", fontsize=8.0, color=ORANGE)
    arrow(ax, (56, 101), (86, 101), color=ORANGE, lw=2.2)
    ax.text(71, 102.3, "daisy-chain", ha="center", fontsize=7.8, color=ORANGE)

    # ---------- Main power chain ----------
    box(ax, 4, 62, 32, 18, "3S LiPo 11.1 V",
        ["2200 mAh, 25C+ (XT60)", "Low-voltage alarm on", "balance plug (not drawn)"],
        fc="#ffebee", ec=RED, tc=NAVY, fs=8.6, tfs=10.2)
    ax.add_patch(FancyBboxPatch((44, 68.5), 12, 4.2, boxstyle="round,pad=0.2,rounding_size=0.6",
                                facecolor="#fff8e1", edgecolor=RED, lw=1.6, zorder=2))
    ax.text(50, 70.6, "7.5 A", ha="center", va="center", fontsize=9, fontweight="bold", color=RED)
    ax.text(50, 66.8, "main fuse", ha="center", fontsize=7.8, color=GREY)
    ax.add_patch(FancyBboxPatch((64, 68.5), 14, 4.2, boxstyle="round,pad=0.2,rounding_size=0.6",
                                facecolor="#fff8e1", edgecolor=RED, lw=1.6, zorder=2))
    ax.text(71, 70.6, "MASTER SW", ha="center", va="center", fontsize=8.3, fontweight="bold", color=RED)
    ax.text(71, 66.8, ">=10 A DC", ha="center", fontsize=7.8, color=GREY)
    wire(ax, [(36, 71), (44, 71)], RED, lw=2.8)
    wire(ax, [(56, 71), (64, 71)], RED, lw=2.8)
    wire(ax, [(78, 71), (112, 71)], RED, lw=2.8)
    dot(ax, 82, 71, RED)
    ax.text(90, 72.6, "12 V_SW", ha="center", fontsize=8.6, color=RED, fontweight="bold")

    # Servo branch from node up to adapter bottom (left of tilt box)
    wire(ax, [(82, 71), (82, 84)], RED, lw=2.2)
    ax.add_patch(FancyBboxPatch((77.5, 84), 9, 7, boxstyle="round,pad=0.2,rounding_size=0.6",
                                facecolor="#fff8e1", edgecolor=ORANGE, lw=1.6, zorder=4))
    ax.text(82, 87.5, "3 A", ha="center", va="center", fontsize=8.4, fontweight="bold", color=ORANGE, zorder=5)
    ax.text(72, 92.7, "3 A servo fuse", ha="right", fontsize=7.4, color=ORANGE)
    wire(ax, [(82, 91), (82, 114.5), (64, 114.5), (64, 122)], RED, lw=2.2)
    arrow(ax, (64, 118), (64, 122), color=RED, lw=2.0)

    # E-stop and motor positive path
    box(ax, 112, 64, 26, 12, "E-STOP (NC)",
        ["latching mushroom", "hardwired; no firmware sense"], fc="#ffebee", ec=RED, tc=RED, fs=7.4, tfs=8.8)
    wire(ax, [(138, 71), (142, 71), (142, 98)], RED, lw=2.8)

    # Relay dry-contact box
    ax.add_patch(FancyBboxPatch((148, 84), 56, 28, boxstyle="round,pad=0.25,rounding_size=1.0",
                                facecolor="#f3e5f5", edgecolor=PURPLE, lw=1.8, ls="--", zorder=2))
    ax.text(176, 110.3, "RELAY CONTACTS — dry, coil-isolated", ha="center", va="top",
            fontsize=9.6, fontweight="bold", color=PURPLE, zorder=3)
    ax.text(176, 106.8, "SPDT: COM + NO used (NC unused); rating >=10 A DC", ha="center", va="top",
            fontsize=7.9, color=GREY, zorder=3)
    wire(ax, [(142, 98), (160, 98)], RED, lw=2.8, z=3)
    dot(ax, 160, 98, PURPLE)
    ax.text(160, 94.3, "COM", ha="center", fontsize=8.4, fontweight="bold", color=PURPLE, zorder=3)
    wire(ax, [(160, 98), (173, 102)], BLACK, lw=2.4, z=4)
    dot(ax, 180, 98, PURPLE)
    ax.text(180, 102.0, "NO", ha="center", fontsize=8.4, fontweight="bold", color=PURPLE, zorder=3)
    ax.text(150.5, 87.2, "Contacts close only while relay coil is energized", fontsize=7.8, color=GREY, zorder=3)
    # logic/contact isolation dashed link
    wire(ax, [(197, 122), (197, 112)], PURPLE, lw=1.6, style="--", z=3)
    ax.text(196, 117.5, "coil/contact\nisolated", ha="right", va="center", fontsize=6.8, color=PURPLE)

    # NO output to motors
    wire(ax, [(180, 98), (180, 78), (133, 78), (133, 62)], RED, lw=2.8)
    dot(ax, 174, 78, RED)
    wire(ax, [(174, 78), (174, 62)], RED, lw=2.8)
    ax.text(157, 80.2, "switched 12 V+ via relay NO", ha="center", fontsize=7.8, color=RED)

    # Motors
    box(ax, 116, 46, 34, 16, "M1 TOP 130 12 V",
        ["red + -> relay NO", "black - -> battery GND", "drives TOP flywheel"],
        fc="#eceff1", ec=BLACK, tc=NAVY, fs=8.3, tfs=9.4)
    box(ax, 156, 46, 36, 16, "M2 BOTTOM 130 12 V",
        ["black + -> relay NO", "red - -> battery GND", "opposite polarity => counter-rotation"],
        fc="#eceff1", ec=BLACK, tc=NAVY, fs=8.1, tfs=9.4)
    # Ground return bus
    wire(ax, [(20, 62), (20, 38), (174, 38)], BLACK, lw=2.6)
    wire(ax, [(133, 46), (133, 38)], BLACK, lw=2.4)
    wire(ax, [(174, 46), (174, 38)], BLACK, lw=2.4)
    dot(ax, 133, 38, BLACK); dot(ax, 174, 38, BLACK)
    ax.text(100, 39.5, "Battery - / motor GND return bus — NOT connected to ESP32 5 V rail", ha="center",
            fontsize=8.2, color=BLACK)

    # Legend
    ax.add_patch(FancyBboxPatch((4, 3), 106, 30, boxstyle="round,pad=0.25,rounding_size=1.0",
                                facecolor="#fafafa", edgecolor="#b0bec5", lw=1.2, zorder=2))
    ax.text(6, 31.2, "WIRE / SAFETY KEY", va="top", fontsize=9.6, fontweight="bold", color=NAVY)
    legend_items = [
        (RED, "12 V battery / motor positive (fused and switched)"),
        (BLACK, "Battery negative / motor return only"),
        (BLUE, "USB data (laptop to servo adapter and ESP32)"),
        (ORANGE, "Servo bus / 3-pin power-data, and relay logic signal"),
        (PURPLE, "Relay logic and dry-contact boundary (isolated coil/contact)"),
        (GREEN, "ESP32 / USB logic domain (boot disarmed)"),
    ]
    for i, (c, label) in enumerate(legend_items):
        yy = 26.8 - i * 4.0
        ax.plot([6, 12], [yy, yy], color=c, lw=2.6)
        ax.text(14, yy, label, va="center", fontsize=8.2, color=NAVY)
    ax.text(204, 1.2, "Design reference only — verify relay trigger, fuse, polarity and servo voltage. E-stop is hardware NC in motor +; firmware cannot sense it.",
            ha="right", va="bottom", fontsize=7.4, color=GREY, style="italic")
    for ext in ("png", "svg", "pdf"):
        path = os.path.join(OUT, f"orion_wiring_schematic.{ext}")
        fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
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
        print("wrote", path)
    plt.close(fig)


if __name__ == "__main__":
    draw_schematic()
    draw_target()
