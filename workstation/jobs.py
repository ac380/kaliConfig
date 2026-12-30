"""One installer per user, with a durable status snapshot and optional tmux session."""

import concurrent.futures
import fcntl
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import display

TMUX = ["tmux", "-L", "kaliconfig-v2", "-f", "/dev/null"]
SESSION = "install"


def active():
    return (
        shutil.which("tmux")
        and subprocess.run(
            [*TMUX, "has-session", "-t", SESSION], capture_output=True
        ).returncode
        == 0
    )


def status(data):
    path = data / "status.json"
    if not path.exists():
        print("No installation recorded yet.")
        return 0
    state = json.loads(path.read_text())
    if not state.get("end"):
        with (data / "install.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                state.update(phase="Interrupted", end=time.time(), running=[])
    display.summary(state)
    return int(bool(state["errors"]) or state["phase"] == "Interrupted")


def attach(data):
    if active():
        if not sys.stdin.isatty():
            raise SystemExit("Attach from a terminal or use --status.")
        subprocess.run(
            [*TMUX, "attach-session", "-t", SESSION],
            env={k: v for k, v in os.environ.items() if k != "TMUX"},
        )
    return status(data)


def launch(args):
    if active():
        raise SystemExit("Installer already running. Use ./install.sh --attach")
    if not shutil.which("tmux"):
        print("Installing tmux before starting the background session.", flush=True)
        subprocess.run(["sudo", "apt-get", "update"], check=True)
        subprocess.run(
            ["sudo", "apt-get", "install", "--no-remove", "-y", "tmux"], check=True
        )
    script = Path(__file__).with_name("setup.py").resolve()
    subprocess.run(
        [
            *TMUX,
            "new-session",
            "-d",
            "-s",
            SESSION,
            "-x",
            "90",
            "-y",
            "30",
            "-e",
            "KC_SESSION=1",
            sys.executable,
            "-B",
            str(script),
            *args,
        ],
        check=True,
    )
    print(
        "Session started. Use ./install.sh --attach to enter sudo credentials or watch progress."
    )


class Progress:
    def __init__(self, data, info, groups):
        self.path = data / "status.json"
        self.state = dict(
            groups=groups,
            info=info,
            start=time.time(),
            running=[],
            started={},
            done=[],
            errors={},
            phase="Starting",
        )
        self.mutex = threading.Lock()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.animate, daemon=True)

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state))
        tmp.replace(self.path)
        display.draw(self.state)

    def animate(self):
        while not self.stop.wait(0.16):
            if display.rich():
                with self.mutex:
                    display.draw(self.state)

    def perform(self, key, fn):
        with self.mutex:
            self.state["running"].append(key)
            self.state["started"][key] = time.time()
            self.save()
        try:
            fn()
        except (Exception, SystemExit) as exc:
            reason = str(exc) or type(exc).__name__
        else:
            reason = None
        with self.mutex:
            self.state["running"].remove(key)
            if reason:
                self.state["errors"][key] = reason
            else:
                self.state["done"].append(key)
            self.save()
        return reason is None

    def execute(self, worker, app_keys, jobs, authenticate):
        with (self.path.parent / "install.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit("Another installation is running. Use --status.")
            state = self.state
            state["phase"] = "Authenticating"
            self.save()
            try:
                authenticate()
                state["phase"] = "Installing"
                self.thread.start()
                if all(
                    self.perform(key, lambda key=key: worker(key))
                    for key in state["groups"]["System"]
                ):
                    with concurrent.futures.ThreadPoolExecutor(
                        max_workers=jobs
                    ) as pool:
                        futures = [
                            pool.submit(self.perform, k, lambda key=k: worker(key))
                            for k in app_keys
                        ]
                        for future in futures:
                            future.result()
                    for key in state["groups"]["Workspace"]:
                        self.perform(key, lambda: worker(key))
                    if "Cleanup" in state["groups"] and not state["errors"]:
                        self.perform(
                            "Remove duplicates", lambda: worker("Remove duplicates")
                        )
            except (Exception, KeyboardInterrupt) as exc:
                state["errors"]["Installer"] = str(exc) or type(exc).__name__
            finally:
                self.stop.set()
                if self.thread.ident:
                    self.thread.join()
                state.update(
                    end=time.time(),
                    phase="Finished with errors" if state["errors"] else "Complete",
                    running=[],
                    started={},
                )
                self.save()
                display.summary(state)
            return not state["errors"]
