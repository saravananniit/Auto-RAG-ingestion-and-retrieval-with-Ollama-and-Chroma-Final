"""Auto trigger: watches data/ and runs the pipeline when files change."""
import time

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from auto_rag import config
from auto_rag.ingestion import pipeline

RETRY_SECONDS = 15


class Changes(FileSystemEventHandler):
    def __init__(self):
        self.due = time.time()  # run once at startup to catch changes made while stopped

    def on_any_event(self, event):
        # ignore "opened"/"closed" events, otherwise our own reads re-trigger us
        if event.event_type in {"created", "modified", "deleted", "moved"}:
            if not (event.is_directory and event.event_type == "modified"):
                self.due = time.time() + config.DEBOUNCE_SECONDS


def main():
    config.DATA_DIR.mkdir(exist_ok=True)
    changes = Changes()
    observer = Observer()
    observer.schedule(changes, str(config.DATA_DIR), recursive=True)
    observer.start()
    print(f"Watching {config.DATA_DIR}  (Ctrl+C to stop)")
    try:
        while True:
            if changes.due and time.time() >= changes.due:
                changes.due = None
                print(time.strftime("[%H:%M:%S] sync"))
                try:
                    failed = pipeline.sync()
                except Exception as exc:  # e.g. Chroma server not running
                    print(f"  ERROR     {exc}")
                    failed = 1
                if failed and not changes.due:
                    print(f"  will retry in {RETRY_SECONDS}s")
                    changes.due = time.time() + RETRY_SECONDS
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        observer.stop()
        observer.join()


if __name__ == "__main__":
    main()
