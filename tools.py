"""Tool jaringan NetBuddy. Semua tool read-only dan memvalidasi input."""
import platform
import re
import socket
import subprocess

IS_WINDOWS = platform.system() == "Windows"
HOST_RE = re.compile(r"^(?=.{1,253}$)([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def _valid_host(host: str) -> bool:
    return bool(host) and bool(HOST_RE.match(host))


def _run(cmd: list[str], timeout: int = 30) -> str:
    # list (bukan string) + tanpa shell=True, supaya tidak ada command injection
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr).strip()[-3000:] or "(tidak ada output)"
    except FileNotFoundError:
        return f"ERROR: perintah '{cmd[0]}' tidak tersedia di sistem ini."
    except subprocess.TimeoutExpired:
        return f"ERROR: perintah timeout setelah {timeout} detik."


def ping(host: str, count: int = 4) -> str:
    if not _valid_host(host):
        return "ERROR: host tidak valid."
    count = max(1, min(int(count), 10))
    flag = "-n" if IS_WINDOWS else "-c"
    return _run(["ping", flag, str(count), host], timeout=count * 5 + 5)


def traceroute(host: str, max_hops: int = 15) -> str:
    if not _valid_host(host):
        return "ERROR: host tidak valid."
    max_hops = max(1, min(int(max_hops), 20))
    if IS_WINDOWS:
        cmd = ["tracert", "-d", "-h", str(max_hops), host]
    else:
        cmd = ["traceroute", "-n", "-m", str(max_hops), host]
    return _run(cmd, timeout=90)


def dns_lookup(domain: str) -> str:
    if not _valid_host(domain):
        return "ERROR: domain tidak valid."
    try:
        infos = socket.getaddrinfo(domain, None)
        ips = sorted({i[4][0] for i in infos})
        return f"{domain} -> {', '.join(ips)}"
    except socket.gaierror as e:
        return f"DNS GAGAL untuk {domain}: {e}"


def port_check(host: str, port: int, timeout: float = 3.0) -> str:
    if not _valid_host(host):
        return "ERROR: host tidak valid."
    port = int(port)
    if not 1 <= port <= 65535:
        return "ERROR: port harus 1-65535."
    try:
        with socket.create_connection((host, port), timeout=min(float(timeout), 10)):
            return f"Port {port} di {host}: TERBUKA"
    except socket.timeout:
        return f"Port {port} di {host}: TIMEOUT (kemungkinan difilter firewall)"
    except ConnectionRefusedError:
        return f"Port {port} di {host}: DITOLAK (host aktif, tidak ada layanan di port itu)"
    except OSError as e:
        return f"Port {port} di {host}: GAGAL ({e})"


def get_network_info() -> str:
    cmd = ["ipconfig"] if IS_WINDOWS else ["ip", "-brief", "address"]
    out = [f"Hostname: {socket.gethostname()}", _run(cmd, timeout=10)]
    if not IS_WINDOWS:
        out.append(_run(["ip", "route", "show", "default"], timeout=10))
    return "\n".join(out)


# Skema untuk Claude tool use
TOOL_SCHEMAS = [
    {"name": "ping", "description": "Cek konektivitas dan latency ke host/IP. Gunakan untuk mengetahui apakah host bisa dijangkau dan seberapa cepat.",
     "input_schema": {"type": "object", "properties": {"host": {"type": "string"}, "count": {"type": "integer", "description": "Jumlah paket (1-10)"}}, "required": ["host"]}},
    {"name": "traceroute", "description": "Telusuri jalur hop ke host untuk mencari titik lambat atau putus.",
     "input_schema": {"type": "object", "properties": {"host": {"type": "string"}, "max_hops": {"type": "integer"}}, "required": ["host"]}},
    {"name": "dns_lookup", "description": "Resolusi nama domain menjadi IP untuk mendiagnosis masalah DNS.",
     "input_schema": {"type": "object", "properties": {"domain": {"type": "string"}}, "required": ["domain"]}},
    {"name": "port_check", "description": "Cek apakah satu port TCP di host terbuka (mis. 80, 443, 22).",
     "input_schema": {"type": "object", "properties": {"host": {"type": "string"}, "port": {"type": "integer"}}, "required": ["host", "port"]}},
    {"name": "get_network_info", "description": "Lihat konfigurasi jaringan mesin lokal: IP, gateway, interface.",
     "input_schema": {"type": "object", "properties": {}}},
]

TOOL_FUNCS = {"ping": ping, "traceroute": traceroute, "dns_lookup": dns_lookup,
              "port_check": port_check, "get_network_info": get_network_info}
