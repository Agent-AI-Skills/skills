# -*- coding: utf-8 -*-
"""
interface-as-world · 打磨环截图工具（TCP-CDP 版，零第三方依赖）
用法:
  python shot.py <页面.html> [--width 1440] [--height 900] [--mobile] [--out 目录] [--full]
依赖: Windows 自带 Edge 或本机 Chrome。不需要 playwright、不需要 websocket 包。
原理: 无头浏览器 --remote-debugging-port=TCP → HTTP /json 发现 → 裸 WebSocket 握手
      → CDP: Emulation 设视口 → 导航等加载 → Runtime.evaluate 取 scrollHeight →
      Page.captureScreenshot 逐屏 clip（captureBeyondViewport，无需滚动）。
说明: 本机 Chrome/Edge 157+ 的 --screenshot 一次性旗标与 --remote-debugging-pipe
      均静默失效，TCP 端口是实测唯一可用通道。
"""
import argparse, base64, json, os, re, shutil, socket, struct, subprocess, sys, time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_browsers():
    found = [p for p in BROWSERS if Path(p).exists()]
    for name in ("msedge", "chrome"):
        w = shutil.which(name)
        if w and w not in found:
            found.append(w)
    return found


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class WS:
    """最小 WebSocket 客户端（RFC6455 子集）：文本帧收发、分片、ping/pong。"""

    def __init__(self, url, timeout=20):
        m = re.match(r"ws://([^:/]+):(\d+)(/.*)", url)
        self.host, self.port, self.path = m.group(1), int(m.group(2)), m.group(3)
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET {self.path} HTTP/1.1\r\nHost: {self.host}:{self.port}\r\n"
               "Upgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("WS 握手失败")
            resp += chunk
        if b" 101 " not in resp.split(b"\r\n", 1)[0]:
            raise ConnectionError("WS 握手被拒: " + resp[:120].decode("utf-8", "ignore"))
        self.buf = resp.split(b"\r\n\r\n", 1)[1]

    def _read_exact(self, n, deadline):
        while len(self.buf) < n:
            remain = deadline - time.time()
            if remain <= 0:
                raise TimeoutError("WS 读取超时")
            self.sock.settimeout(min(1.0, remain))
            try:
                chunk = self.sock.recv(65536)
            except (socket.timeout, TimeoutError):
                continue
            if not chunk:
                raise ConnectionError("WS 已关闭")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _recv_frame(self, deadline):
        b0, = struct.unpack("B", self._read_exact(1, deadline))
        b1, = struct.unpack("B", self._read_exact(1, deadline))
        op = b0 & 0x0F
        ln = b1 & 0x7F
        if ln == 126:
            ln, = struct.unpack(">H", self._read_exact(2, deadline))
        elif ln == 127:
            ln, = struct.unpack(">Q", self._read_exact(8, deadline))
        payload = self._read_exact(ln, deadline)
        return b0 & 0x80, op, payload

    def recv_message(self, deadline):
        """返回一条完整文本消息；处理分片与 ping。"""
        parts = []
        while True:
            fin, op, payload = self._recv_frame(deadline)
            if op == 9:  # ping → pong
                self._send(0x8A, b"")
                continue
            if op == 8:
                raise ConnectionError("WS close")
            if op in (1, 0):
                parts.append(payload)
                if fin:
                    return b"".join(parts).decode("utf-8")

    def _send(self, opcode, payload):
        header = bytes([0x80 | opcode])
        n = len(payload)
        mask = os.urandom(4)
        if n < 126:
            header += bytes([0x80 | n])
        elif n < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(header + mask + masked)

    def send_text(self, s):
        self._send(0x1, s.encode("utf-8"))


