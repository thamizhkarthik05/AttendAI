"""Desktop application entry point for AttendAI Version 2."""

import logging

from gui.app import AttendAIApp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)


def main() -> None:
    app = AttendAIApp()
    app.mainloop()


if __name__ == "__main__":
    main()
