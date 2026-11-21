"""Which cameras the computer offers, by number and name, and why one will not open.

OpenCV numbers cameras but cannot name them. On macOS its numbers are the
AVFoundation video and muxed devices sorted by their unique ID, so the same list
read through AVFoundation (pyobjc) gives each number its name. Elsewhere the
numbers are only probed.
"""
import subprocess
import sys

MAC = sys.platform == "darwin"


def _mac_old_list():
    """The devices OpenCV numbers, in its order: the old AVFoundation call, sorted by ID.
    On newer macOS this call leaves out external USB cameras such as the RealSense."""
    from AVFoundation import AVCaptureDevice, AVMediaTypeVideo, AVMediaTypeMuxed
    devs = list(AVCaptureDevice.devicesWithMediaType_(AVMediaTypeVideo) or []) + \
        list(AVCaptureDevice.devicesWithMediaType_(AVMediaTypeMuxed) or [])
    return sorted(devs, key=lambda d: str(d.uniqueID()))


def mac_devices():
    """Every camera macOS offers, external ones included, sorted by ID. None when
    AVFoundation cannot be read (no pyobjc)."""
    try:
        import AVFoundation as AVF
    except Exception:
        return None
    found = {}
    try:
        kinds = [AVF.AVCaptureDeviceTypeBuiltInWideAngleCamera]
        for k in ("AVCaptureDeviceTypeExternal", "AVCaptureDeviceTypeExternalUnknown"):
            if hasattr(AVF, k):
                kinds.append(getattr(AVF, k))
                break
        session = AVF.AVCaptureDeviceDiscoverySession.discoverySessionWithDeviceTypes_mediaType_position_(
            kinds, AVF.AVMediaTypeVideo, AVF.AVCaptureDevicePositionUnspecified)
        for d in session.devices() or []:
            found[str(d.uniqueID())] = d
    except Exception:
        pass
    try:
        for d in _mac_old_list():
            found.setdefault(str(d.uniqueID()), d)
    except Exception:
        pass
    return [found[k] for k in sorted(found)]


def mac_cameras():
    """[(number, name, model)]: the numbers --camera takes on a Mac, or None."""
    devs = mac_devices()
    if devs is None:
        return None
    return [(i, str(d.localizedName()), str(d.modelID())) for i, d in enumerate(devs)]


def open_mac(number, cv2):
    """A capture for camera `number` of mac_cameras(): OpenCV when OpenCV can reach the
    device, else our own AVFoundation capture (external cameras on newer macOS)."""
    import os
    dev = mac_devices()[number]
    if os.environ.get("RBG_CAPTURE") != "avfoundation":
        try:
            ids = [str(d.uniqueID()) for d in _mac_old_list()]
        except Exception:
            ids = []
        if str(dev.uniqueID()) in ids:
            return cv2.VideoCapture(ids.index(str(dev.uniqueID())))
    return AVFCapture(dev)


_DELEGATE = None


def _delegate_class():
    global _DELEGATE
    if _DELEGATE is None:
        import objc
        from Foundation import NSObject

        class RBGFrameDelegate(NSObject, protocols=[objc.protocolNamed(
                "AVCaptureVideoDataOutputSampleBufferDelegate")]):
            def captureOutput_didOutputSampleBuffer_fromConnection_(self, output, sbuf, conn):
                owner = getattr(self, "owner", None)
                if owner is not None:
                    owner._frame(sbuf)

        _DELEGATE = RBGFrameDelegate
    return _DELEGATE


