from datetime import date
from decimal import Decimal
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


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"B3": None}, "编号"),
        ({"C3": None}, "编号"),
        ({"G3": "bad"}, "时间"),
        ({"H3": "-20"}, "负"),
        ({"H3": None}, "金额"),
        ({"I3": "31"}, "不符"),
        ({"F3": "未知"}, "状态"),
        ({"A3": "TB001"}, "店铺"),
        ({"M3": "1"}, "分摊"),
        ({"K3": None}, "时间"),
    ],
)
def test_bad_row_is_located(batch, changes, reason):
    from src.sales import calculate

    edit(batch / "订单/JD001.xlsx", changes)
    r = calculate(batch, DAY)
    assert r.shops["JD001"].paid is None
    assert any(reason in i[2] and i[1].endswith("商品清单 / 3") for i in r.data.issues)


def test_refunds_are_independent_events(batch):
    from src.sales import calculate

    row = ["淘宝", "TB001", "R002", "00001", "成功", "2026-12-27 23:59:59", 30, 8, 38]
    edit(
        batch / "退款.xlsx",
        {},
        [row, row, row[:2] + ["R003"] + row[3:5] + ["2026-12-28 00:00:00", 30, 8, 38]],
    )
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
    assert [book.active[c].value for c in ("A5", "C5", "E5")] == [140, 10, 130]
    assert book["店铺汇总"].max_row == 23
    assert book["有效交易明细"]["C4"].value == "00001"
    assert book["异常记录明细"].max_row == 4
    second = publish(result, tmp_path)
    assert second != path and content == path.read_bytes()


def test_evidenced_margin_rounds_each_line(batch, tmp_path):
    from src.sales import calculate
    from src.report import publish

    r = calculate(batch, DAY)
    assert [s.margin for s in r.platforms.values()] == [40, 12, 10]
    assert r.company.margin == Decimal("62.00")
    assert load_workbook(publish(r, tmp_path)).active["G5"].value == 62
    edit(batch / "成本.xlsx", {"F2": "1.0050", "F3": "1.0050"})
    assert calculate(batch, DAY).shops["TB001"].margin == Decimal("87.98")
    edit(batch / "成本.xlsx", {"F2": None})
    r = calculate(batch, DAY)
    assert r.company.paid == 140 and r.company.margin is None
    assert r.platforms["淘宝"].margin is None
    assert r.platforms["京东"].margin == 12
    assert load_workbook(publish(r, tmp_path)).active["G5"].value == "待核算"


@pytest.mark.parametrize(
    "changes,unsupported",
    [
        ({"D2": 1}, True),
        ({"E2": "是"}, True),
        ({"F2": "否"}, False),
        ({"D2": None}, False),
    ],
)
def test_evidence_limits(batch, changes, unsupported):
    from src.sales import calculate

    edit(batch / "凭据.xlsx", changes)
    r = calculate(batch, DAY)
    assert r.company.margin is None
    assert r.company.paid == 140
    assert any("超出 MVP" in i[2] for i in r.data.issues) == unsupported
    if "F2" in changes:
        assert "TB001" in r.refund_gaps


def test_daily_event_boundaries_and_pending(batch):
    from src.sales import calculate

    shop = batch / "订单/TB001.xlsx"
    # 分三天各自运行，原支付状态变为已退款，部分退款重复投放。
    edit(
        shop,
        {
            **{f"F{i}": "已退款" for i in [2, 3, 4]},
            **{f"G{i}": "2026-12-27 00:00:00" for i in [2, 3, 4]},
            "H2": "555",
            "H4": "555",
            "I2": "600",
            "I3": "600",
            "I4": "600",
        },
    )
    edit(batch / "订单/JD001.xlsx", {"F3": "未付款", "G3": None})
    edit(batch / "订单/PD001.xlsx", {"F4": "未付款取消", "G4": None})
    row = ["淘宝", "TB001", "R002", "00001", "成功", "2026-12-31 00:00:00", 50, 0, 50]
    edit(
        batch / "退款.xlsx",
        {"F2": "2026-12-29 00:00:00", "G2": 100, "I2": 100},
        [row, row, row[:2] + ["R003", "00001", "申请中", None, 20, 0, 20]],
    )
    for day, expected in [(27, 600), (29, -100), (31, -50)]:
        when = DAY.replace(day=day)
        for name in ("交件", "凭据"):
            edit(batch / (name + ".xlsx"), {f"C{i}": when.isoformat() for i in range(2, 22)})
        r = calculate(batch, when)
        assert not r.payment_gaps
        assert r.company.net == expected


