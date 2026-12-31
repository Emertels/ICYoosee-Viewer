"""
Camera Manager for ICSee / Xiongmai & ONVIF cameras (v2.2.0).
Uses a zero-dependency persistent Keep-Alive raw SOAP HTTP client (FastOnvifClient, ~90ms PTZ)
plus native Sofia NetSDK TCP client (port 34567) for Human Tracking, Floodlights, and PTZ fallback.
Eliminates onvif-zeep / WSDL parsing overhead for instant startup and discovery.
"""

import base64
import concurrent.futures
import hashlib
import http.client
import json
import os
import queue
import re
import socket
import struct
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape


def _sofia_md5_hash(password: str) -> str:
    """Computes Xiongmai DVRIP/Sofia 8-char compressed MD5 password hash."""
    md5 = hashlib.md5(password.encode("utf-8")).digest()
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    return "".join(chars[(md5[i] + md5[i + 1]) % 62] for i in range(0, 16, 2))


def _build_ws_security_header(user: str, password: str) -> str:
    if not password:
        return ""
    nonce = os.urandom(16)
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = base64.b64encode(
        hashlib.sha1(nonce + created.encode("utf-8") + password.encode("utf-8")).digest()
    ).decode("ascii")
    nonce_b64 = base64.b64encode(nonce).decode("ascii")
    return (
        '<wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd" '
        'xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">'
        "<wsse:UsernameToken>"
        f"<wsse:Username>{xml_escape(user)}</wsse:Username>"
        '<wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">'
        f"{digest}</wsse:Password>"
        '<wsse:Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">'
        f"{nonce_b64}</wsse:Nonce>"
        f"<wsu:Created>{created}</wsu:Created>"
        "</wsse:UsernameToken>"
        "</wsse:Security>"
    )


