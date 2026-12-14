"""Every test runs on a virtual clock: a slow machine cannot change what happens first, and
waiting costs nothing. ``@pytest.mark.real_time`` opts out (real signals, threads, processes)."""

import asyncio
import time

import pytest


class VirtualClockLoop(asyncio.SelectorEventLoop):
    """Time jumps to the next timer whenever nothing is ready, so the machine's speed cannot
    change what happens first. Only for work that stays on the loop: no threads, no sockets."""

    def __init__(self):
        super().__init__()
        self._virtual = 0.0
        poll = self._selector.select

        def select(timeout=None):
            self._virtual += timeout or 0.0
            return poll(0)

        self._selector.select = select

    def time(self):
        return self._virtual

    def pass_time(self, seconds):
        self._virtual += seconds


async def on_the_loop(function, /, *args):
    """Stands in for ``asyncio.to_thread``: the same call, on the virtual clock."""
    await asyncio.sleep(0.005)
    return function(*args)


def run_virtually(main):
    with asyncio.Runner(loop_factory=VirtualClockLoop) as runner:
        return runner.run(main)


def pytest_configure(config):
    config.addinivalue_line("markers", "real_time: runs on the real clock")


@pytest.fixture(autouse=True)
def virtual_clock(request, monkeypatch):
    if request.node.get_closest_marker("real_time"):
        return
    really_sleep = time.sleep

    def sleep(seconds):
        """Code that would block in a thread runs on the loop here, so it moves the clock."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return really_sleep(seconds)
        loop.pass_time(seconds)

    monkeypatch.setattr(asyncio, "run", run_virtually)
    monkeypatch.setattr(asyncio, "to_thread", on_the_loop)
    monkeypatch.setattr(time, "sleep", sleep)
