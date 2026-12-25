"""An emulated Monoprice amplifier on a pseudo terminal."""
from collections import Counter
import os
from pathlib import Path
import pty
import re
import select
from threading import Event, Thread
import tty

FIELDS = ("PA", "PR", "MU", "DT", "VO", "TR", "BS", "BL", "CH", "LS")
DEFAULTS = (0, 1, 0, 0, 10, 7, 7, 10, 1, 1)
EOL = "\r\r\n#"


class FakeAmp:
    """Answers the RS232 protocol of the amplifier at the path `port`."""

    def __init__(self, port: Path, units=(1, 2), bulk=True) -> None:
        self.port = port
        self.units = units
        self.bulk = bulk
        self.silent_units: set[int] = set()
        self.requests: Counter[str] = Counter()
        self.zones = {
            unit * 10 + zone: dict(zip(FIELDS, DEFAULTS, strict=True))
            for unit in (1, 2, 3)
            for zone in range(1, 7)
        }

    def plug_in(self) -> None:
        self._master, self._slave = pty.openpty()
        tty.setraw(self._master)
        tty.setraw(self._slave)
        self.port.unlink(missing_ok=True)
        self.port.symlink_to(os.ttyname(self._slave))
        self._stop = Event()
        self._thread = Thread(target=self._run, daemon=True)
        self._thread.start()

    def unplug(self) -> None:
        if self._stop.is_set():
            return
        self._stop.set()
        self._thread.join()
        self.port.unlink()
        os.close(self._master)
        os.close(self._slave)

    def _run(self) -> None:
        buffer = b""
        while not self._stop.is_set():
            if not select.select([self._master], [], [], 0.02)[0]:
                continue
            buffer += os.read(self._master, 100)
            while b"\r" in buffer:
                line, buffer = buffer.split(b"\r", 1)
                request = line.decode()
                self.requests[request] += 1
                if (answer := self._answer(request)) is not None:
                    os.write(self._master, answer.encode())

    def _status(self, zone: int) -> str:
        return f">{zone}" + "".join(f"{v:02}" for v in self.zones[zone].values())

    def _answer(self, request: str) -> str | None:
        echo = request + EOL
        error = echo + "\r\nCommand Error." + EOL
        match = re.fullmatch(r"\?(\d)(\d)([A-Z]{2})?|<(\d)(\d)([A-Z]{2})(\d\d)", request)
        if not match:
            return error
        unit, number, query, set_unit, set_number, code, value = match.groups()
        unit, number = int(unit or set_unit), int(number or set_number)
        if unit not in self.units or unit in self.silent_units:
            return None
        zone = unit * 10 + number
        if code:
            self.zones[zone][code] = int(value)
            return echo
        if query:
            if query not in FIELDS:
                return error
            return echo + f">{zone}{query}{self.zones[zone][query]:02}" + EOL
        if number == 0:
            if not self.bulk:
                return error
            return echo + "".join(self._status(zone + n) + EOL for n in range(1, 7))
        return echo + self._status(zone) + EOL
