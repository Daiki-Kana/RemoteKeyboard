"""Linux側送信アプリ: evdevでキーボード入力を監視し、ホットキーでWindows転送を切り替える。"""

import argparse
import selectors
import signal
import socket
import sys
import time
from typing import Dict, List, Optional, Set

import evdev
from evdev import ecodes

from keymap import EVDEV_TO_WIN
from protocol import (
    DEFAULT_PORT,
    DISCOVERY_MAGIC,
    DISCOVERY_REPLY,
    STATE_DOWN,
    STATE_REPEAT,
    STATE_UP,
    encode_key_event,
    encode_reset_event,
)

# ホットキー文字列から evdev キーコード集合への対応表
HOTKEY_TOKEN_MAP: Dict[str, Set[int]] = {
    "ctrl": {ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL},
    "lctrl": {ecodes.KEY_LEFTCTRL},
    "rctrl": {ecodes.KEY_RIGHTCTRL},
    "alt": {ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT},
    "lalt": {ecodes.KEY_LEFTALT},
    "ralt": {ecodes.KEY_RIGHTALT},
    "shift": {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT},
    "lshift": {ecodes.KEY_LEFTSHIFT},
    "rshift": {ecodes.KEY_RIGHTSHIFT},
    "meta": {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA},
    "win": {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA},
    "scrolllock": {ecodes.KEY_SCROLLLOCK},
    "pause": {ecodes.KEY_PAUSE},
    "insert": {ecodes.KEY_INSERT},
    "esc": {ecodes.KEY_ESC},
    "space": {ecodes.KEY_SPACE},
}

# アルファベット・数字・F1〜F12を自動的に登録
for _ch in "abcdefghijklmnopqrstuvwxyz0123456789":
    _code = getattr(ecodes, f"KEY_{_ch.upper()}", None)
    if _code is not None:
        HOTKEY_TOKEN_MAP[_ch] = {_code}

for _n in range(1, 13):
    _code = getattr(ecodes, f"KEY_F{_n}", None)
    if _code is not None:
        HOTKEY_TOKEN_MAP[f"f{_n}"] = {_code}


def parse_hotkey(spec: str) -> List[Set[int]]:
    """'ctrl+alt+k' のようなホットキー指定をキーコード集合のリストに変換する。"""
    tokens = [t.strip().lower() for t in spec.split("+") if t.strip()]
    if not tokens:
        raise ValueError("ホットキーが空です。")

    groups: List[Set[int]] = []
    for token in tokens:
        codes = HOTKEY_TOKEN_MAP.get(token)
        if codes is None:
            raise ValueError(f"未対応のホットキー名です: {token}")
        groups.append(codes)
    return groups


class HotkeyTracker:
    """ホットキーの押下と全キー解放を監視し、安全なタイミングで切替を通知する。"""

    def __init__(self, groups: List[Set[int]]) -> None:
        self._groups = groups
        self._all_hotkey_codes: Set[int] = set().union(*groups)
        self._pressed: Set[int] = set()
        self._pending_toggle = False

    def _is_hotkey_matched(self) -> bool:
        return all(bool(self._pressed & group) for group in self._groups)

    def process_key(self, code: int, value: int) -> str:
        """
        キーイベントを処理し、次のアクションを返す。
        戻り値:
          - 'toggle': ホットキー成立後に全関連キーが離された（モード切替を実行）
          - 'consume': ホットキー処理中のため転送せず消費する
          - 'forward': 通常のキーイベントとして処理する
        """
        if value in (STATE_DOWN, STATE_REPEAT):
            self._pressed.add(code)
            if not self._pending_toggle and self._is_hotkey_matched():
                self._pending_toggle = True
                return "consume"
            if self._pending_toggle:
                return "consume"
            return "forward"

        if value == STATE_UP:
            self._pressed.discard(code)
            if self._pending_toggle:
                # 修飾キーの押しっぱなしを防ぐため、ホットキー構成キーがすべて離された瞬間に切り替える
                if not (self._pressed & self._all_hotkey_codes):
                    self._pending_toggle = False
                    return "toggle"
                return "consume"
            return "forward"

        return "forward"

    def reset(self) -> None:
        """押下状態と切替待機フラグを初期化する。"""
        self._pressed.clear()
        self._pending_toggle = False


