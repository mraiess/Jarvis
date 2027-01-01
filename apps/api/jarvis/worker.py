import time

from jarvis.core import tick
from jarvis.db import migrate


def main() -> None:
    migrate()
    while True:
        if not tick():
            time.sleep(1)


if __name__ == "__main__":
    main()
