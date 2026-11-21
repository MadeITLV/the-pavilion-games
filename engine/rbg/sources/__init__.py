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

    want_preview = False        # the app sets this while the debugging view is open

    def debug_info(self):
        """For the debugging view (F2). None, or a dict with any of: kind, stream,
        device, fps, error, image and depth as (RGB bytes, (w, h)), and dets as
        [(track id, {joint: (x, y) as 0..1 of the picture})]."""
        return None

    def close(self):
        pass
