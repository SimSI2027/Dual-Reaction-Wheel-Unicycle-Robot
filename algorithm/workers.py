# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Many simulated flights at once, one process for each core of the PC, the same way on every system.

Not multiprocessing.Pool: if a worker dies it waits for ever. The proof stood still that way in CI, twice at the same place, until this file told where the
workers died (2026-12-29; the cause was in live/bench.py, variables()). Here one that dies is an error at once, with its last lines of code (faulthandler),
and each worker starts fresh on Linux too, as it always did on Windows, not as a copy of a process whose numpy already runs threads.
"""

from __future__ import annotations

import faulthandler
import multiprocessing
from concurrent.futures import ProcessPoolExecutor


def _begin(initializer, initargs) -> None:
    faulthandler.enable()
    if initializer is not None:
        initializer(*initargs)


class Pool:
    def __init__(self, processes: int | None = None, initializer=None, initargs: tuple = ()) -> None:
        most = min(processes or multiprocessing.cpu_count(), 61)      # (61: what Windows can wait for)
        self.own = ProcessPoolExecutor(most, multiprocessing.get_context("spawn"), _begin, (initializer, initargs))

    def map(self, function, tasks, chunksize: int = 1) -> list:
        return list(self.own.map(function, tasks, chunksize=chunksize))

    def __enter__(self) -> Pool:
        return self

    def __exit__(self, *_) -> None:
        self.own.shutdown(cancel_futures=True)
