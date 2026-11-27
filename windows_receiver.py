"""Windows側受信アプリ: TCP経由でキーイベントを受信し、SendInputで入力を再現する。"""

import argparse
import ctypes
from ctypes import wintypes
import socket
import threading
from typing import Set, Tuple

from protocol import (
    DEFAULT_PORT,
    DISCOVERY_MAGIC,
    DISCOVERY_REPLY,
    PACKET_SIZE,
    STATE_DOWN,
    STATE_REPEAT,
    STATE_RESET,
    STATE_UP,
    decode_event,
    recv_exact,
)

# Win32 API 定数
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
MAPVK_VK_TO_VSC = 0

# 64bit / 32bit 環境でポインタサイズに応じた ULONG_PTR を定義
ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class MOUSEINPUT(ctypes.Structure):
    """SendInput の共用体サイズを正しく合わせるためのマウス入力構造体。"""

    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    """キーボード入力用構造体。"""

    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    """ハードウェア入力用構造体。"""

    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    """Win32 SendInput API に渡す入力構造体。"""

    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


class WindowsKeyboardInjector:
    """Win32 SendInput を使ってキーボード入力をエミュレートするクラス。"""

    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._send_input = self._user32.SendInput
        self._send_input.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
        self._send_input.restype = wintypes.UINT

        self._map_vk = self._user32.MapVirtualKeyW
        self._map_vk.argtypes = (wintypes.UINT, wintypes.UINT)
        self._map_vk.restype = wintypes.UINT

        # 押しっぱなし防止のため、現在押下中の (vk_code, is_extended) を追跡する
        self._active_keys: Set[Tuple[int, bool]] = set()

    def _dispatch(self, vk_code: int, is_up: bool, is_extended: bool) -> None:
        """SendInput API を1回呼び出してキーイベントを送信する。"""
        flags = 0
        if is_extended:
            flags |= KEYEVENTF_EXTENDEDKEY
        if is_up:
            flags |= KEYEVENTF_KEYUP

        scan_code = self._map_vk(vk_code, MAPVK_VK_TO_VSC)
        inp = INPUT(
            type=INPUT_KEYBOARD,
            union=_INPUT_UNION(
                ki=KEYBDINPUT(
                    wVk=vk_code,
                    wScan=scan_code,
                    dwFlags=flags,
                    time=0,
                    dwExtraInfo=0,
                )
            ),
        )
        self._send_input(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def handle_event(self, vk_code: int, state: int, is_extended: bool) -> None:
        """受信したイベントに応じてキーの押下・解放または全キーリセットを行う。"""
        if state == STATE_RESET:
            self.release_all()
            return

        key = (vk_code, is_extended)
        if state in (STATE_DOWN, STATE_REPEAT):
            self._active_keys.add(key)
            self._dispatch(vk_code, is_up=False, is_extended=is_extended)
        elif state == STATE_UP:
            self._active_keys.discard(key)
            self._dispatch(vk_code, is_up=True, is_extended=is_extended)

    def release_all(self) -> None:
        """現在押下中として記録されているすべてのキーを強制解放する。"""
        for vk_code, is_extended in list(self._active_keys):
            self._dispatch(vk_code, is_up=True, is_extended=is_extended)
        self._active_keys.clear()


def run_discovery_responder(bind_host: str, port: int, stop_event: threading.Event) -> None:
    """Linux側からのUDP探索ブロードキャストに応答し、IP自動検出を可能にする。"""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_sock:
        udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        udp_sock.bind((bind_host, port))
        udp_sock.settimeout(0.5)
        while not stop_event.is_set():
            try:
                data, addr = udp_sock.recvfrom(1024)
            except socket.timeout:
                continue
            except OSError:
                break
            if data == DISCOVERY_MAGIC:
                try:
                    udp_sock.sendto(DISCOVERY_REPLY, addr)
                except OSError:
                    pass


def serve(bind_host: str, port: int) -> None:
    """TCPサーバーを起動し、Linux側からの接続を待機する。"""
    injector = WindowsKeyboardInjector()
    stop_event = threading.Event()
    discovery_thread = threading.Thread(
        target=run_discovery_responder,
        args=(bind_host, port, stop_event),
        daemon=True,
    )
    discovery_thread.start()

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_sock:
            server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server_sock.bind((bind_host, port))
            server_sock.listen(1)
            print(f"[RemoteKeyboard] 待機中: {bind_host}:{port} (自動検出有効 / 終了は Ctrl+C)")

            while True:
                conn, addr = server_sock.accept()
                print(f"[RemoteKeyboard] 接続されました: {addr[0]}:{addr[1]}")
                try:
                    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    while True:
                        data = recv_exact(conn, PACKET_SIZE)
                        if data is None:
                            break
                        vk_code, state, is_extended = decode_event(data)
                        injector.handle_event(vk_code, state, is_extended)
                except OSError as exc:
                    print(f"[RemoteKeyboard] 通信エラー: {exc}")
                finally:
                    # 切断時は押しっぱなしを防ぐため必ず全キーを離す
                    injector.release_all()
                    conn.close()
                    print(f"[RemoteKeyboard] 切断されました: {addr[0]}:{addr[1]}")
    finally:
        stop_event.set()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="RemoteKeyboard Windows側受信サーバー"
    )
    parser.add_argument(
        "--bind",
        default="0.0.0.0",
        help="待ち受けIPアドレス (デフォルト: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"待ち受けTCP/UDPポート番号 (デフォルト: {DEFAULT_PORT})",
    )
    args = parser.parse_args()

    try:
        serve(args.bind, args.port)
    except KeyboardInterrupt:
        print("\n[RemoteKeyboard] 終了しました。")


if __name__ == "__main__":
    main()
