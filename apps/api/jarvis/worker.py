import time
from jarvis.db import migrate
from jarvis.core import tick

def main() -> None:
    migrate()
    while True:
        if not tick():
            time.sleep(1)

if __name__ == "__main__":
    main()
