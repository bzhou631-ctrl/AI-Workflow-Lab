from datetime import date
from decimal import Decimal
from pathlib import Path
import shutil

import pytest
from openpyxl import load_workbook

from src.samples import generate

DAY = date(2026, 12, 27)


@pytest.fixture(scope="session")
def baseline(tmp_path_factory):
    folder = tmp_path_factory.mktemp("fixtures") / "check"
    generate(folder, DAY, "check")
    return folder


@pytest.fixture()
def batch(tmp_path, baseline):
    return shutil.copytree(baseline, tmp_path / "模拟 输入")


def test_sample_pack(batch):
    files = list((batch / "订单").glob("*.xlsx"))
    assert len(files) == 20
    assert [sum(p.stem.startswith(x) for p in files) for x in ("TB", "JD", "PD")] == [8, 6, 6]
    assert load_workbook(batch / "订单/TB001.xlsx").active["B2"].value == "00001"
    assert load_workbook(batch / "订单/PD001.xlsx")["订单商品"]["H4"].value == 1500
    with pytest.raises(FileExistsError):
        generate(batch, DAY, "check")


def test_three_formats_and_coverage(batch):
    from src.intake import read_batch
    data = read_batch(batch, DAY)
    assert data.files == 20 and len(data.shops) == 20
    assert len(data.lines) == 5
    assert {x["item"] for x in data.lines} == {60, 40, 20, 15}
    assert {x["at"].date() for x in data.lines} == {DAY}
    assert {x["order"] for x in data.lines} == {"00001"}
    assert "PD001.xlsx / 订单商品 / 4" in {x["source"] for x in data.lines}
    (batch / "订单/TB008.xlsx").unlink()
    shutil.copy(batch / "订单/TB001.xlsx", batch / "订单/TB001-copy.xlsx")
    (batch / "订单/JD002.xlsx").write_bytes(b"bad")
    data = read_batch(batch, DAY)
    assert data.files == 20
    assert data.shops["TB008"].coverage == "缺报"
    assert data.shops["JD002"].coverage == "读取失败"
    assert data.shops["PD006"].coverage == "空表"


def test_order_totals_and_exact_duplicates(batch):
    from src.sales import calculate
    result = calculate(batch, DAY)
    assert result.company.paid == Decimal("140")
    assert result.company.orders == 3
    assert result.platforms["淘宝"].paid == 105
    assert len([e for e in result.entries if e.kind == "商品"]) == 4
    assert sum(i[3] == "重复" for i in result.data.issues) == 1
    assert result.data.issues[0][4] == "TB001.xlsx / 订单明细 / 2"


def edit(path, changes, append=()):
    book = load_workbook(path)
    sheet = book.active
    for cell, value in changes.items():
        sheet[cell].value = value
    for row in append:
        sheet.append(row)
    book.save(path)


def test_disputed_order_cannot_leak_order_total(batch):
    from src.sales import calculate
    edit(batch / "订单/TB001.xlsx", {"H4": "90"})
    r = calculate(batch, DAY)
    assert r.shops["TB001"].paid is None
    assert r.company.paid == 35
    assert any("差额 30" in i[2] for i in r.data.issues)
    assert len({i[1] for i in r.data.issues if i[0] == "TB001"}) >= 3


@pytest.mark.parametrize("changes,reason", [
    ({"B3": None}, "编号"), ({"C3": None}, "编号"), ({"G3": "bad"}, "时间"),
    ({"H3": "-20"}, "负"), ({"H3": None}, "金额"), ({"I3": "31"}, "不符"),
    ({"F3": "未知"}, "状态"), ({"A3": "TB001"}, "店铺"),
    ({"M3": "1"}, "分摊"), ({"K3": None}, "时间"),
])
def test_bad_row_is_located(batch, changes, reason):
    from src.sales import calculate
    edit(batch / "订单/JD001.xlsx", changes)
    r = calculate(batch, DAY)
    assert r.shops["JD001"].paid is None
    assert any(reason in i[2] and i[1].endswith("商品清单 / 3") for i in r.data.issues)


def test_refunds_are_independent_events(batch):
    from src.sales import calculate
    row = ["淘宝", "TB001", "R002", "00001", "成功", "2026-12-27 23:59:59", 30, 8, 38]
    edit(batch / "退款.xlsx", {}, [row, row, row[:2] + ["R003"] + row[3:5] + ["2026-12-28 00:00:00", 30, 8, 38]])
    r = calculate(batch, DAY)
    assert (r.company.paid, r.company.refund, r.company.net) == (140, 48, 92)
    assert r.platforms["淘宝"].net == 57
    assert sum(i[3] == "重复" for i in r.data.issues) == 2


def test_missing_refund_evidence_and_unlinked_refund(batch):
    from src.sales import calculate
    edit(batch / "退款.xlsx", {"D2": "unknown", "G2": 180, "I2": 180})
    r = calculate(batch, DAY)
    assert r.company.net == -40
    assert any("原单" in i[2] for i in r.data.issues)
    (batch / "退款.xlsx").unlink()
    r = calculate(batch, DAY)
    assert r.company.refund is None and r.company.net is None
    assert r.company.paid == 140


def test_excel_report_and_safe_version(batch, tmp_path):
    from src.report import publish
    from src.sales import calculate
    result = calculate(batch, DAY)
    path = publish(result, tmp_path)
    assert path.name == "销售日报_2026-12-27_v001.xlsx"
    content = path.read_bytes()
    book = load_workbook(path)
    assert book.sheetnames == ["经营日报", "店铺汇总", "有效交易明细", "异常记录明细"]
    assert all(s.freeze_panes for s in book)
    assert [book.active[c].value for c in ("A5","C5","E5")] == [140,10,130]
    assert book["店铺汇总"].max_row == 23
    assert book["有效交易明细"]["C4"].value == "00001"
    assert book["异常记录明细"].max_row == 4
    second = publish(result, tmp_path)
    assert second != path and content == path.read_bytes()
