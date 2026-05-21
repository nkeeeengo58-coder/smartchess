"""Small CLI test harness for `pi.rpi_service.dac`.

Usage (dry-run safe):
  python -m pi.rpi_service.dac_cli --status
  python -m pi.rpi_service.dac_cli --set-vouts 100 100 100 100 100 100
  python -m pi.rpi_service.dac_cli --set-freq 50
"""
import argparse
import pprint

from . import dac


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--status", action="store_true")
    p.add_argument("--set-vouts", nargs=6, type=float, help="Six voltages for VOUT0..VOUT5")
    p.add_argument("--set-freq", type=float, help="Set current frequency (Hz)")
    args = p.parse_args()

    if args.status:
        pprint.pprint(dac.get_status())
        return

    if args.set_freq is not None:
        dac.set_freq(args.set_freq)
        print(f"set freq -> {args.set_freq} Hz")
        pprint.pprint(dac.get_status())

    if args.set_vouts:
        vs = list(args.set_vouts)
        res = dac.set_vout_channels(vs)
        print("set_vouts result:")
        pprint.pprint(res)


if __name__ == "__main__":
    main()
