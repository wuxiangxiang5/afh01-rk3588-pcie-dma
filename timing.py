"""复算 Gen2 缓存组的平均耗时。运行 python timing.py 即可。"""

import csv
from pathlib import Path

SIZES = (64, 256, 1024, 4096, 16384)
RUNS = {"Gen2 x4": (1,), "Gen2 x1": (1, 2, 3)}
FIELDS = "bytes,link,run,frames,drv_mean_ns,app_mean_ns".split(",")


def read_means(path):
    data = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        if next(rows, []) != FIELDS:
            raise ValueError("需要各轮驱动和应用的平均值，不能用 P99 替代")
        for size, link, run, frames, drv, app in rows:
            key = (int(size), link, int(run))
            if key in data or int(frames) != 10000 or not 0 < int(drv) <= int(app):
                raise ValueError(f"请检查重复记录、样本数或耗时 {key}")
            data[key] = int(drv), int(app)
    expected = {(n, link, r) for n in SIZES for link in RUNS for r in RUNS[link]}
    if data.keys() != expected:
        raise ValueError("需包含五档帧长，每档 Gen2 x4 一轮、Gen2 x1 三轮")
    return data


def phases(data, size, link):
    # 每轮的帧数相同，取各轮整数纳秒均值的算术平均，再换算成微秒。
    runs = RUNS[link]
    pairs = [data[size, link, r] for r in runs]
    drv, app = (sum(values) / len(runs) / 1000 for values in zip(*pairs))
    # 计时起点相同。两组 P99 可能对应不同帧，后段 P99 需由逐帧差值计算。
    return drv, app - drv, app


def main():
    data = read_means(Path(__file__).with_name("means.csv"))
    print("单位为微秒。drv 和 app 都从主机触发开始，gap 为通知、调度和再次校验的平均间隔。")
    print("  bytes |   drv_x4   gap_x4   app_x4 |   drv_x1   gap_x1   app_x1 | app_diff  change")
    for n in SIZES:
        d4, g4, a4 = phases(data, n, "Gen2 x4")
        d1, g1, a1 = phases(data, n, "Gen2 x1")
        print(f"{n:7} | {d4:8.3f} {g4:8.3f} {a4:8.3f} | {d1:8.3f} {g1:8.3f} {a1:8.3f} |"
              f" {a1 - a4:+8.3f} {a1 / a4 - 1:+7.1%}")
    print("增幅以 x4 的 app 均值为基准。x4 未记录生效 MPS，无法把差异全部归因于带宽。")


if __name__ == "__main__":
    main()
