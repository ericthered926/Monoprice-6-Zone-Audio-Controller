#!/usr/bin/env python3
"""List the status codes a Monoprice 6-zone amplifier answers.

Asks for every two letter code (?11AA to ?11ZZ) and prints those that are not
rejected. It only sends queries, never a command that changes something. Needs
nothing but Python on Linux or macOS. Home Assistant has to let go of the port
first: disable the Monoprice integration while this runs.

    python3 probe.py /dev/ttyUSB0
"""
import argparse
import fcntl
from itertools import product
import os
import select
from string import ascii_uppercase
import termios
import time
import tty

DOCUMENTED = {
    "PA": "public announcement",
    "PR": "power",
    "MU": "mute",
    "DT": "do not disturb",
    "VO": "volume",
    "TR": "treble",
    "BS": "bass",
    "BL": "balance",
    "CH": "source",
    "LS": "keypad connected",
}


def open_port(path: str) -> int:
    """Open the port with 9600 8N1, the setting after the amplifier powers on."""
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit(f"{path} is in use, disable the integration first") from None
    tty.setraw(fd)
    attrs = termios.tcgetattr(fd)
    attrs[2] &= ~(termios.PARENB | termios.CSTOPB | termios.CSIZE)
    attrs[2] |= termios.CS8 | termios.CREAD | termios.CLOCAL
    attrs[4] = attrs[5] = termios.B9600
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    return fd


def query(fd: int, code: str, timeout: float) -> str:
    """Send a query, return what follows its echo."""
    termios.tcflush(fd, termios.TCIOFLUSH)
    os.write(fd, f"?{code}\r".encode())
    answer = b""
    deadline = time.monotonic() + timeout
    # The echo and the answer each end with a #
    while answer.count(b"#") < 2:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            break
        answer += os.read(fd, 256)
    text = answer.decode("ascii", "replace").replace(f"?{code}", "", 1)
    return " ".join(text.replace("#", " ").split())


def main() -> None:
    """Probe all codes."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("port")
    parser.add_argument("--zone", default="11", help="zone to ask, default 11")
    parser.add_argument("--timeout", type=float, default=0.5, help="seconds per code")
    args = parser.parse_args()
    if not (args.zone.isdigit() and len(args.zone) == 2):
        parser.error("the zone has two digits, like 11")

    fd = open_port(args.port)
    if not query(fd, args.zone, 2).startswith(">"):
        raise SystemExit(f"The amplifier doesn't answer for zone {args.zone}")
    rejected = query(fd, f"{args.zone}00", args.timeout)
    print(f"Answer to an invalid code: {rejected or '(none)'}")

    found = []
    for letters in product(ascii_uppercase, repeat=2):
        code = "".join(letters)
        answer = query(fd, args.zone + code, args.timeout)
        if answer and answer != rejected:
            found.append(code)
            print(f"?{args.zone}{code}  {answer}  {DOCUMENTED.get(code, 'UNDOCUMENTED')}")
    unknown = [code for code in found if code not in DOCUMENTED]
    print(f"{len(found)} codes answered, {len(unknown)} of them undocumented")


if __name__ == "__main__":
    main()
