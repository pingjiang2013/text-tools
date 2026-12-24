#!/usr/bin/env python3
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from explorer_sort import explorer_sort_key
from util_common import configure_console

EXTENSIONS = {".mp4", ".mkv", ".mov", ".ts", ".m4v"}


def concat_videos(directory, output):
    directory = Path(directory).expanduser().resolve()
    output = Path(output).expanduser().resolve()

    if not directory.is_dir():
        raise ValueError(f"目录不存在：{directory}")

    if not shutil.which("ffmpeg"):
        raise RuntimeError("找不到 ffmpeg，请先安装并配置 PATH")

    videos = sorted(
        (
            p for p in directory.iterdir()
            if p.is_file()
            and p.suffix.lower() in EXTENSIONS
            and p.resolve() != output
        ),
        key=lambda p: explorer_sort_key(p.name),
    )

    if not videos:
        raise ValueError("没有找到视频文件")

    print(f"找到 {len(videos)} 个视频：")
    for i, video in enumerate(videos, 1):
        print(f"  {i}. {video.name}")

    if output.exists():
        raise FileExistsError(f"输出文件已存在：{output}")

    output.parent.mkdir(parents=True, exist_ok=True)

    # 使用 UTF-8 临时列表，支持中文和特殊字符
    with tempfile.TemporaryDirectory() as tmp:
        list_file = Path(tmp) / "files.txt"

        with list_file.open("w", encoding="utf-8") as f:
            for video in videos:
                # ffconcat 路径转义
                path = video.as_posix()
                escaped = path.replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")

        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-f", "concat",
            "-safe", "0",
            "-i", str(list_file),
            "-map", "0",
            "-c", "copy",
            str(output),
        ]

        print(f"\n输出文件：{output}")
        print("开始无损拼接...\n")

        subprocess.run(cmd, check=True)

    print(f"\n拼接完成：{output}")


def main():
    configure_console()
    parser = argparse.ArgumentParser(
        description="使用 FFmpeg 无损拼接目录中的视频"
    )
    parser.add_argument("directory", help="视频所在目录")
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="输出文件路径，默认在输入目录中生成 merged.mp4",
    )

    args = parser.parse_args()
    directory = Path(args.directory).expanduser().resolve()
    output = (
        Path(args.output)
        if args.output
        else directory / "merged.mp4"
    )

    try:
        concat_videos(directory, output)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"\n错误：{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
