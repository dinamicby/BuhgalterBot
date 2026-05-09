from __future__ import annotations

from arq.worker import run_worker

from buhgalterbot.worker.settings import WorkerSettings


def main() -> None:
    run_worker(WorkerSettings)  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
