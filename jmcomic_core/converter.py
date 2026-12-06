"""文件转换工具：图片 -> PDF 转换 + PDF -> ZIP 压缩。

PDF 转换使用 img2pdf 流式处理，支持 DPI 控制及超时保护。
ZIP 压缩使用 pyzipper 实现 AES-256 强加密。
"""

from __future__ import annotations

import asyncio
import contextlib
from pathlib import Path

from astrbot.api import logger


async def convert_to_pdf(
    image_files: list[Path],
    pdf_path: Path,
    pdf_resolution: float = 150.0,
    pdf_timeout: int = 600,
) -> Path:
    """使用 img2pdf 将图片列表转换为单个 PDF 文件。

    特性：
    - 直接把 ``Path`` 交给 img2pdf，由它逐张读取，避免多存一份全量字节
    - 每页尺寸 = 该图自身像素尺寸按 ``pdf_resolution`` 换算成的点数，
      纵横比与图片保持一致，不会被拉伸成固定纸张比例
    - 超时保护，防止转换无限挂起

    Args:
        image_files: 已排序的图片文件路径列表
        pdf_path: 输出 PDF 路径
        pdf_resolution: 目标 DPI（影响页面尺寸，不影响文件大小）
        pdf_timeout: 超时时间（秒）

    Returns:
        生成的 PDF 文件路径

    Raises:
        RuntimeError: 转换超时或失败
    """
    logger.info(f"开始生成 PDF (img2pdf): {len(image_files)} 页 -> {pdf_path}")

    loop = asyncio.get_running_loop()
    page_count = len(image_files)

    def _do_convert() -> None:
        import img2pdf

        # img2pdf 会对每个入参尝试 read()/read_bytes()，因此 Path 可直接传入。
        # 不要先自己 read_bytes() 攒成 list：img2pdf 内部本来就要把所有图片字节
        # 留在内存里直到写出，自己再存一份等于把峰值内存翻倍（实测 141 MB 的
        # JPEG 会让 RSS 涨 143 MB），大本子极易触发 OOM Killer。
        #
        # get_fixed_dpi_layout_fun 是按「每张图自己的像素尺寸 / DPI」算页面大小，
        # 因此页面纵横比恒等于图片纵横比；早先手动传固定 A4 页面尺寸的做法会让
        # 所有页面被压成同一比例，横版页/长条页会变形。
        dpi = pdf_resolution
        layout_fun = img2pdf.get_fixed_dpi_layout_fun((dpi, dpi))

        logger.info(f"正在生成 PDF 文档（{page_count} 页）...")
        with open(pdf_path, "wb") as f:
            img2pdf.convert(image_files, outputstream=f, layout_fun=layout_fun)

        size_mb = pdf_path.stat().st_size / (1024 * 1024)
        logger.info(f"PDF 生成成功: {pdf_path.name} ({size_mb:.1f} MB, {page_count} 页)")

    try:
        await asyncio.wait_for(
            loop.run_in_executor(None, _do_convert),
            timeout=pdf_timeout,
        )
    except asyncio.TimeoutError:
        logger.error(f"PDF 转换超时 ({pdf_timeout}s)，图片数量: {page_count}")
        # wait_for 只是取消了 future，工作线程仍持有文件句柄；
        # Windows 上此时 unlink 会抛 PermissionError，必须吞掉，
        # 否则用户看到的是 WinError 32 而不是真正的超时原因。
        with contextlib.suppress(OSError):
            pdf_path.unlink()
        raise RuntimeError(f"PDF 转换超时（{pdf_timeout}秒），请减少图片数量或稍后重试") from None

    return pdf_path


async def compress_to_zip(
    pdf_path: Path,
    zip_path: Path,
    password: str = "",
) -> Path | None:
    """将 PDF 压缩为 ZIP 文件（支持 AES-256 加密，仅存储模式以节省 CPU）。

    使用 pyzipper 实现真正的加密写入。``ZIP_STORED`` 模式不做二次压缩，
    因为 PDF 本身已是压缩格式。

    Args:
        pdf_path: 源 PDF 文件路径
        zip_path: 输出 ZIP 文件路径
        password: 加密密码（空字符串表示不加密）

    Returns:
        生成的 ZIP 文件路径，失败返回 None
    """
    import pyzipper

    logger.info(f"正在打包 PDF (Store 模式): {pdf_path.name} -> {zip_path.name}")
    loop = asyncio.get_running_loop()

    def _do_compress() -> Path | None:
        try:
            with pyzipper.AESZipFile(
                zip_path,
                "w",
                compression=pyzipper.ZIP_STORED,
                encryption=pyzipper.WZ_AES if password else None,
            ) as zf:
                if password:
                    zf.setpassword(password.encode("utf-8"))
                    zf.setencryption(pyzipper.WZ_AES, nbits=256)  # AES-256
                zf.write(pdf_path, arcname=pdf_path.name)
            return zip_path
        except Exception as e:
            logger.error(f"ZIP 打包失败: {e}")
            return None

    return await loop.run_in_executor(None, _do_compress)