class CDP:
    def __init__(self, ws_url):
        self.ws = WS(ws_url)
        self._id = 0

    def send(self, method, params=None, timeout=30):
        self._id += 1
        mid = self._id
        self.ws.send_text(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while True:
            msg = json.loads(self.ws.recv_message(deadline))
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            # 其他事件/应答：丢弃（本工具不需要事件）


def wait_page_ready(cdp, settle=0.6, max_wait=25):
    deadline = time.time() + max_wait
    while time.time() < deadline:
        try:
            r = cdp.send("Runtime.evaluate",
                         {"expression": "document.readyState", "returnByValue": True}, timeout=8)
            if r.get("result", {}).get("value") == "complete":
                break
        except (RuntimeError, TimeoutError):
            pass
        time.sleep(0.25)
    try:
        cdp.send("Runtime.evaluate",
                 {"expression": "document.fonts ? document.fonts.ready.then(()=>1) : 1",
                  "awaitPromise": True, "returnByValue": True}, timeout=6)
    except (RuntimeError, TimeoutError):
        pass
    time.sleep(settle)


def launch_and_connect(exe, port, udd):
    proc = subprocess.Popen(
        [exe, "--headless=new", "--disable-gpu", "--no-first-run",
         "--user-data-dir=" + udd, f"--remote-debugging-port={port}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2) as r:
                tabs = json.loads(r.read())
            pages = [t for t in tabs if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
            if pages:
                cdp = CDP(pages[0]["webSocketDebuggerUrl"])
                return proc, cdp
        except (OSError, ValueError, ConnectionError, socket.timeout):
            pass
        time.sleep(0.5)
    proc.terminate()
    return None, None


def shoot(exe, url, out_dir, vw, vh, mobile, max_screens, full):
    port = free_port()
    udd = str(Path(out_dir).resolve() / "_udd")  # 必须绝对路径：相对路径会让无头浏览器启动即死
    os.makedirs(udd, exist_ok=True)
    proc, cdp = launch_and_connect(exe, port, udd)
    if not cdp:
        raise RuntimeError("浏览器调试端口未就绪（20s 超时）")
    try:
        cdp.send("Page.enable")
        cdp.send("Emulation.setDeviceMetricsOverride",
                 {"width": vw, "height": vh, "deviceScaleFactor": 1, "mobile": mobile})
        cdp.send("Page.navigate", {"url": url})
        wait_page_ready(cdp)
        r = cdp.send("Runtime.evaluate",
                     {"expression": "document.documentElement.scrollHeight", "returnByValue": True})
        total = int(r.get("result", {}).get("value") or 0) or vh

        out_dir.mkdir(parents=True, exist_ok=True)
        shots = []
        if full:
            png = cdp.send("Page.captureScreenshot",
                           {"format": "png", "captureBeyondViewport": True}, timeout=60)
            p = out_dir / "full-page.png"
            p.write_bytes(base64.b64decode(png["data"]))
            shots.append(p)
        else:
            n = min(max(1, -(-total // vh)), max_screens)
            for i in range(n):
                y = i * vh
                h = min(vh, total - y)
                png = cdp.send("Page.captureScreenshot",
                               {"format": "png", "captureBeyondViewport": True,
                                "clip": {"x": 0, "y": y, "width": vw, "height": h, "scale": 1}},
                               timeout=60)
                p = out_dir / f"shot-{i+1:02d}.png"
                p.write_bytes(base64.b64decode(png["data"]))
                shots.append(p)
        return shots, total
    finally:
        try:
            cdp.send("Browser.close", timeout=5)
        except Exception:
            pass
        try:
            cdp.ws.sock.close()
        except OSError:
            pass
        time.sleep(1)
        proc.terminate()
        time.sleep(1)
        shutil.rmtree(udd, ignore_errors=True)


def facts(html_path, total, vh):
    try:
        html = html_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        html = ""
    imgs = len(re.findall(r"<img\b", html, re.I))
    svg = len(re.findall(r"<svg\b", html, re.I))
    emoji = len(re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", html))
    n = max(1, -(-total // vh)) if total else "?"
    print(f"总高度≈{total}px（{n} 屏）  <img>={imgs}  <svg>={svg}  emoji字符={emoji}")
    if emoji:
        print("[黄灯] 有 emoji 字符——该是图的地方放真的图？")
    if imgs == 0 and svg == 0 and total and total > vh * 2:
        print("[黄灯] 多屏且无任何图形——检查「连续几屏只有文字和框」")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--mobile", action="store_true", help="390x844 手机视口")
    ap.add_argument("--out", default=None, help="输出目录，默认 ./polish/<文件名>/round-N")
    ap.add_argument("--max-screens", type=int, default=12)
    ap.add_argument("--full", action="store_true", help="只出一张整页长图")
    a = ap.parse_args()
    if a.mobile:
        a.width, a.height = 390, 844
    is_url = bool(re.match(r"^https?://", a.html))
    if is_url:
        url = a.html
        src_name = re.sub(r"[^\w.-]", "_", a.html.split("//", 1)[1])[:40] or "page"
        src = None
    else:
        src = Path(a.html).resolve()
        if not src.exists():
            sys.exit(f"找不到 {src}")
        url = src.as_uri()
        src_name = src.stem
    browsers = find_browsers()
    if not browsers:
        sys.exit("未找到 Edge/Chrome")
    out_dir = Path(a.out) if a.out else Path("polish") / src_name
    rounds = sorted(out_dir.glob("round-*"), key=lambda p: p.name)
    rnd = out_dir / f"round-{(int(rounds[-1].name.split('-')[1]) if rounds else 0) + 1:02d}"
    shots, total = [], 0
    for exe in browsers:
        print(f"尝试浏览器: {exe}  视口: {a.width}x{a.height}")
        try:
            shots, total = shoot(exe, url, rnd, a.width, a.height,
                                 a.mobile, a.max_screens, a.full)
            break
        except (RuntimeError, TimeoutError, ConnectionError, OSError) as e:
            print(f"  失败: {e}，换下一个浏览器")
            shots = []
    if not shots:
        sys.exit("所有浏览器均失败：请手动逐屏截图，对照 references/polish-loop.md 八问检查")
    for p in shots:
        print("OK " + str(p))
    if src:
        facts(src, total, a.height)
    else:
        print(f"总高度≈{total}px")
    print(f"逐张打开 {rnd} 下的截图，写下最伤的三处，改，再跑一轮（round 号自动 +1）")


if __name__ == "__main__":
    main()
