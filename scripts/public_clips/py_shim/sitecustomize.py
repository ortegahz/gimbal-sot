"""线程钉死 shim：让既有脚本（不改它们）在导入 cv2 时就只用 4 线程。

用法：PYTHONPATH=<本目录> python <既有脚本> ...
（OpenCV 的 pthreads 线程池默认按 CPU 核数建，OMP_NUM_THREADS 管不到它。）
"""
try:
    import cv2

    cv2.setNumThreads(4)
except Exception:  # noqa: BLE001
    pass