def test_unbalanced_report_never_published(batch, tmp_path):
    from src.sales import calculate
    from src.report import publish

    result = calculate(batch, DAY)
    result.company.paid += Decimal("0.01")
    with pytest.raises(ValueError, match="对账"):
        publish(result, tmp_path)
    assert not list((tmp_path / DAY.isoformat()).glob("*.xlsx"))


def test_cli_and_bat_same_results(batch, tmp_path):
    import subprocess
    import sys
    from hashlib import sha256

    def before():
        return {p: sha256(p.read_bytes()).digest() for p in batch.rglob("*.xlsx")}

    initial = before()
    out = tmp_path / "中文 路径"
    args = ["--date", str(DAY), "--input", str(batch), "--output", str(out)]
    calls = [[sys.executable, "-m", "src"], ["cmd.exe", "/d", "/c", "run.bat"]]
    for call in calls:
        proc = subprocess.run(call + args, capture_output=True, timeout=30)
        assert proc.returncode == 0, proc.stderr[-250:]
        assert "130.00" in proc.stdout.decode("utf8")
    files = sorted(out.rglob("*.xlsx"))
    assert len(files) == 2
    for p in files:
        ws = load_workbook(p).active
        assert [ws[k].value for k in ("A5", "C5", "E5", "G5")] == [140, 10, 130, 62]
    assert before() == initial


def test_zero_claim_conflict_is_auditable(batch):
    from src.sales import calculate

    (batch / "订单/TB008.xlsx").unlink()
    edit(batch / "交件.xlsx", {"D9": "零订单", "D2": "零订单"})
    r = calculate(batch, DAY)
    assert r.shops["TB008"].paid == 0
    assert r.shops["TB001"].paid is None
    assert r.company.paid == 35 and r.company.margin is None
    assert any("105" in x[2] and "争议" in x[2] for x in r.data.issues)
    assert any(x[1].startswith("交件.xlsx") for x in r.data.issues)


def test_partial_or_malformed_allocations_not_invented(batch):
    from src.sales import calculate

    edit(batch / "订单/TB001.xlsx", {"M2": 10, "M3": 10, "M4": 10, "N2": 6, "N3": None, "N4": 6})
    r = calculate(batch, DAY)
    assert r.company.paid == 140
    assert r.company.margin is None
    assert any("分摊" in x[2] and "超出 MVP" in x[2] for x in r.data.issues)


def test_bad_files_or_missing_claims_and_recovery(batch, tmp_path):
    from src.sales import calculate
    from src.report import publish

    a, b = batch / "订单/TB001.xlsx", batch / "订单/JD001.xlsx"
    originals = [p.read_bytes() for p in (a, b)]
    a.write_bytes(b"corrupt")
    edit(b, {"H2": "错误表头"})
    partial = publish(calculate(batch, DAY), tmp_path)
    ws = load_workbook(partial).active
    assert ws["F8"].value == 2 and "不完整" in ws["A2"].value
    for p, original in zip([a, b], originals):
        p.write_bytes(original)
    clean = calculate(batch, DAY)
    assert clean.company.net == 130 and clean.company.margin == 62
    assert publish(clean, tmp_path) != partial and partial.is_file()
    (batch / "交件.xlsx").unlink()
    ws = load_workbook(publish(calculate(batch, DAY), tmp_path)).active
    assert "不完整" in ws["A2"].value and ws["A5"].value == 140