class AVFCapture:
    """Just enough of cv2.VideoCapture (isOpened, read, get, set, release) over an
    AVFoundation capture session, for cameras OpenCV cannot see."""

    def __init__(self, device, width=1280, height=720):
        import threading
        import numpy as np
        import AVFoundation as AVF
        import Quartz
        import dispatch
        self.np, self.Q = np, Quartz
        self._cond = threading.Condition()
        self._img, self._new, self._size = None, False, (0, 0)
        self.session = None
        try:
            from CoreMedia import CMSampleBufferGetImageBuffer
            self._get_buffer = CMSampleBufferGetImageBuffer
            if mac_permission() == "not asked yet":
                done = threading.Event()
                AVF.AVCaptureDevice.requestAccessForMediaType_completionHandler_(
                    AVF.AVMediaTypeVideo, lambda granted: done.set())
                done.wait(60)
            inp, err = AVF.AVCaptureDeviceInput.deviceInputWithDevice_error_(device, None)
            if inp is None:
                self.error = str(err)
                return
            session = AVF.AVCaptureSession.alloc().init()
            preset = AVF.AVCaptureSessionPreset1280x720
            if session.canSetSessionPreset_(preset):
                session.setSessionPreset_(preset)
            if not session.canAddInput_(inp):
                self.error = "the camera would not join a capture session"
                return
            session.addInput_(inp)
            out = AVF.AVCaptureVideoDataOutput.alloc().init()
            out.setVideoSettings_({Quartz.kCVPixelBufferPixelFormatTypeKey: Quartz.kCVPixelFormatType_32BGRA})
            out.setAlwaysDiscardsLateVideoFrames_(True)
            self._delegate = _delegate_class().alloc().init()
            self._delegate.owner = self
            self._queue = dispatch.dispatch_queue_create(b"rbg.camera", None)
            out.setSampleBufferDelegate_queue_(self._delegate, self._queue)
            if not session.canAddOutput_(out):
                self.error = "the capture session refused a picture output"
                return
            session.addOutput_(out)
            session.startRunning()
            self.session, self._out = session, out
            self.error = None
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def _frame(self, sbuf):
        Q, np = self.Q, self.np
        pb = self._get_buffer(sbuf)
        if pb is None:
            return
        Q.CVPixelBufferLockBaseAddress(pb, 1)            # read only
        try:
            w, h = Q.CVPixelBufferGetWidth(pb), Q.CVPixelBufferGetHeight(pb)
            row = Q.CVPixelBufferGetBytesPerRow(pb)
            raw = Q.CVPixelBufferGetBaseAddress(pb).as_buffer(row * h)
            img = np.frombuffer(raw, np.uint8).reshape(h, row)[:, :w * 4].reshape(h, w, 4)[:, :, :3].copy()
        finally:
            Q.CVPixelBufferUnlockBaseAddress(pb, 1)
        with self._cond:
            self._img, self._new, self._size = img, True, (w, h)
            self._cond.notify_all()

    def isOpened(self):
        return self.session is not None

    def read(self):
        with self._cond:
            if not self._new:
                self._cond.wait(1.0)
            if not self._new:
                return False, None
            self._new = False
            return True, self._img

    def get(self, prop):
        import cv2
        if prop == cv2.CAP_PROP_FRAME_WIDTH:
            return self._size[0]
        if prop == cv2.CAP_PROP_FRAME_HEIGHT:
            return self._size[1]
        return 0

    def set(self, *a):
        return False

    def release(self):
        if self.session is not None:
            try:
                self.session.stopRunning()
            except Exception:
                pass
            self.session = None


def mac_permission():
    """'allowed', 'denied', 'not asked yet', 'restricted', or None if unknown."""
    try:
        from AVFoundation import AVCaptureDevice, AVMediaTypeVideo
        st = int(AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeVideo))
    except Exception:
        return None
    return {0: "not asked yet", 1: "restricted", 2: "denied", 3: "allowed"}.get(st)


