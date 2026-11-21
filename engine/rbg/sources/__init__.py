"""Input sources. Each gives BodiesFrames: every body in view, per camera frame."""


class Source:
    name = "source"

    def poll(self, now):
        """Frames that arrived since the last call, oldest first."""
        return []

    def handle_event(self, event):
        pass

    def set_mouse(self, x, y):
        """Mouse position in 320x180 screen units (keyboard stand-in only)."""

    def hint(self, lock_state):
        """The engine tells the source the lock state each tick (stand-in only)."""

    def close(self):
        pass
