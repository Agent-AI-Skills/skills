"""子进程调用统一兜底：Windows 下抑制控制台窗口，pythonw 无控制台时不弹黑窗。

把项目里所有 subprocess.run/Popen 换成 proc.run/proc.popen；接收结果的局部变量不要叫 proc，避免 proc = proc.run(...) 触发 UnboundLocalError。
关键坑：CREATE_NO_WINDOW 与 DETACHED_PROCESS 互斥，同时置位属未定义行为。
"""
from __future__ import annotations

import subprocess
import sys

_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_DETACHED_PROCESS = 0x00000008 if sys.platform == "win32" else 0


def no_window_flags(extra: int = 0) -> int:
    """返回抑制窗口的 creationflags；调用方要 DETACHED 时不再叠加（DETACHED 的子进程本就没有控制台）。"""
    if extra & _DETACHED_PROCESS:
        return extra
    return extra | _CREATE_NO_WINDOW


def run(cmd, **kwargs):  # noqa: ANN001, ANN201
    """subprocess.run 的包装，Windows 下自动抑制窗口。"""
    flags = no_window_flags(kwargs.pop("creationflags", 0))
    return subprocess.run(cmd, creationflags=flags, **kwargs)


def popen(cmd, **kwargs):  # noqa: ANN001, ANN201
    """subprocess.Popen 的包装，Windows 下自动抑制窗口。"""
    flags = no_window_flags(kwargs.pop("creationflags", 0))
    return subprocess.Popen(cmd, creationflags=flags, **kwargs)


# 验证：
#   python -c "from <pkg> import proc; \
#     assert proc.no_window_flags()==0x8000000; \
#     assert proc.no_window_flags(0x8)==0x8; print('ok')"
# 替换清单逐个查：
#   grep -rn "subprocess.\(run\|Popen\)(" src/<pkg>/
# 批量替换后查撞名：
#   Get-ChildItem src\<pkg> -Filter *.py | Select-String -Pattern 'proc\s*=\s*proc\.'
# 命中则把接收结果变量改成 res/p；`proc = proc.run(...)` 会触发 UnboundLocalError。
# 常见调用点：download(yt-dlp) / frames(ffmpeg/ffprobe) / transcribe(ffmpeg) /
#   doctor(探测命令) / tray(pg_ctl) / pipeline(后台管道 DETACHED_PROCESS)。
#
# 注意：pg_ctl start 起的是守护进程，即便有 CREATE_NO_WINDOW 也要用
#   stdout=DEVNULL, stderr=DEVNULL，不能用 capture_output=True——
#   postgres 继承 stdout 管道会让 communicate 等不到 EOF 而 timeout。
