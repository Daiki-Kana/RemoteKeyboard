"""Linux側とWindows側で共有するバイナリ通信プロトコル定義。"""

import socket
import struct
from typing import Optional, Tuple

# パケット形式: 符号なし2バイト整数(仮想キーコード) + 符号なし1バイト整数(状態) + 符号なし1バイト整数(拡張キーフラグ)
PACKET_FORMAT = "!HBB"
PACKET_SIZE = struct.calcsize(PACKET_FORMAT)

# デフォルトポートと自動検出(UDPブロードキャスト)用の識別子
DEFAULT_PORT = 5000
DISCOVERY_MAGIC = b"REMOTEKEYBOARD_DISCOVER_V1"
DISCOVERY_REPLY = b"REMOTEKEYBOARD_HERE_V1"

# キーイベントの状態定数
STATE_UP = 0
STATE_DOWN = 1
STATE_REPEAT = 2
STATE_RESET = 255


def encode_key_event(vk_code: int, state: int, is_extended: bool = False) -> bytes:
    """キーイベントを4バイトのバイナリデータへ変換する。"""
    return struct.pack(PACKET_FORMAT, vk_code, state, 1 if is_extended else 0)


def encode_reset_event() -> bytes:
    """全キー強制リリース用のリセットイベントを生成する。"""
    return struct.pack(PACKET_FORMAT, 0, STATE_RESET, 0)


def decode_event(data: bytes) -> Tuple[int, int, bool]:
    """4バイトのバイナリデータから (vk_code, state, is_extended) を取り出す。"""
    vk_code, state, ext = struct.unpack(PACKET_FORMAT, data)
    return vk_code, state, bool(ext)


def recv_exact(sock: socket.socket, size: int) -> Optional[bytes]:
    """ソケットから指定バイト数を確実に受信する。切断時は None を返す。"""
    chunks = []
    remaining = size
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)