def _extract_xml_tag(xml_text: str, tag: str) -> str:
    m = re.search(rf"<(?:\w+:)?{tag}[^>]*>(.*?)</(?:\w+:)?{tag}>", xml_text, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else ""


class FastOnvifClient:
    """
    Lightweight persistent HTTP/1.1 SOAP client with TCP_NODELAY and WS-Security Digest.
    Replaces heavy onvif-zeep WSDL parsing: 0ms import, ~90ms PTZ roundtrip on ICSee.
    """

    def __init__(self, ip: str, port: int = 8899, user: str = "admin", password: str = "", use_auth: bool = True):
        self.ip = ip
        self.port = int(port)
        self.user = user
        self.password = password
        self.use_auth = use_auth
        self._conn: Optional[http.client.HTTPConnection] = None
        self._lock = threading.Lock()

    def update(self, ip: str, port: int, user: str, password: str, use_auth: bool = True):
        with self._lock:
            self.ip = ip
            self.port = int(port)
            self.user = user
            self.password = password
            self.use_auth = use_auth
            self._close_locked()

    def _close_locked(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def close(self):
        with self._lock:
            self._close_locked()

    def _post(self, path: str, body_xml: str, action: str = "", timeout: float = 1.2, retries: int = 2) -> Optional[str]:
        header_xml = _build_ws_security_header(self.user, self.password) if (self.use_auth and self.password) else ""
        envelope = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope" '
            'xmlns:tds="http://www.onvif.org/ver10/device/wsdl" '
            'xmlns:trt="http://www.onvif.org/ver10/media/wsdl" '
            'xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl" '
            'xmlns:tt="http://www.onvif.org/ver10/schema">'
            f"<soap:Header>{header_xml}</soap:Header>"
            f"<soap:Body>{body_xml}</soap:Body>"
            "</soap:Envelope>"
        ).encode("utf-8")

        ctype = f'application/soap+xml; charset=utf-8; action="{action}"' if action else "application/soap+xml; charset=utf-8"
        headers = {
            "Content-Type": ctype,
            "Connection": "keep-alive",
        }

        with self._lock:
            for _ in range(retries):
                try:
                    if self._conn is None:
                        conn = http.client.HTTPConnection(self.ip, self.port, timeout=timeout)
                        conn.connect()
                        if conn.sock is not None:
                            try:
                                conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                            except OSError:
                                pass
                        self._conn = conn
                    elif self._conn.sock is not None:
                        self._conn.sock.settimeout(timeout)

                    self._conn.request("POST", path, body=envelope, headers=headers)
                    resp = self._conn.getresponse()
                    data = resp.read().decode("utf-8", errors="ignore")
                    if 200 <= resp.status < 300:
                        return data
                    if resp.status == 401:
                        self._close_locked()
                        return None
                    self._close_locked()
                    return None
                except Exception:
                    self._close_locked()
            return None

    def get_device_info(self, timeout: float = 1.2) -> Optional[Dict[str, str]]:
        resp = self._post(
            "/onvif/device_service",
            "<tds:GetDeviceInformation/>",
            action="http://www.onvif.org/ver10/device/wsdl/GetDeviceInformation",
            timeout=timeout,
            retries=1,
        )
        if not resp:
            return None
        return {
            "Manufacturer": _extract_xml_tag(resp, "Manufacturer") or "ICSee/Xiongmai",
            "Model": _extract_xml_tag(resp, "Model") or "XM-Cam",
            "Firmware": _extract_xml_tag(resp, "FirmwareVersion"),
            "Serial": _extract_xml_tag(resp, "SerialNumber"),
        }

    def get_profiles(self, timeout: float = 1.5) -> List[Dict]:
        resp = self._post(
            "/onvif/media_service",
            "<trt:GetProfiles/>",
            action="http://www.onvif.org/ver10/media/wsdl/GetProfiles",
            timeout=timeout,
            retries=2,
        )
        if not resp:
            return []
        profiles = []
        for m in re.finditer(r'<(?:\w+:)?Profiles[^>]*token="([^"]+)"[^>]*>(.*?)</(?:\w+:)?Profiles>', resp, re.DOTALL | re.IGNORECASE):
            token = m.group(1)
            inner = m.group(2)
            name = _extract_xml_tag(inner, "Name") or f"Profile_{token}"
            is_sub = ("sub" in name.lower()) or (token == "001")
            profiles.append({"token": token, "name": name, "is_sub": is_sub})
        return profiles

    def ptz_move(self, token: str, vx: float, vy: float, timeout_s: Optional[float] = None) -> bool:
        t_tag = f"<tptz:Timeout>PT{timeout_s:.1f}S</tptz:Timeout>" if timeout_s else ""
        body = (
            "<tptz:ContinuousMove>"
            f"<tptz:ProfileToken>{xml_escape(token)}</tptz:ProfileToken>"
            f'<tptz:Velocity><tt:PanTilt x="{vx:.2f}" y="{vy:.2f}"/></tptz:Velocity>'
            f"{t_tag}"
            "</tptz:ContinuousMove>"
        )
        return self._post(
            "/onvif/ptz_service",
            body,
            action="http://www.onvif.org/ver20/ptz/wsdl/ContinuousMove",
            timeout=1.1,
            retries=2,
        ) is not None

    def ptz_stop(self, token: str) -> bool:
        body = (
            "<tptz:Stop>"
            f"<tptz:ProfileToken>{xml_escape(token)}</tptz:ProfileToken>"
            "<tptz:PanTilt>true</tptz:PanTilt>"
            "<tptz:Zoom>true</tptz:Zoom>"
            "</tptz:Stop>"
        )
        return self._post(
            "/onvif/ptz_service",
            body,
            action="http://www.onvif.org/ver20/ptz/wsdl/Stop",
            timeout=1.1,
            retries=2,
        ) is not None

    def system_reboot(self) -> bool:
        return self._post(
            "/onvif/device_service",
            "<tds:SystemReboot/>",
            action="http://www.onvif.org/ver10/device/wsdl/SystemReboot",
            timeout=2.0,
            retries=1,
        ) is not None


class SofiaClient:
    """
    Native client for Xiongmai / Sofia NetSDK protocol over TCP port 34567.
    Provides Humanoid Auto-Tracking, Floodlight LEDs, Reboot fallback, and PTZ fallback.
    Supports both NONE and MD5 (sofia_hash) authentication.
    """

    def __init__(self, ip: str, port: int = 34567, user: str = "admin", password: str = ""):
        self.ip = ip
        self.port = port
        self.user = user
        self.password = password
        self.sock: Optional[socket.socket] = None
        self.session_id: int = 0
        self.seq: int = 0
        self._lock = threading.Lock()

    def update_credentials(self, ip: str, port: int, user: str, password: str):
        with self._lock:
            self.ip = ip
            self.port = port
            self.user = user
            self.password = password
            self._close_socket()

    def _close_socket(self):
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
        self.session_id = 0

    def connect(self) -> bool:
        with self._lock:
            return self._raw_connect()

    def _raw_connect(self) -> bool:
        self._close_socket()
        attempts = [("NONE", self.password)]
        if self.password:
            attempts.append(("MD5", _sofia_md5_hash(self.password)))

        for enc_type, pwd_val in attempts:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                s.settimeout(1.5)
                s.connect((self.ip, self.port))
                payload = {
                    "EncryptType": enc_type,
                    "LoginType": "DVRIP-Web",
                    "PassWord": pwd_val,
                    "UserName": self.user,
                }
                d = (json.dumps(payload) + "\n").encode("utf-8")
                h = struct.pack("<4sIIBBHI", b"\xff\x00\x00\x00", 0, 0, 0, 0, 1000, len(d))
                s.sendall(h + d)
                rh = self._recv_exact(s, 20)
                if len(rh) < 20:
                    s.close()
                    continue
                _, _, _, _, _, _, dlen = struct.unpack("<4sIIBBHI", rh)
                if dlen <= 0 or dlen > 65536:
                    s.close()
                    continue
                rdata = self._recv_exact(s, dlen)
                body = rdata.decode("utf-8", errors="ignore").strip().split("\n")[0].strip()
                res = json.loads(body)
                if res.get("Ret") == 100:
                    self.session_id = int(res["SessionID"], 16)
                    self.sock = s
                    self.seq = 0
                    return True
                s.close()
            except Exception:
                continue
        return False

    @staticmethod
    def _recv_exact(s: socket.socket, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = s.recv(n - len(buf))
            if not chunk:
                break
            buf.extend(chunk)
        return bytes(buf)

    def send_cmd(self, mid: int, payload: dict, retries: int = 2) -> dict:
        with self._lock:
            for _ in range(retries):
                if not self.sock:
                    if not self._raw_connect():
                        continue
                try:
                    self.seq += 1
                    payload["SessionID"] = hex(self.session_id)
                    d = (json.dumps(payload) + "\n").encode("utf-8")
                    h = struct.pack("<4sIIBBHI", b"\xff\x00\x00\x00", self.session_id, self.seq, 0, 0, mid, len(d))
                    self.sock.sendall(h + d)
                    rh = self._recv_exact(self.sock, 20)
                    if len(rh) < 20:
                        self._close_socket()
                        continue
                    _, _, _, _, _, _, dlen = struct.unpack("<4sIIBBHI", rh)
                    if dlen <= 0 or dlen > 131072:
                        self._close_socket()
                        continue
                    rdata = self._recv_exact(self.sock, dlen)
                    txt = rdata.decode("utf-8", errors="ignore").strip().split("\n")[0].strip()
                    res = json.loads(txt)
                    if res:
                        return res
                except Exception:
                    self._close_socket()
            return {}

    def ptz_move(self, cmd_name: str, step: int = 4) -> bool:
        req = {
            "Name": "OPPTZControl",
            "OPPTZControl": {
                "Command": cmd_name,
                "Parameter": {
                    "Channel": 0,
                    "MenuOpts": 0,
                    "POINT": [0, 0],
                    "Pattern": "None",
                    "Preset": 0,
                    "Step": max(0, min(8, step)),
                    "Tour": 0,
                },
            },
        }
        res = self.send_cmd(1436, req)
        return res.get("Ret") in (100, 102)

    def ptz_stop(self) -> bool:
        return self.ptz_move("PTZStop", 0)

    def set_auto_tracking(self, enable: bool) -> bool:
        ok1 = False
        track_req = {
            "Name": "Detect.DetectTrack",
            "Detect.DetectTrack": {
                "Enable": 1 if enable else 0,
                "ReturnTime": 5,
                "Sensitivity": 1,
            },
        }
        res1 = self.send_cmd(1040, track_req)
        if res1.get("Ret") == 100:
            ok1 = True

        cur_human = self.send_cmd(1042, {"Name": "Detect.HumanDetection"})
        if cur_human.get("Ret") == 100 and "Detect.HumanDetection" in cur_human:
            h_cfg = cur_human["Detect.HumanDetection"]
            if isinstance(h_cfg, list) and len(h_cfg) > 0:
                h_cfg[0]["Enable"] = bool(enable)
                h_cfg[0]["ShowTrack"] = bool(enable)
                self.send_cmd(1040, {"Name": "Detect.HumanDetection", "Detect.HumanDetection": h_cfg})
        return ok1

    def get_auto_tracking(self) -> bool:
        res = self.send_cmd(1042, {"Name": "Detect.DetectTrack"})
        if res.get("Ret") == 100 and "Detect.DetectTrack" in res:
            en = res["Detect.DetectTrack"].get("Enable", 0)
            return bool(en == 1 or en is True)
        return False


def test_rtsp_auth(ip: str, port: int = 554, user: str = "admin", password: str = "", stream_path: str = "stream0") -> tuple[str, str]:
    """
    Fast RTSP DESCRIBE Digest auth check without opening a media decoder.
    Returns (status, message) where status is 'ok', 'unauthorized', or 'unreachable'.
    """
    url = f"rtsp://{ip}:{port}/{stream_path.lstrip('/')}"
    for _ in range(2):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.settimeout(1.6)
            s.connect((ip, port))

            def tx(msg: str) -> str:
                s.sendall(msg.encode("ascii"))
                chunks = bytearray()
                while b"\r\n\r\n" not in chunks and len(chunks) < 8192:
                    c = s.recv(2048)
                    if not c:
                        break
                    chunks.extend(c)
                return chunks.decode("ascii", errors="ignore")

            r1 = tx(f"DESCRIBE {url} RTSP/1.0\r\nCSeq: 1\r\nUser-Agent: ICYooseeViewer/2.2\r\nAccept: application/sdp\r\n\r\n")
            first1 = r1.splitlines()[0] if r1 else ""
            if "200" in first1:
                s.close()
                return "ok", "200 OK"
            if "401" in first1:
                if not user:
                    s.close()
                    return "unauthorized", "401 Unauthorized"
                m_realm = re.search(r'realm="([^"]+)"', r1)
                m_nonce = re.search(r'nonce="([^"]+)"', r1)
                if m_realm and m_nonce:
                    realm, nonce = m_realm.group(1), m_nonce.group(1)
                    ha1 = hashlib.md5(f"{user}:{realm}:{password}".encode("utf-8")).hexdigest()
                    ha2 = hashlib.md5(f"DESCRIBE:{url}".encode("utf-8")).hexdigest()
                    resp = hashlib.md5(f"{ha1}:{nonce}:{ha2}".encode("utf-8")).hexdigest()
                    auth = f'Digest username="{user}", realm="{realm}", nonce="{nonce}", uri="{url}", response="{resp}"'
                    r2 = tx(
                        f"DESCRIBE {url} RTSP/1.0\r\nCSeq: 2\r\nAuthorization: {auth}\r\n"
                        f"User-Agent: ICYooseeViewer/2.2\r\nAccept: application/sdp\r\n\r\n"
                    )
                    first2 = r2.splitlines()[0] if r2 else ""
                    s.close()
                    if "200" in first2:
                        return "ok", "200 OK"
                    if "401" in first2:
                        return "unauthorized", "401 Unauthorized"
                    return "ok", first2
            s.close()
            return "ok", first1 or "RTSP Open"
        except Exception:
            continue
    return "unreachable", f"{ip}:{port}"


class CameraManager:
    def __init__(self):
        self.ip: str = "192.168.1.10"
        self.port: int = 8899
        self.user: str = "admin"
        self.password: str = ""

        self.profiles: List[Dict] = []
        self.main_profile_token: str = "000"
        self.sub_profile_token: str = "001"
        self.current_profile_token: str = "001"
        self.rtsp_urls: Dict[str, str] = {}
        self.device_info: Dict[str, str] = {}

        # PTZ Inversion settings (default invert_x=True because ICSee pan axis is inverted)
        self.invert_x = True
        self.invert_y = False

        self._is_moving = False
        self._step_gen = 0
        self._ptz_lock = threading.Lock()
        self._ptz_queue: queue.Queue = queue.Queue()
        self._ptz_worker_started = False

        # Primary ultra-fast persistent SOAP ONVIF client (~90ms PTZ, zero WSDL overhead)
        self.onvif_client = FastOnvifClient(self.ip, self.port, self.user, self.password)

        # Sofia NetSDK client (port 34567) for Human Tracking, Floodlights & PTZ fallback
        self.sofia = SofiaClient(self.ip, 34567, self.user, self.password)
        self.sofia_available = False

    @staticmethod
    def get_local_subnets() -> List[str]:
        prefixes = []
        try:
            hostname = socket.gethostname()
            for ip in socket.gethostbyname_ex(hostname)[2]:
                if ip.startswith("127.") or ip.startswith("172.") or ip.startswith("169.254."):
                    continue
                parts = ip.split(".")
                if len(parts) == 4:
                    prefix = f"{parts[0]}.{parts[1]}.{parts[2]}."
                    if prefix not in prefixes:
                        prefixes.append(prefix)
        except Exception:
            pass
        if not prefixes:
            prefixes.append("192.168.1.")
        return prefixes

    @staticmethod
    def discover_cameras(timeout: float = 1.4) -> List[Dict]:
        found_map: Dict[str, Dict] = {}

        probe_msg = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<Envelope xmlns:dn="http://www.onvif.org/ver10/network/wsdl" xmlns="http://www.w3.org/2003/05/soap-envelope">'
            "<Header>"
            f'<wsa:MessageID xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing">uuid:{uuid.uuid4()}</wsa:MessageID>'
            '<wsa:To xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing">urn:schemas-xmlsoap-org:ws:2005:04:discovery</wsa:To>'
            '<wsa:Action xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</wsa:Action>'
            "</Header>"
            "<Body>"
            '<Probe xmlns="http://schemas.xmlsoap.org/ws/2005/04/discovery">'
            "<Types>dn:NetworkVideoTransmitter</Types>"
            "</Probe>"
            "</Body>"
            "</Envelope>"
        ).encode("utf-8")

        def _ws_discovery():
            for subnet in CameraManager.get_local_subnets():
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                    s.settimeout(min(timeout, 0.8))
                    s.sendto(probe_msg, ("239.255.255.250", 3702))
                    s.sendto(probe_msg, ("255.255.255.255", 3702))
                    s.sendto(probe_msg, (f"{subnet}255", 3702))
                    start_t = time.time()
                    while time.time() - start_t < timeout:
                        try:
                            data, addr = s.recvfrom(65535)
                            ip = addr[0]
                            xml_text = data.decode("utf-8", errors="ignore")
                            port_match = re.search(r"http://[^/:\s]+:(\d+)/", xml_text, re.IGNORECASE)
                            det_port = int(port_match.group(1)) if port_match else 8899
                            cam_type = "Yoosee" if det_port == 5000 else "ICSee"
                            if ip not in found_map:
                                found_map[ip] = {
                                    "ip": ip,
                                    "port": det_port,
                                    "name": f"{cam_type} ({ip})",
                                    "type": cam_type.lower(),
                                    "source": "ONVIF WS-Discovery",
                                }
                        except socket.timeout:
                            break
                        except Exception:
                            break
                    s.close()
                except Exception:
                    pass

        def _check_host(candidate_ip: str):
            for test_port, cam_type in ((8899, "ICSee"), (5000, "Yoosee"), (34567, "ICSee")):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.18)
                try:
                    if s.connect_ex((candidate_ip, test_port)) == 0:
                        s.close()
                        eff_port = 8899 if test_port == 34567 else test_port
                        return candidate_ip, eff_port, cam_type
                except Exception:
                    pass
                s.close()
            return None, None, None

        # Run WS-Discovery and subnet TCP scan concurrently (~1.5s total)
        ws_thread = threading.Thread(target=_ws_discovery, daemon=True)
        ws_thread.start()

        for subnet in CameraManager.get_local_subnets():
            with concurrent.futures.ThreadPoolExecutor(max_workers=80) as executor:
                futures = [executor.submit(_check_host, f"{subnet}{i}") for i in range(1, 255)]
                for f in concurrent.futures.as_completed(futures):
                    cand_ip, cand_port, cam_type = f.result()
                    if cand_ip and cand_ip not in found_map:
                        found_map[cand_ip] = {
                            "ip": cand_ip,
                            "port": cand_port,
                            "name": f"{cam_type} ({cand_ip})",
                            "type": cam_type.lower(),
                            "source": "IP Scan",
                        }

        ws_thread.join(timeout=0.5)

        result = list(found_map.values())

        # Parallel lightweight SOAP model lookup (zero zeep!)
        def _enrich(cam: Dict):
            if cam.get("type") == "yoosee" or cam.get("port") == 5000:
                cam["name"] = f"Yoosee ({cam['ip']})"
                cam["type"] = "yoosee"
                return
            client = FastOnvifClient(cam["ip"], cam["port"], use_auth=False)
            info = client.get_device_info(timeout=0.7)
            client.close()
            if info and info.get("Model"):
                cam["model"] = info["Model"]
                cam["serial"] = info.get("Serial", "")
                cam["name"] = f"ICSee {info['Model']} ({cam['ip']})"

        if result:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(result))) as ex:
                list(ex.map(_enrich, result))

        result.sort(key=lambda c: (0 if c.get("type") == "icsee" else 1, c["ip"]))
        return result

    def configure_credentials(self, ip: str, port: int = 8899, user: str = "admin", password: str = ""):
        """Updates credentials immediately without blocking on network I/O."""
        self.ip = ip.strip()
        self.port = int(port)
        self.user = user.strip()
        self.password = password.strip()
        self.onvif_client.update(self.ip, self.port, self.user, self.password, use_auth=True)
        self.sofia.update_credentials(self.ip, 34567, self.user, self.password)

    def connect(self, ip: str, port: int = 8899, user: str = "admin", password: str = "") -> bool:
        """Connects via FastOnvifClient (SOAP) and Sofia NetSDK in parallel for fast startup."""
        self.configure_credentials(ip, port, user, password)
        self.profiles.clear()
        self.rtsp_urls.clear()

        # Run Sofia connect & ONVIF device info/profiles in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f_sofia = ex.submit(self.sofia.connect)
            f_info = ex.submit(self.onvif_client.get_device_info, 1.5)
            f_profiles = None
            info = f_info.result()
            if info:
                f_profiles = ex.submit(self.onvif_client.get_profiles, 1.5)
            self.sofia_available = bool(f_sofia.result())
            onvif_profiles = f_profiles.result() if f_profiles else []

        if info:
            self.device_info = info
        else:
            self.device_info = {"Model": "ICSee IP Camera"}

        if onvif_profiles:
            for p in onvif_profiles:
                token = p["token"]
                is_sub = p["is_sub"]
                stream_idx = "1" if is_sub else "0"
                if self.user:
                    rtsp_uri = f"rtsp://{self.ip}:554/user={self.user}_password={self.password}_channel=0_stream={stream_idx}.sdp?real_stream"
                else:
                    rtsp_uri = f"rtsp://{self.ip}:554/onvif{'2' if is_sub else '1'}"
                self.profiles.append(p)
                self.rtsp_urls[token] = rtsp_uri
                if is_sub:
                    self.sub_profile_token = token
                else:
                    if not any(pr["token"] == self.main_profile_token and not pr["is_sub"] for pr in self.profiles[:-1]):
                        self.main_profile_token = token
        else:
            self.main_profile_token = "000"
            self.sub_profile_token = "001"

        return bool(info or self.sofia_available)

    def get_rtsp_url(self, profile_token: Optional[str] = None) -> str:
        token = profile_token or self.current_profile_token
        is_sub = (token == self.sub_profile_token) or (token == "001")
        stream_idx = "1" if is_sub else "0"
        if self.user:
            return f"rtsp://{self.ip}:554/user={self.user}_password={self.password}_channel=0_stream={stream_idx}.sdp?real_stream"
        return f"rtsp://{self.ip}:554/onvif{'2' if is_sub else '1'}"

    def get_token_for_quality(self, quality: str) -> str:
        if quality == "main":
            return self.main_profile_token or "000"
        return self.sub_profile_token or "001"

    def set_profile_by_token(self, token: str):
        self.current_profile_token = token

    def _ensure_ptz_worker(self):
        if self._ptz_worker_started:
            return
        self._ptz_worker_started = True

        def _loop():
            while True:
                action, token, vx, vy, sofia_cmd, sofia_step = self._ptz_queue.get()
                try:
                    with self._ptz_lock:
                        if action == "stop":
                            ok = self.onvif_client.ptz_stop(token)
                            if not ok and self.sofia_available:
                                self.sofia.ptz_stop()
                            self._is_moving = False
                        else:
                            ok = self.onvif_client.ptz_move(token, vx, vy)
                            if not ok:
                                if not self.sofia_available:
                                    self.sofia_available = self.sofia.connect()
                                if self.sofia_available:
                                    self.sofia.ptz_move(sofia_cmd, sofia_step)
                            self._is_moving = True
                except Exception as e:
                    print(f"[ICSee PTZ] {action} error: {e}")
                finally:
                    self._ptz_queue.task_done()

        threading.Thread(target=_loop, daemon=True).start()

    def _drain_ptz_queue(self):
        self._ensure_ptz_worker()
        while not self._ptz_queue.empty():
            try:
                self._ptz_queue.get_nowait()
                self._ptz_queue.task_done()
            except queue.Empty:
                break

    def _direction_to_sofia(self, eff_left: bool, eff_right: bool, eff_up: bool, eff_down: bool) -> str:
        if eff_up and eff_left:
            return "DirectionLeftUp"
        if eff_up and eff_right:
            return "DirectionRightUp"
        if eff_down and eff_left:
            return "DirectionLeftDown"
        if eff_down and eff_right:
            return "DirectionRightDown"
        if eff_up:
            return "DirectionUp"
        if eff_down:
            return "DirectionDown"
        if eff_left:
            return "DirectionLeft"
        if eff_right:
            return "DirectionRight"
        return "PTZStop"

    def ptz_move(self, direction: str, speed: float = 0.5) -> bool:
        """Rotates camera via coalesced persistent SOAP queue (~90ms) with Sofia fallback."""
        self._step_gen += 1
        d = direction.lower()
        want_left = "left" in d
        want_right = "right" in d
        want_up = "up" in d
        want_down = "down" in d

        eff_left = want_right if self.invert_x else want_left
        eff_right = want_left if self.invert_x else want_right
        eff_up = want_down if self.invert_y else want_up
        eff_down = want_up if self.invert_y else want_down

        vx = -speed if eff_left else (speed if eff_right else 0.0)
        vy = speed if eff_up else (-speed if eff_down else 0.0)
        token = self.current_profile_token or "000"
        sofia_cmd = self._direction_to_sofia(eff_left, eff_right, eff_up, eff_down)
        sofia_step = max(1, min(8, int(round(speed * 8))))

        self._drain_ptz_queue()
        self._ptz_queue.put(("move", token, vx, vy, sofia_cmd, sofia_step))
        return True

    def ptz_stop(self) -> bool:
        """Halts camera rotation immediately via coalesced Stop."""
        self._step_gen += 1
        token = self.current_profile_token or "000"
        self._drain_ptz_queue()
        self._ptz_queue.put(("stop", token, 0.0, 0.0, "PTZStop", 0))
        return True

    def ptz_step(self, direction: str, speed: float = 0.5, duration: float = 0.35):
        """Single short calibrated step; superseded cleanly if another move/step starts."""
        self.ptz_move(direction, speed)
        my_gen = self._step_gen

        def _stop_later():
            time.sleep(duration)
            if self._step_gen == my_gen:
                self.ptz_stop()

        threading.Thread(target=_stop_later, daemon=True).start()

    def set_auto_tracking(self, enable: bool) -> bool:
        if not self.sofia_available:
            self.sofia_available = self.sofia.connect()
        return self.sofia.set_auto_tracking(enable) if self.sofia_available else False

    def get_auto_tracking(self) -> bool:
        if not self.sofia_available:
            self.sofia_available = self.sofia.connect()
        return self.sofia.get_auto_tracking() if self.sofia_available else False

    def set_light_mode(self, mode: str) -> bool:
        is_light = mode == "light"
        is_auto = mode == "auto"
        ok = False
        if not self.sofia_available:
            self.sofia_available = self.sofia.connect()
        if not self.sofia_available:
            return False

        work_mode = "KeepOpen" if is_light else ("Auto" if is_auto else "Close")
        cfg = self.sofia.send_cmd(1042, {"Name": "Camera.WhiteLight"})
        if cfg.get("Ret") == 100 and "Camera.WhiteLight" in cfg:
            d = cfg["Camera.WhiteLight"].copy()
            d["WorkMode"] = work_mode
            if self.sofia.send_cmd(1040, {"Name": "Camera.WhiteLight", "Camera.WhiteLight": d}).get("Ret") == 100:
                ok = True

        ex = self.sofia.send_cmd(1042, {"Name": "Camera.ParamEx"})
        if ex.get("Ret") == 100 and "Camera.ParamEx" in ex:
            params = ex["Camera.ParamEx"]
            if isinstance(params, list) and params:
                new_params = [dict(p, OneKeyOpenWL=bool(is_light)) for p in params]
                if self.sofia.send_cmd(1040, {"Name": "Camera.ParamEx", "Camera.ParamEx": new_params}).get("Ret") == 100:
                    ok = True
        return ok

    def get_light_mode(self) -> str:
        if not self.sofia_available:
            self.sofia_available = self.sofia.connect()
        if not self.sofia_available:
            return "night"

        cfg = self.sofia.send_cmd(1042, {"Name": "Camera.WhiteLight"})
        if cfg.get("Ret") == 100 and "Camera.WhiteLight" in cfg:
            wm = cfg["Camera.WhiteLight"].get("WorkMode", "Close")
            if wm in ("KeepOpen", "Open"):
                return "light"
            if wm in ("Auto", "Intelligent"):
                return "auto"

        ex = self.sofia.send_cmd(1042, {"Name": "Camera.ParamEx"})
        if ex.get("Ret") == 100 and "Camera.ParamEx" in ex:
            params = ex["Camera.ParamEx"]
            if isinstance(params, list) and params and params[0].get("OneKeyOpenWL", False):
                return "light"
        return "night"

    def reboot_camera(self) -> bool:
        ok = self.onvif_client.system_reboot()
        if not ok:
            if not self.sofia_available:
                self.sofia_available = self.sofia.connect()
            if self.sofia_available:
                res = self.sofia.send_cmd(1450, {"Name": "OPMachine", "OPMachine": {"Action": "Reboot"}})
                ok = res.get("Ret") in (100, 102)
        return ok
