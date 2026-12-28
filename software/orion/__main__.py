"""Command-line entry point: python3 -m orion {demo,run,calibrate}."""
import argparse
import json
import sys
import time

from . import __version__
from .calibrate import run_calibration
from .config import load_config
from .controller import ControllerError, OrionController
from .fire import FireLink, SerialLineTransport
from .servos import ServoRig
from .sim import run_demo


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="orion", description="ORION automated BB turret controller")
    p.add_argument("--version", action="version", version=f"orion {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("demo", help="software-in-the-loop simulation (no hardware, no OpenCV needed)")
    d.add_argument("--frames", type=int, default=360)
    d.add_argument("--disarmed", action="store_true", help="run without arming (fire count must be 0)")
    d.add_argument("--target-pan", type=float, default=38.0)
    d.add_argument("--target-tilt", type=float, default=5.0)
    d.add_argument("--verbose", action="store_true")
    d.add_argument("--json", action="store_true")

    r = sub.add_parser("run", help="run hardware closed loop (camera + ESP32 PWM servos/relay)")
    r.add_argument("--config", default=None, help="optional JSON config override")
    r.add_argument("--fire-port", default=None, help="ESP32 USB serial port (relay + pan/tilt servos)")
    r.add_argument("--camera", type=int, default=None)
    r.add_argument("--arm", action="store_true", help="enable automatic firing; omit for dry tracking only")
    r.add_argument("--frames", type=int, default=None, help="stop after N frames (default: infinite)")
    r.add_argument("--no-search", action="store_true", help="disable pan search sweep when target is lost")
    r.add_argument("--fps", type=float, default=None)
    r.add_argument("--telemetry-every", type=int, default=0, help="print JSON status every N frames")

    c = sub.add_parser("calibrate", help="centre both PWM servos (0/0) for mechanical horn alignment")
    c.add_argument("--config", default=None)
    c.add_argument("--fire-port", default=None, help="ESP32 USB serial port (relay + pan/tilt servos)")
    c.add_argument("--out", default="orion_calibration.json")
    return p


def cmd_demo(args) -> int:
    summary = run_demo(frames=args.frames, armed=not args.disarmed, target_pan_deg=args.target_pan,
                       target_tilt_deg=args.target_tilt, verbose=args.verbose)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"ORION demo: {summary['frames']} frames / {summary['duration_s']} s simulated")
        print(f"  target=({summary['target_pan_deg']}, {summary['target_tilt_deg']}) deg, "
              f"final=({summary['final_pan_deg']}, {summary['final_tilt_deg']}) deg, "
              f"final error={summary['final_abs_error_deg']} deg")
        print(f"  first lock={summary['first_lock_time_s']} s, locked frames={summary['locked_frames']}, "
              f"shots={summary['shots']} at {summary['shot_times_s']} s")
        print(f"  within servo limits={summary['within_limits']}, fire rejections={summary['fire_rejections']}")
        if args.verbose and summary["log_tail"]:
            print("  log tail:")
            for line in summary["log_tail"]:
                print("   ", line)
    # sanity exit code for CI-like use
    if not summary["within_limits"]:
        return 2
    if not args.disarmed and (summary["shots"] < 1 or (summary["final_abs_error_deg"] or 9) > 2.0):
        return 3
    return 0


def cmd_run(args) -> int:
    cfg = load_config(args.config)
    if args.fire_port:
        cfg.fire.port = args.fire_port
    if args.camera is not None:
        cfg.camera.index = args.camera
    if args.no_search:
        cfg.control.search_enabled = False
    if args.fps:
        cfg.camera.fps = int(round(args.fps))
    # imports are lazy so demo/tests work without OpenCV
    from .vision import Camera, detect_orange_target
    camera = Camera(cfg.camera)
    fire_transport = SerialLineTransport(cfg.fire.port, cfg.fire.baudrate, cfg.fire.command_timeout_s)
    fire = FireLink(fire_transport, timeout_s=cfg.fire.command_timeout_s)
    servos = ServoRig.from_config(fire, cfg.servos)
    controller = OrionController(cfg, camera, lambda f: detect_orange_target(f, cfg.camera),
                                 servos, fire, log=lambda m: print(f"[orion {time.strftime('%H:%M:%S')}] {m}",
                                                                   flush=True))
    try:
        fire.stop()  # ensure boot/disarmed relay state
        servos.enable(True)
        servos.center()
        if args.arm:
            controller.arm()
        else:
            print("ORION running DISARMED (tracking only). Pass --arm to allow automatic firing.")
        last_telemetry = [None]

        def on_step(res):
            if args.telemetry_every and res.frame_index % args.telemetry_every == 0:
                st = res.state
                print(json.dumps({"t": round(res.now, 2), "frame": res.frame_index,
                                  "pan_deg": round(st.pan_deg, 2), "tilt_deg": round(st.tilt_deg, 2),
                                  "visible": st.target_visible, "locked": st.locked,
                                  "searching": st.searching, "armed": res.armed,
                                  "shots": controller.shots}), flush=True)
        controller.run(max_frames=args.frames, fps=args.fps, on_step=on_step)
        print(f"ORION stopped: frames={controller.frame_index}, shots={controller.shots}")
        return 0
    except ControllerError as exc:
        print(f"ORION safety stop: {exc}", file=sys.stderr)
        controller.stop()
        return 1
    except KeyboardInterrupt:
        print("ORION interrupted; relay disarmed.")
        controller.stop()
        return 130
    finally:
        try:
            servos.close()
        finally:
            try:
                fire.close()
            finally:
                camera.close()


def cmd_calibrate(args) -> int:
    result = run_calibration(args.config, args.out, args.fire_port)
    print("Calibration centres both MG996R servos at 0 deg and stops the relay.")
    print("Install the horns with the barrel pointing forward (pan=0) and the cradle level (tilt=0).")
    print(json.dumps(result, indent=2))
    print(f"Merge {args.out} into your runtime config or pass it as --config, then verify directions disarmed.")
    return 0


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "demo":
        return cmd_demo(args)
    if args.command == "run":
        return cmd_run(args)
    if args.command == "calibrate":
        return cmd_calibrate(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
