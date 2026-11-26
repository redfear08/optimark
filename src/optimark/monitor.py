from .client import OptimarkClient


class Monitor:
    """Manage one Optimark monitoring lifecycle."""

    def __init__(self, client: OptimarkClient) -> None:
        self.client = client
        self._started = False
        self._finished = False

    def start(self) -> None:
        if self._started:
            raise RuntimeError("monitor has already started")
        if self._finished:
            raise RuntimeError("monitor has already finished")
        self._started = True

    def finish(self) -> None:
        if not self._started:
            raise RuntimeError("monitor has not started")
        if self._finished:
            raise RuntimeError("monitor has already finished")
        self._finished = True

    def __enter__(self) -> "Monitor":
        self.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        self.finish()
        return False