def realsense_on_usb():
    """The RealSense's name if macOS sees it on USB (whether or not it offers it as a
    camera), '' if not, None if this cannot be checked."""
    if not MAC:
        return None
    try:
        out = subprocess.run(["system_profiler", "SPUSBHostDataType", "SPUSBDataType"],
                             capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return None
    for line in out.splitlines():
        if "RealSense" in line:
            return line.strip().rstrip(":")
    return ""


def probe(cv2, upto=6):
    """[(number, 'WxH')] for the numbers OpenCV can open (any system)."""
    found = []
    for i in range(upto):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            found.append((i, f"{int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x"
                             f"{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}"))
        cap.release()
    return found


def resolve(choice, cams):
    """--camera as given (a number, or part of a name) to a number. Raises ValueError."""
    s = str(choice).strip()
    if s.lstrip("-").isdigit():
        return int(s)
    if cams is None:
        raise ValueError(f"cameras can only be picked by name on macOS with the camera extras "
                         f"installed (uv sync --extra camera); use a number, see --list-cameras")
    hits = [c for c in cams if s.lower() in c[1].lower()]
    if len(hits) == 1:
        return hits[0][0]
    names = ", ".join(f"{n} {name}" for n, name, _ in cams) or "none"
    if not hits:
        raise ValueError(f"no camera called {s!r}. Cameras: {names}")
    raise ValueError(f"{s!r} fits more than one camera ({names}); give more of the name or the number")


REALSENSE_NOT_A_CAMERA = (
    "The RealSense is plugged in, but macOS does not offer it as a camera, so it cannot be\n"
    "  used as a webcam. Unplug it and plug it straight into the Mac (no hub), with a USB 3\n"
    "  cable; quit anything that used it (a crashed run with --input realsense can hold it),\n"
    "  then run --list-cameras again.")


def report(cv2=None):
    """--list-cameras: print what there is and return 0."""
    print("Cameras (pick one with --camera NUMBER or --camera \"part of the name\"):")
    cams = mac_cameras() if MAC else None
    if cams is not None:
        for n, name, model in cams:
            print(f"  {n}  {name}" + (f"   ({model})" if model and model != name else ""))
        if not cams:
            print("  none")
    elif cv2 is not None:
        for n, size in probe(cv2):
            print(f"  {n}  (a camera, {size})")
        if MAC:
            print("  (names need the camera extras: uv sync --extra camera)")
    else:
        print("  cannot list: OpenCV is missing (uv sync --extra camera)")
    if MAC:
        perm = mac_permission()
        if perm:
            print(f"Camera permission for this terminal: {perm}")
        rs = realsense_on_usb()
        if rs is not None:
            print(f"RealSense on USB: {rs or 'not found'}")
            if rs and cams is not None and not any("realsense" in c[1].lower() for c in cams):
                print("  " + REALSENSE_NOT_A_CAMERA)
    return 0


def why_not(number, cams, perm):
    """The message for a camera number that did not open."""
    if cams is not None and number >= len(cams):
        names = "\n".join(f"    {n}  {name}" for n, name, _ in cams) or "    none"
        msg = f"there is no camera {number}. Cameras macOS offers:\n{names}"
        rs = realsense_on_usb()
        if rs and not any("realsense" in c[1].lower() for c in cams):
            msg += "\n  " + REALSENSE_NOT_A_CAMERA
        return msg
    name = f" ({cams[number][1]})" if cams is not None and 0 <= number < len(cams) else ""
    if perm in ("denied", "restricted"):
        return (f"cannot open camera {number}{name}: macOS has not allowed this terminal to use the camera.\n"
                "  Open System Settings > Privacy & Security > Camera and switch on your terminal app\n"
                "  (Terminal, iTerm, or the editor you run this from), then quit that app fully,\n"
                "  reopen it and run the command again.")
    if perm == "not asked yet":
        return (f"cannot open camera {number}{name}: macOS did not show its camera question.\n"
                "  Run the command from Terminal itself (not from an editor's run button), or switch\n"
                "  the app on in System Settings > Privacy & Security > Camera.")
    return (f"camera {number}{name} opened but gave no pictures. Another app may be using it\n"
            "  (close video calls, Photo Booth, OBS), or try another: --list-cameras")
