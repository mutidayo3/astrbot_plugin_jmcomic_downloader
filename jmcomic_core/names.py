"""文件名安全化与标题处理。"""

from __future__ import annotations

import re

# Windows / 通用文件系统非法字符
_INVALID_FILENAME_CHARS = '<>:"/\\|?*'

# 标题截断上限（UTF-8 字节）。常见文件系统的单个文件名上限是 255 字节，
# 这里留出 "JM" + album_id + "-" + ".pdf" 的余量，避免超长日文标题导致
# rename 直接抛 OSError，最终退化成无意义的 {album_id}.pdf。
_MAX_TITLE_BYTES = 180


def _truncate_bytes(text: str, max_bytes: int) -> str:
    """按 UTF-8 字节数截断字符串，不会截断半个多字节字符。"""
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text
    return raw[:max_bytes].decode("utf-8", "ignore")


def sanitize_title(title: str) -> str:
    """清理本子标题，使其可安全用作文件名。

    处理内容：
    - 移除 Windows 非法字符 ``<>:"/\\|?*``
    - 将制表符 / 换行符替换为空格，移除其它控制字符
    - 合并连续空格
    - 去除首尾空格与点号（Windows 不允许文件名以点结尾）
    - 按 UTF-8 字节数截断，避免超过文件系统 255 字节上限
    - 空标题降级为 ``untitled``
    """
    if not title:
        return "untitled"

    for char in _INVALID_FILENAME_CHARS:
        title = title.replace(char, "")

    title = "".join(
        " " if ord(ch) in (0x09, 0x0A, 0x0D) else "" if ord(ch) < 0x20 or ord(ch) == 0x7F else ch
        for ch in title
    )
    title = re.sub(r" {2,}", " ", title)
    title = title.strip(" .")
    title = _truncate_bytes(title, _MAX_TITLE_BYTES).strip(" .")
    return title or "untitled"


def build_file_name(album_id: str, title: str, ext: str) -> str:
    """构造统一的成品文件名：``JM{album_id}-{title}{ext}``。

    PDF 与 ZIP 共用同一套命名规则，避免两处手写字符串逐渐分叉。
    """
    if not ext.startswith("."):
        ext = f".{ext}"
    return f"JM{album_id}-{title}{ext}"


def build_pdf_name(album_id: str, title: str) -> str:
    """构造统一的 PDF 文件名：``JM{album_id}-{title}.pdf``。"""
    return build_file_name(album_id, title, ".pdf")
