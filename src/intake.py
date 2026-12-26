"""模拟输入协议。保留源坐标，无法解析的金额不补零。"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import re
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .samples import EXTRA, LAYOUTS, LISTS

FIELDS = (
    "shop order line spec qty state at item total freight updated payment discount allocation".split()
)
PLATFORMS = {f"{p}{i:03}": name for name, (p, n, *_) in LAYOUTS.items() for i in range(1, n + 1)}
ZERO = Decimal(0)
READ_ERRORS = (
    OSError,
    InvalidFileException,
    BadZipFile,
    ParseError,
    KeyError,
    ValueError,
    IndexError,
    EOFError,
)


@dataclass
class Shop:
    code: str
    coverage: str = "缺报"
    received: int = 0
    receipt: str = ""


@dataclass
class Batch:
    day: object
    shops: dict = field(default_factory=lambda: {s: Shop(s) for s in PLATFORMS})
    files: int = 0
    lines: list = field(default_factory=list)
    tables: dict = field(default_factory=dict)
    issues: list = field(default_factory=list)
    unchecked: set = field(default_factory=set)

    def issue(self, code, source, reason, action="隔离", ref="", order="", line=""):
        self.issues.append((code, source, reason, action, ref, order, line))


def money(value, cents=False, precision=2):
    if value is None:
        return None
    raw = str(value).strip().removeprefix("￥").removeprefix("¥")
    if not re.fullmatch(r"-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", raw):
        return None
    number = Decimal(raw.replace(",", ""))
    if number.as_tuple().exponent < -(0 if cents else precision) or number.adjusted() > 12:
        return None
    return number / 100 if cents else number


def timestamp(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("/", "-"))
        return dt if dt.tzinfo is None else None
    except ValueError:
        return None


def records(path, name, start, columns):
    with path.open("rb") as stream:
        book = load_workbook(stream, read_only=True)
        try:
            rows = book[name].iter_rows(min_row=start, values_only=True)
            header = next(rows, ())
            labels = columns.split()
            if any(header.count(k) != 1 for k in labels):
                raise ValueError("必要表头缺失或重复")
            indices = [header.index(k) for k in labels]
            return [
                (f"{path.name} / {name} / {n}", [row[i] for i in indices])
                for n, row in enumerate(rows, start + 1)
                if any(v is not None for v in row)
            ]
        finally:
            book.close()


def normalize(row, source, platform):
    result = dict(zip(FIELDS, row))
    result["source"] = source
    result["platform"] = platform
    for key in ("item", "total", "freight", "discount", "allocation"):
        result[key] = money(result[key], platform == "拼多多")
    for key in ("at", "updated"):
        result[key] = timestamp(result[key])
    return result


def read_batch(folder, day):
    data = Batch(day)
    for name, labels in LISTS.items():
        path = folder / (name + ".xlsx")
        try:
            data.tables[name] = records(path, name, 1, labels)
        except READ_ERRORS as exc:
            data.tables[name] = None
            data.issue("", path.name, f"{name}表读取失败 ({type(exc).__name__})", "待核实")
    declarations = {}
    for source, (platform, code, dt, state) in data.tables["交件"] or []:
        if PLATFORMS.get(code) != platform or dt != day.isoformat() or code in declarations:
            data.issue(code, source, "交件清单不匹配或重复")
            declarations[code] = ("异常", source)
        else:
            declarations[code] = (state, source)

    paths = sorted(p for p in (folder / "订单").glob("*.xlsx") if not p.name.startswith("~$"))
    if not paths and not (folder / "订单").is_dir():
        raise ValueError("找不到订单目录，请检查输入位置")
    data.files = len(paths)
    for path in paths:
        # 文件名以模拟店号开头，表内每行再核实归属，空表也能定位。
        code = path.stem[:5]
        if code not in data.shops:
            data.unchecked.update(data.shops)
            data.issue("", path.name, "文件名无法关联店铺")
            continue
        shop = data.shops[code]
        shop.received += 1
        platform = PLATFORMS[code]
        _, _, sheet, start, labels = LAYOUTS[platform]
        try:
            rows = records(path, sheet, start, labels + " " + EXTRA)
        except READ_ERRORS as exc:
            shop.coverage = "读取失败"
            data.issue(code, path.name, f"工作表或表头读取失败 ({type(exc).__name__})")
            continue
        if shop.coverage != "读取失败" and shop.coverage != "已收":
            shop.coverage = "已收" if rows else "空表"
        for source, values in rows:
            data.lines.append(normalize(values, source, platform) | {"owner": code})

    for code, shop in data.shops.items():
        state, source = declarations.get(code, ("", "交件.xlsx"))
        shop.receipt = source
        if state not in ("零订单", "未交文件", "已交文件") or (state == "未交文件" and shop.received):
            data.unchecked.add(code)
            data.issue(code, source, "缺少匹配的交件记录或清单状态异常", "核查交件")
        if state == "零订单":
            if not shop.received:
                shop.coverage = "零订单声明"
            elif shop.coverage == "已收":
                shop.coverage = "声明冲突"
                data.issue(code, source, "零订单声明冲突")
        if shop.coverage == "缺报":
            data.issue(code, code + ".xlsx", "缺报", "待补件")
    return data
