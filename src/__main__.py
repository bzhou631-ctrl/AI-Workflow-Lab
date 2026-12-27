"""销售日报终端入口，供 BAT 与 PowerShell 共用。"""

import argparse
from datetime import date
import logging
from pathlib import Path
import re
import sys
from time import perf_counter

from .report import publish, status
from .sales import calculate
from .samples import DEFAULT_DAY, ROOT, generate


def show(value):
    return "待核算" if value is None else f"{value:.2f}"


def main():
    parser = argparse.ArgumentParser(description="多店铺销售日报 · 模拟数据")
    parser.add_argument("--date", default=DEFAULT_DAY, help="统计日 YYYY-MM-DD")
    parser.add_argument("--input", type=Path, help="指定模拟输入批次目录")
    parser.add_argument("--output", type=Path, default=ROOT / "data/output")
    parser.add_argument("--interactive", action="store_true", help="交互式选择日期")
    parser.add_argument("--question", help="按脱敏问题检索并展示提示词，默认按日报异常检索")
    args = parser.parse_args()
    stage = "日期检查"
    try:
        raw = args.date
        if args.interactive:
            raw = input(f"输入统计日期 YYYY-MM-DD（回车演示 {DEFAULT_DAY}）：").strip() or raw
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            raise ValueError
        day = date.fromisoformat(raw)
        folder = args.input or ROOT / "data/input" / raw
        stage = "初始化"
        if args.output.resolve().is_relative_to(folder.resolve()):
            raise ValueError("输出目录不能放在原始输入目录内")
        logs = ROOT / "logs"
        logs.mkdir(exist_ok=True)
        logging.basicConfig(
            filename=logs / "sales.log",
            encoding="utf-8",
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
        )
        if args.interactive and not args.input and raw == DEFAULT_DAY and not folder.exists():
            generate(folder, day)
            print("已创建教学模拟数据。")
        stage = "读取输入与核算"
        start = perf_counter()
        logging.info("开始 %s", day)
        r = calculate(folder, day)
        for code, source, _, action, *_ in r.data.issues:
            # 仅输出允许的店号、表内行位置和固定处理动作。
            safe = code if code in r.shops else "批次"
            row = source.rsplit(" / ", 1)[-1]
            logging.info("%s %s 行=%s %s", day, safe, row if row.isdigit() else "-", action)
        stage = "对账或写出"
        path = publish(r, args.output)
        elapsed = perf_counter() - start
        state = status(r, r.shops)
        count = sum(x.coverage in ("空表", "已收", "零订单声明") for x in r.data.shops.values())
        print(
            f"模拟数据  {day}  覆盖 {count}/{len(r.shops)} 店  {state}  异常及提示 {len(r.data.issues)} 条"
        )
        print("范围    支付金额    成功退款    净销售额    基础商品毛利")
        for label, s in [*r.shops.items(), *r.platforms.items(), ("公司", r.company)]:
            print(label, *(show(v) for v in (s.paid, s.refund, s.net, s.margin)), sep="    ")
        print(f"日报 {path}\n读取至完成写出 {elapsed:.3f} 秒")
        logging.info(
            "完成 %s 覆盖=%d/20 提示=%d %s %s %.3fs",
            day,
            count,
            len(r.data.issues),
            state,
            path.name,
            elapsed,
        )
        try:
            from .prompt import save_prompt

            prompt = save_prompt(path, question=args.question)
            print("本地经营分析提示词", prompt)
            if args.question is not None:
                print(prompt.read_text(encoding="utf-8"))
        except Exception as exc:
            logging.warning("提示词生成失败 %s", type(exc).__name__)
            print("提示词未保存，Excel 日报已正常生成。")
        return 0
    except Exception as exc:
        if stage == "日期检查":
            message = "请使用有效日期 YYYY-MM-DD"
        elif isinstance(exc, ValueError):
            message = (
                str(exc)
                if str(exc).startswith(("输出目录", "找不到", "工作簿"))
                else "请检查业务数据和汇总差异"
            )
        elif isinstance(exc, OSError):
            message = "请检查目录权限、磁盘空间、文件占用及文件系统支持"
        else:
            message = "请核对文件格式后重试"
        logging.error("%s %s 失败 %s", stage, day if stage != "日期检查" else "-", type(exc).__name__)
        print(f"{stage}失败，{message}。", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Windows 重定向输出时默认可能为 GBK，统一管道和 BAT 的编码。
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
