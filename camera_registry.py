import ipaddress
import threading

from camera_stream import CameraStream
from recorder import Recorder


class CameraRegistry:
    STREAM_URL = "http://{address}/stream"

    def __init__(self, detector, record_directory):
        self._detector = detector
        self._record_directory = record_directory
        self._addresses = {}
        self._streams = {}
        self._lock = threading.Lock()

    def names(self):
        with self._lock:
            return sorted(self._addresses)

    def add(self, name, address):
        if not (1 <= len(name) <= 20 and name.isalnum()):
            raise ValueError("이름은 글자와 숫자만 1~20자입니다.")

        address = address.removeprefix("http://").rstrip("/")
        if not self._valid_address(address):
            raise ValueError("192.168.0.23 같은 내부(사설) IP 만 등록합니다.")

        with self._lock:
            if self._addresses.get(name) != address:
                self._stop_stream(name)
            self._addresses[name] = address
        return address

    @staticmethod
    def _valid_address(address):
        host, _, port = address.partition("/")[0].partition(":")
        try:
            return ipaddress.ip_address(host).is_private and (
                not port or (port.isdigit() and int(port) <= 65535)
            )
        except ValueError:
            return False

    def remove(self, name):
        with self._lock:
            if name not in self._addresses:
                return False
            del self._addresses[name]
            self._stop_stream(name)
            return True

    def _stop_stream(self, name):
        stream = self._streams.pop(name, None)
        if stream is not None:
            stream.stop()

    def open_stream(self, name):
        with self._lock:
            return self._get_stream(name)

    def set_recording(self, name, enabled):
        with self._lock:
            stream = self._streams.get(name)
            if stream is not None and stream.alive:
                return stream.set_recording(enabled)
            if name not in self._addresses:
                return None
            self._get_stream(name, recording=enabled)
            return enabled

    def _get_stream(self, name, recording=False):
        address = self._addresses.get(name)
        if address is None:
            return None

        stream = self._streams.get(name)
        if stream is None or not stream.alive:
            url = "http://" + address if "/" in address else self.STREAM_URL.format(address=address)
            recorder = Recorder(self._record_directory, name)
            stream = CameraStream(name, url, self._detector, recorder)
            stream.set_recording(recording)
            stream.start()
            self._streams[name] = stream
        return stream

    def record_statuses(self):
        with self._lock:
            statuses = {}
            for name in self._addresses:
                stream = self._streams.get(name)
                if stream is None:
                    statuses[name] = {"recording": False, "file": ""}
                else:
                    statuses[name] = stream.record_status()
            return statuses