def find_keyboard_devices(device_paths: Optional[List[str]] = None) -> List[evdev.InputDevice]:
    """利用可能なキーボードデバイスを検出して返す。"""
    paths = device_paths if device_paths else evdev.list_devices()
    keyboards: List[evdev.InputDevice] = []
    permission_denied = False

    for path in paths:
        try:
            dev = evdev.InputDevice(path)
        except PermissionError:
            permission_denied = True
            continue
        except OSError:
            continue

        caps = dev.capabilities()
        key_caps = caps.get(ecodes.EV_KEY, [])
        # 文字キー(KEY_A)とEnter(KEY_ENTER)の両方を持つデバイスをキーボードとみなす
        if ecodes.KEY_A in key_caps and ecodes.KEY_ENTER in key_caps:
            keyboards.append(dev)
        else:
            dev.close()

    if not keyboards and permission_denied:
        print(
            "[エラー] 入力デバイスへのアクセス権限がありません。\n"
            "sudo で実行するか、ユーザーを input グループに追加してください:\n"
            "  sudo usermod -aG input $USER",
            file=sys.stderr,
        )
    return keyboards


def list_keyboards() -> None:
    """検出されたキーボードデバイスの一覧を表示する。"""
    keyboards = find_keyboard_devices()
    if not keyboards:
        print("キーボードデバイスが見つかりませんでした。")
        return
    print("検出されたキーボードデバイス:")
    for dev in keyboards:
        print(f"  {dev.path} : {dev.name}")
        dev.close()


def discover_server(port: int, timeout: float = 2.0) -> Optional[str]:
    """UDPブロードキャストで同じLAN上のWindows受信サーバーを自動検出する。"""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_sock:
        udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        udp_sock.settimeout(timeout)
        try:
            udp_sock.sendto(DISCOVERY_MAGIC, ("255.255.255.255", port))
            deadline = time.monotonic() + timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                udp_sock.settimeout(remaining)
                data, addr = udp_sock.recvfrom(1024)
                if data == DISCOVERY_REPLY:
                    return addr[0]
        except (socket.timeout, OSError):
            return None
    return None


