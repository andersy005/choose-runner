"""Where a job runs, for every switch and every answer a badge can give.

The files in badges/ are healthchecks.io's own answers, recorded on 2026-12-25.
"""

import http.server
import os
import subprocess
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent.parent
BADGES = Path(__file__).parent / "badges"
UP = (BADGES / "up.json").read_bytes()

ANSWERS = {
    "/up.json3": (200, UP),
    "/late.json3": (200, (BADGES / "late.json").read_bytes()),
    "/down.json3": (200, (BADGES / "down.json").read_bytes()),
    "/failed.json3": (200, (BADGES / "failed.json").read_bytes()),
    "/deleted.json3": (200, (BADGES / "deleted.json").read_bytes()),
    "/wrong-address.json3": (404, (BADGES / "wrong-address.html").read_bytes()),
    "/error.json3": (500, UP),
    "/slow.json3": (200, UP),
    "/cut-off.json3": (200, UP[:20]),
    "/not-json.json3": (200, b"up"),
    "/other-json.json3": (200, b'["up"]'),
    "/nothing.json3": (200, b""),
    "/text-total.json3": (200, b'{"status": "up", "total": "0"}'),
    "/no-total.json3": (200, b'{"status": "up"}'),
    "/up-and-more.json3": (200, UP + b"garbage"),
    "/up-twice.json3": (200, UP + UP),
    "/broken-off.json3": (200, UP),
    "/2-states.json": (200, UP),
}


class Badge(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow.json3":
            time.sleep(12)
        status, body = ANSWERS[self.path]
        try:
            self.send_response(status)
            self.send_header("Content-Length", str(len(body) + (self.path == "/broken-off.json3")))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *_):
        pass


def choose(switch, badge, fleet="my-fleet"):
    with tempfile.NamedTemporaryFile("r") as output:
        started = time.monotonic()
        run = subprocess.run(
            ["bash", ROOT / "choose-runner.sh"],
            env={
                "PATH": os.environ["PATH"],
                "GITHUB_OUTPUT": output.name,
                "SWITCH": switch,
                "BADGE": badge,
                "FLEET": fleet,
                "HOSTED": "ubuntu-latest",
            },
            capture_output=True,
            text=True,
            check=False,
        )
        seconds = time.monotonic() - started
        return run.returncode, output.read(), run.stdout + run.stderr, seconds


class ChooseRunner(unittest.TestCase):
    def setUp(self):
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Badge)
        self.server.daemon_threads = True
        self.server.block_on_close = False
        self.address = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_only_auto_and_up_give_the_fleet(self):
        up = f"{self.address}/up.json3"
        cases = {
            "auto, badge up": (("auto", up), "my-fleet"),
            "switch hosted": (("hosted", up), "ubuntu-latest"),
            "switch missing": (("", up), "ubuntu-latest"),
            "switch unknown": (("Auto ", up), "ubuntu-latest"),
            "badge address missing": (("auto", ""), "ubuntu-latest"),
            "badge host out of reach": (("auto", "http://127.0.0.1:1/up.json3"), "ubuntu-latest"),
            "no fleet label": (("auto", up, ""), "ubuntu-latest"),
        }
        for path in ANSWERS:
            if path != "/up.json3":
                cases[f"badge {path[1:].removesuffix('.json3')}"] = (("auto", self.address + path), "ubuntu-latest")
        with ThreadPoolExecutor(len(cases)) as pool:
            answers = {case: pool.submit(choose, *args) for case, (args, _) in cases.items()}
        for case, (args, runner) in cases.items():
            with self.subTest(case=case):
                code, output, log, seconds = answers[case].result()
                self.assertEqual((code, output), (0, f"runner={runner}\n"), log)
                self.assertLess(seconds, 9, "a slow badge must not hold up the run")
                if args[1]:
                    self.assertNotIn(args[1], log, "the log must not show the badge's address")


if __name__ == "__main__":
    unittest.main()
