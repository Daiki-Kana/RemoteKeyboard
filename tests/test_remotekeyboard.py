"""RemoteKeyboard のユニットテスト。"""

import socket
import threading
import unittest
from evdev import ecodes

from keymap import EVDEV_TO_WIN
from linux_sender import HotkeyTracker, parse_hotkey
from protocol import (
    DISCOVERY_MAGIC,
    DISCOVERY_REPLY,
    PACKET_SIZE,
    STATE_DOWN,
    STATE_REPEAT,
    STATE_RESET,
    STATE_UP,
    decode_event,
    encode_key_event,
    encode_reset_event,
)
from windows_receiver import run_discovery_responder


class TestProtocol(unittest.TestCase):
    """バイナリプロトコルのエンコード・デコードテスト。"""

    def test_key_event_roundtrip(self) -> None:
        raw = encode_key_event(0x41, STATE_DOWN, is_extended=False)
        self.assertEqual(len(raw), PACKET_SIZE)
        self.assertEqual(decode_event(raw), (0x41, STATE_DOWN, False))

    def test_extended_key_roundtrip(self) -> None:
        raw = encode_key_event(0x26, STATE_UP, is_extended=True)
        self.assertEqual(decode_event(raw), (0x26, STATE_UP, True))

    def test_reset_event(self) -> None:
        raw = encode_reset_event()
        self.assertEqual(len(raw), PACKET_SIZE)
        vk, state, ext = decode_event(raw)
        self.assertEqual(state, STATE_RESET)
        self.assertFalse(ext)
        self.assertEqual(vk, 0)


class TestKeymap(unittest.TestCase):
    """主要キーおよびJIS配列キーのマッピング整合性テスト。"""

    def test_basic_keys_exist(self) -> None:
        expected = [
            ecodes.KEY_A,
            ecodes.KEY_Z,
            ecodes.KEY_0,
            ecodes.KEY_ENTER,
            ecodes.KEY_SPACE,
            ecodes.KEY_LEFTCTRL,
            ecodes.KEY_RIGHTCTRL,
            ecodes.KEY_UP,
            ecodes.KEY_HENKAN,
            ecodes.KEY_MUHENKAN,
            ecodes.KEY_RO,
        ]
        for code in expected:
            self.assertIn(code, EVDEV_TO_WIN)

    def test_extended_flags(self) -> None:
        # 右Ctrlと矢印キーは拡張キーフラグがTrueであること
        self.assertTrue(EVDEV_TO_WIN[ecodes.KEY_RIGHTCTRL][1])
        self.assertTrue(EVDEV_TO_WIN[ecodes.KEY_UP][1])
        # 左Ctrlと文字キーはFalseであること
        self.assertFalse(EVDEV_TO_WIN[ecodes.KEY_LEFTCTRL][1])
        self.assertFalse(EVDEV_TO_WIN[ecodes.KEY_A][1])


class TestHotkeyTracker(unittest.TestCase):
    """ホットキー検出とキー解放タイミングのテスト。"""

    def test_toggle_fires_only_after_all_hotkey_keys_released(self) -> None:
        tracker = HotkeyTracker(parse_hotkey("ctrl+alt+k"))

        # Ctrl + Alt + K を順番に押下
        self.assertEqual(tracker.process_key(ecodes.KEY_LEFTCTRL, STATE_DOWN), "forward")
        self.assertEqual(tracker.process_key(ecodes.KEY_LEFTALT, STATE_DOWN), "forward")
        self.assertEqual(tracker.process_key(ecodes.KEY_K, STATE_DOWN), "consume")
        # リピートも消費されること
        self.assertEqual(tracker.process_key(ecodes.KEY_K, STATE_REPEAT), "consume")

        # すべて離されるまでは consume、最後のキーを離した瞬間に toggle
        self.assertEqual(tracker.process_key(ecodes.KEY_K, STATE_UP), "consume")
        self.assertEqual(tracker.process_key(ecodes.KEY_LEFTALT, STATE_UP), "consume")
        self.assertEqual(tracker.process_key(ecodes.KEY_LEFTCTRL, STATE_UP), "toggle")

        # 通常のキーは通常通り forward
        self.assertEqual(tracker.process_key(ecodes.KEY_A, STATE_DOWN), "forward")
        self.assertEqual(tracker.process_key(ecodes.KEY_A, STATE_UP), "forward")

    def test_single_key_hotkey(self) -> None:
        tracker = HotkeyTracker(parse_hotkey("scrolllock"))
        self.assertEqual(tracker.process_key(ecodes.KEY_SCROLLLOCK, STATE_DOWN), "consume")
        self.assertEqual(tracker.process_key(ecodes.KEY_SCROLLLOCK, STATE_UP), "toggle")

    def test_invalid_hotkey_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey("unknown_key_xyz")


class TestDiscovery(unittest.TestCase):
    """UDP自動検出レスポンダーの動作確認テスト。"""

    def test_discovery_responder_replies(self) -> None:
        # 空きポートを自動割り当てしてテストする
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tmp:
            tmp.bind(("127.0.0.1", 0))
            port = tmp.getsockname()[1]

        stop_event = threading.Event()
        thread = threading.Thread(
            target=run_discovery_responder,
            args=("127.0.0.1", port, stop_event),
            daemon=True,
        )
        thread.start()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
                client.settimeout(2.0)
                client.sendto(DISCOVERY_MAGIC, ("127.0.0.1", port))
                data, _ = client.recvfrom(1024)
                self.assertEqual(data, DISCOVERY_REPLY)
        finally:
            stop_event.set()
            thread.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