class RemoteKeyboardSender:
    """Linuxキーボードを監視し、モードに応じてWindowsへTCP送信するクライアント。"""

    def __init__(
        self,
        host: Optional[str],
        port: int,
        devices: List[evdev.InputDevice],
        hotkey_spec: str,
    ) -> None:
        self._host = host
        self._port = port
        self._devices = devices
        self._hotkey_spec = hotkey_spec
        self._tracker = HotkeyTracker(parse_hotkey(hotkey_spec))
        self._remote_mode = False
        self._grabbed = False
        self._sock: Optional[socket.socket] = None
        self._running = True

    def _connect(self) -> bool:
        """Windows側サーバーへTCP接続する（未指定時はUDPで自動検出）。"""
        self._close_socket()
        target_host = self._host
        if target_host is None:
            print(f"[RemoteKeyboard] Windows PCを自動検索中 (UDP:{self._port})...")
            target_host = discover_server(self._port)
            if target_host is None:
                print("[RemoteKeyboard] Windows PCが見つかりませんでした。Windows側を起動後に切替キーで再試行できます。")
                return False

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3.0)
        try:
            sock.connect((target_host, self._port))
            sock.settimeout(None)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self._sock = sock
            print(f"[RemoteKeyboard] Windowsへ接続しました ({target_host}:{self._port})")
            return True
        except OSError as exc:
            sock.close()
            print(f"[RemoteKeyboard] 接続失敗 ({target_host}:{self._port}): {exc}")
            return False

    def _close_socket(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def _send_bytes(self, payload: bytes) -> bool:
        """接続中のソケットへデータを送信する。失敗時はローカルモードへ復帰する。"""
        if self._sock is None:
            return False
        try:
            self._sock.sendall(payload)
            return True
        except OSError as exc:
            print(f"[RemoteKeyboard] 送信エラー: {exc}")
            self._close_socket()
            self._switch_to_local(send_reset=False)
            return False

    def _grab_all(self) -> None:
        """Linux側へのキー入力をブロックするため全デバイスを排他取得する。"""
        if self._grabbed:
            return
        for dev in self._devices:
            try:
                dev.grab()
            except OSError as exc:
                print(f"[警告] grab失敗 ({dev.path}): {exc}")
        self._grabbed = True

    def _ungrab_all(self) -> None:
        """Linux側へのキー入力を復帰させるため排他取得を解除する。"""
        if not self._grabbed:
            return
        for dev in self._devices:
            try:
                dev.ungrab()
            except OSError:
                pass
        self._grabbed = False

    def _switch_to_remote(self) -> None:
        """Windows転送モードへ切り替える。未接続なら再接続を試みる。"""
        if self._sock is None and not self._connect():
            print("[RemoteKeyboard] Windows未接続のためローカル操作を維持します。")
            return
        self._grab_all()
        self._remote_mode = True
        print(f"[RemoteKeyboard] >>> Windows 操作モード ON (解除: {self._hotkey_spec})")

    def _switch_to_local(self, send_reset: bool = True) -> None:
        """Linuxローカル操作モードへ戻す。"""
        if send_reset and self._sock is not None:
            try:
                self._sock.sendall(encode_reset_event())
            except OSError:
                self._close_socket()
        self._ungrab_all()
        self._remote_mode = False
        print(f"[RemoteKeyboard] <<< Linux 操作モード (切替: {self._hotkey_spec})")

    def _toggle_mode(self) -> None:
        if self._remote_mode:
            self._switch_to_local(send_reset=True)
        else:
            self._switch_to_remote()

    def stop(self) -> None:
        """安全にループを停止するためのフラグを設定する。"""
        self._running = False

    def run(self) -> None:
        """メインイベントループ。終了時は必ずungrabしてLinux入力を復旧する。"""
        self._connect()
        print(
            f"[RemoteKeyboard] 待機中 (対象キーボード: {len(self._devices)}台, "
            f"切替キー: {self._hotkey_spec}, 終了: Ctrl+C)"
        )

        selector = selectors.DefaultSelector()
        for dev in self._devices:
            selector.register(dev, selectors.EVENT_READ)

        try:
            while self._running:
                events = selector.select(timeout=0.5)
                for key, _ in events:
                    dev: evdev.InputDevice = key.fileobj
                    try:
                        for event in dev.read():
                            if event.type != ecodes.EV_KEY:
                                continue
                            self._handle_key_event(event.code, event.value)
                    except OSError:
                        # デバイス切断時は安全のためローカルモードに戻す
                        self._switch_to_local(send_reset=True)
        finally:
            selector.close()
            self._switch_to_local(send_reset=True)
            self._close_socket()
            for dev in self._devices:
                dev.close()
            print("[RemoteKeyboard] 終了しました。")

    def _handle_key_event(self, code: int, value: int) -> None:
        action = self._tracker.process_key(code, value)
        if action == "toggle":
            self._toggle_mode()
            return
        if action == "consume" or not self._remote_mode:
            return

        mapped = EVDEV_TO_WIN.get(code)
        if mapped is None:
            return

        vk_code, is_extended = mapped
        if value in (STATE_UP, STATE_DOWN, STATE_REPEAT):
            self._send_bytes(encode_key_event(vk_code, value, is_extended))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="RemoteKeyboard Linux側送信アプリ"
    )
    parser.add_argument(
        "host",
        nargs="?",
        default=None,
        help="Windows PCのIPアドレス (省略時は同じLAN内から自動検出)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"接続先TCPポート番号 (デフォルト: {DEFAULT_PORT})",
    )
    parser.add_argument(
        "--hotkey",
        default="ctrl+alt+k",
        help="切り替えホットキー (デフォルト: ctrl+alt+k)",
    )
    parser.add_argument(
        "--device",
        action="append",
        help="監視する入力デバイスパス (複数指定可、省略時は自動検出)",
    )
    parser.add_argument(
        "--list-devices",
        action="store_true",
        help="検出されたキーボードデバイス一覧を表示して終了",
    )
    args = parser.parse_args()

    if args.list_devices:
        list_keyboards()
        return

    devices = find_keyboard_devices(args.device)
    if not devices:
        sys.exit(1)

    sender = RemoteKeyboardSender(
        host=args.host,
        port=args.port,
        devices=devices,
        hotkey_spec=args.hotkey,
    )

    def _handle_signal(_signum: int, _frame: object) -> None:
        sender.stop()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    # 起動直後にEnterキーの解放イベントが混ざるのを防ぐため一瞬待機
    time.sleep(0.1)
    sender.run()


if __name__ == "__main__":
    main()