def test_payment_id_reused_under_another_order_is_isolated(batch):
    from src.sales import calculate

    path = batch / "订单/JD001.xlsx"
    row = list(load_workbook(path).active.values)[2]
    edit(path, {}, [[row[0], "00002", *row[2:]]])
    r = calculate(batch, DAY)
    assert r.company.paid == 120
    assert "JD001" in r.payment_gaps
    assert any("支付编号" in x[2] for x in r.data.issues)


def test_demo_full_and_repeated_upload(tmp_path):
    from src.sales import calculate
    from src.report import publish

    folder = tmp_path / "demo"
    generate(folder, DAY)
    r = calculate(folder, DAY)
    # 手算各平台 (支付, 商品毛利) 为 (616,376)、(310,202)、(305,200)。
    assert [(s.paid, s.margin) for s in r.platforms.values()] == [(616, 376), (310, 202), (305, 200)]
    assert r.company.orders == 20
    assert (r.company.paid, r.company.refund, r.company.net, r.company.margin) == (1231, 10, 1221, 778)
    path = folder / "订单/TB001.xlsx"
    book = load_workbook(path)
    ws = book.active
    rows = list(ws.values)[1:]
    for n, values in enumerate(reversed(rows[1:] + rows[:1]), 2):
        for j, value in enumerate(values, 1):
            ws.cell(n, j).value = value
    book.save(path)
    shutil.copy(path, path.with_name("TB001-copy.xlsx"))
    r2 = calculate(folder, DAY)
    assert r2.company == r.company
    report = load_workbook(publish(r2, tmp_path))
    assert report.active["B8"].value == 21
    assert report.active["H8"].value == 4


@pytest.mark.parametrize("qty", [0, -1, None, 1.5])
def test_bad_quantity_keeps_sales_not_margin(batch, qty):
    from src.sales import calculate

    edit(batch / "订单/JD001.xlsx", {"E3": qty})
    r = calculate(batch, DAY)
    assert r.company.net == 130 and r.company.margin is None
    assert any("数量" in i[2] for i in r.data.issues)


def test_refund_conflict_and_unverifiable_id(batch):
    from src.sales import calculate

    edit(
        batch / "退款.xlsx",
        {},
        [
            ["淘宝", "TB001", "R001", "00001", "成功", "2026-12-27 10:15:00", 11, 0, 11],
            ["淘宝", "TB001", None, "00001", "成功", "2026-12-27 10:15:00", 30, 0, 30],
        ],
    )
    r = calculate(batch, DAY)
    assert "TB001" in r.refund_gaps
    assert r.shops["TB001"].refund is None and r.company.margin is None
    assert not [e for e in r.entries if e.kind == "退款"]


def test_publish_failure_preserves_previous_version(batch, tmp_path, monkeypatch):
    import os
    from src.report import publish
    from src.sales import calculate

    result = calculate(batch, DAY)
    old = publish(result, tmp_path)
    saved = old.read_bytes()

    def occupied(*args):
        raise PermissionError("locked")

    with monkeypatch.context() as m:
        m.setattr(os, "link", occupied)
        with pytest.raises(PermissionError):
            publish(result, tmp_path)
    assert list(old.parent.iterdir()) == [old]
    assert publish(result, tmp_path).name.endswith("v002.xlsx")
    assert old.read_bytes() == saved


def test_invalid_date_does_not_publish(tmp_path):
    import subprocess
    import sys

    p = subprocess.run(
        [sys.executable, "-m", "src", "--date", "2026-02-31", "--output", str(tmp_path)],
        capture_output=True,
        timeout=20,
    )
    assert p.returncode != 0 and "日期" in p.stderr.decode("utf8")
    assert not list(tmp_path.rglob("*.xlsx"))


def test_prompt_only_uses_verified_aggregates(batch, tmp_path):
    from src.sales import calculate
    from src.report import publish
    from src.prompt import save_prompt

    (batch / "订单/JD001.xlsx").unlink()
    r = calculate(batch, DAY)
    path = publish(r, tmp_path)
    text = save_prompt(path).read_text(encoding="utf-8")
    assert "不完整" in text and "19/20" in text and "110.00" in text and "待核算" in text
    assert "TB001" not in text and "00001" not in text and ".xlsx" not in text
    assert "不得编造" in text and "趋势" in text


def test_cli_prompt_failure_is_nonfatal(batch, tmp_path):
    import subprocess
    import sys

    out = tmp_path / "out"
    args = [sys.executable, "-m", "src", "--date", str(DAY), "--input", str(batch), "--output", str(out)]
    subprocess.run(args, check=True, capture_output=True)
    prompts = list(out.rglob("*.txt"))
    assert len(prompts) == 1
    occupied = prompts[0].with_name(prompts[0].name.replace("v001", "v002"))
    occupied.write_text("原文", encoding="utf-8")
    rerun = subprocess.run(args, capture_output=True, timeout=30)
    assert rerun.returncode == 0 and "提示词" in rerun.stdout.decode("utf8")
    assert len(list(out.rglob("*.xlsx"))) == 2
    assert occupied.read_text(encoding="utf-8") == "原文"


def test_two_consistent_but_disputed_versions_show_difference(batch):
    from src.sales import calculate

    path = batch / "订单/JD001.xlsx"
    edit(path, {"H3": "150", "I3": "150"})
    row = list(load_workbook(path).active.values)[2]
    edit(path, {}, [[*row[:7], "180", "180", *row[9:]]])
    result = calculate(batch, DAY)
    assert result.shops["JD001"].paid is None
    assert sum("差额 30" in i[2] for i in result.data.issues) == 2


def test_refund_cutoff_and_cancellation(batch):
    from src.sales import calculate

    edit(batch / "订单/JD001.xlsx", {"F3": "已取消", "G3": "2026-12-27 23:59:59"})
    edit(batch / "订单/PD001.xlsx", {"G4": "2026/12/28 00:00:00"})
    edit(batch / "退款.xlsx", {"E2": "申请中", "F2": None})
    r = calculate(batch, DAY)
    assert (r.company.paid, r.company.refund, r.company.net) == (125, 0, 125)
    assert r.company.margin is None
    assert any("取消" in x[2] for x in r.data.issues)


def test_subsidy_and_platform_allocations_excluded_from_margin(batch):
    from src.sales import calculate

    path = batch / "订单/TB001.xlsx"
    edit(
        path,
        {
            "H2": "100",
            "H3": "70",
            "H4": "100",
            **{f"I{i}": "178" for i in [2, 3, 4]},
            **{f"J{i}": "8" for i in [2, 3, 4]},
            **{f"M{i}": "20" for i in [2, 3, 4]},
            "N2": "12",
            "N3": "8",
            "N4": "12",
        },
    )
    edit(batch / "凭据.xlsx", {"D2": "10"})
    r = calculate(batch, DAY)
    assert r.platforms["淘宝"].paid == 178 and r.platforms["淘宝"].margin is None
    assert {e.allocation for e in r.entries if e.code == "TB001" and e.kind == "商品"} == {12, 8}


def test_missing_sku_and_refund_split_do_not_remove_known_sales(batch):
    from src.sales import calculate

    edit(batch / "成本.xlsx", {"D4": None})
    edit(batch / "退款.xlsx", {"H2": None})
    r = calculate(batch, DAY)
    assert r.company.net == 130 and r.company.margin is None
    assert {"JD001", "TB001"} <= r.pending


def test_zero_orders_and_empty_exception_tab(batch, tmp_path):
    from src.report import publish
    from src.sales import calculate

    for name in ("TB001", "JD001", "PD001"):
        (batch / f"订单/{name}.xlsx").unlink()
    edit(batch / "交件.xlsx", {"D2": "零订单", "D10": "零订单", "D16": "零订单"})
    book = load_workbook(batch / "退款.xlsx")
    book.active.delete_rows(2)
    book.save(batch / "退款.xlsx")
    r = calculate(batch, DAY)
    assert r.company.net == r.company.margin == 0
    report = load_workbook(publish(r, tmp_path))
    assert report.active["D8"].value == 3
    assert report["异常记录明细"].max_row == 3
    assert report["有效交易明细"].max_row == 3
