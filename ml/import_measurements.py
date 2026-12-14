"""Import the measured workbook and apply a two-point buffer correction."""
import argparse
import csv
import json
import math
import posixpath
import re
import zipfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree


NAMESPACE = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "relationships": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "package": "http://schemas.openxmlformats.org/package/2006/relationships",
}
EXPECTED_PH = {"F004": 4.0, "F007": 7.0}
REQUIRED_COLUMNS = {
    "id", "received_at", "sample_id", "operator_id", "baseline_ph",
    "temperature_c", "moisture_pct", "stabilization_time_s",
}
RECORD_COLUMNS = [
    "sample_id", "operator_id", "measured_at", "baseline_ph",
    "temperature_c", "moisture_pct", "stabilization_time_s",
    "is_buffer", "source_record_id", "sensor_ph_group",
]
SAMPLE_COLUMNS = ["sample_id", "reference_ph", "ph_source", "is_buffer", "note"]
LABELED_COLUMNS = RECORD_COLUMNS + ["reference_ph", "ph_source", "ph_group"]


def _read_xlsx_rows(path):
    with zipfile.ZipFile(path) as workbook:
        workbook_xml = ElementTree.fromstring(workbook.read("xl/workbook.xml"))
        relationships_xml = ElementTree.fromstring(
            workbook.read("xl/_rels/workbook.xml.rels")
        )
        relationships = {
            relationship.attrib["Id"]: relationship.attrib["Target"]
            for relationship in relationships_xml.findall("package:Relationship", NAMESPACE)
        }
        sheets = workbook_xml.findall("main:sheets/main:sheet", NAMESPACE)
        if not sheets:
            raise ValueError("Workbook không có sheet.")
        sheet = next((item for item in sheets if item.attrib["name"] == "Sheet1"), sheets[0])
        target = relationships[sheet.attrib[f"{{{NAMESPACE['relationships']}}}id"]]
        if target.startswith("/"):
            sheet_path = target.lstrip("/")
        else:
            sheet_path = posixpath.normpath(posixpath.join("xl", target))

        shared_strings = []
        if "xl/sharedStrings.xml" in workbook.namelist():
            strings_xml = ElementTree.fromstring(workbook.read("xl/sharedStrings.xml"))
            shared_strings = [
                "".join(text.text or "" for text in item.findall(".//main:t", NAMESPACE))
                for item in strings_xml.findall("main:si", NAMESPACE)
            ]

        sheet_xml = ElementTree.fromstring(workbook.read(sheet_path))
        rows = []
        for row in sheet_xml.findall(".//main:sheetData/main:row", NAMESPACE):
            values = {}
            for cell in row.findall("main:c", NAMESPACE):
                match = re.match(r"([A-Z]+)", cell.attrib["r"])
                if not match:
                    continue
                column = 0
                for letter in match.group(1):
                    column = column * 26 + ord(letter) - ord("A") + 1
                cell_type = cell.attrib.get("t")
                if cell_type == "inlineStr":
                    value = "".join(
                        text.text or "" for text in cell.findall(".//main:t", NAMESPACE)
                    )
                else:
                    raw = cell.find("main:v", NAMESPACE)
                    value = "" if raw is None else raw.text
                    if cell_type == "s" and value:
                        value = shared_strings[int(value)]
                values[column] = value
            rows.append(values)

    if not rows:
        raise ValueError("Workbook không có dữ liệu.")
    headers = [rows[0].get(index, "") for index in range(1, max(rows[0]) + 1)]
    missing = REQUIRED_COLUMNS.difference(headers)
    if missing:
        raise ValueError(f"Workbook thiếu cột bắt buộc: {', '.join(sorted(missing))}")
    return [
        {header: row.get(index + 1, "") for index, header in enumerate(headers)}
        for row in rows[1:]
        if any(value not in ("", None) for value in row.values())
    ]


def _number(row, column):
    try:
        value = float(row[column])
    except (TypeError, ValueError) as error:
        raise ValueError(f"Giá trị không hợp lệ ở cột {column}: {row[column]!r}") from error
    if not math.isfinite(value):
        raise ValueError(f"Giá trị không hữu hạn ở cột {column}: {row[column]!r}")
    return value


def _ph_group(ph):
    if ph < 6.5:
        return "axit"
    if ph <= 7.5:
        return "gần trung tính"
    return "kiềm"


def _write_csv(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as output:
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _merge_registered_samples(path, calibrated_samples):
    with Path(path).open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not {"sample_id", "reference_ph"}.issubset(reader.fieldnames):
            raise ValueError("CSV mẫu đăng ký cần có cột sample_id và reference_ph.")
        registered_rows = list(reader)
        columns = reader.fieldnames

    registered_ids = [row["sample_id"] for row in registered_rows]
    if len(registered_ids) != len(set(registered_ids)):
        raise ValueError("CSV mẫu đăng ký có sample_id bị trùng.")
    if "ph_source" not in columns:
        columns.append("ph_source")
    calibrated_by_id = {row["sample_id"]: row for row in calibrated_samples}
    if set(registered_ids) != set(calibrated_by_id):
        raise ValueError(
            "Danh sách sample_id trong CSV đăng ký không khớp workbook đo."
        )

    merged = []
    for row in registered_rows:
        merged_row = dict(row)
        merged_row["reference_ph"] = _number(row, "reference_ph")
        if not 0 <= merged_row["reference_ph"] <= 14:
            raise ValueError(
                f"reference_ph ngoài khoảng 0–14 cho mẫu {row['sample_id']}."
            )
        ph_source = (row.get("ph_source") or "declared").strip().lower()
        if ph_source not in {"buffer", "reference_meter", "declared"}:
            raise ValueError(
                f"Nguồn pH không hợp lệ cho mẫu {row['sample_id']}: {ph_source!r}."
            )
        merged_row["ph_source"] = ph_source
        merged.append(merged_row)
    return merged, columns


def main():
    parser = argparse.ArgumentParser(
        description="Import maudo.xlsx and calibrate measured pH with F004/F007."
    )
    parser.add_argument("--input", required=True, help="Đường dẫn workbook .xlsx")
    parser.add_argument("--out", default="ml/data/measured", help="Thư mục xuất dữ liệu")
    parser.add_argument(
        "--registered-samples",
        help="CSV mẫu đăng ký; giữ pH tham chiếu và nguồn nhãn đã ghi nhận",
    )
    args = parser.parse_args()

    source_rows = _read_xlsx_rows(Path(args.input))
    sample_ids = {row["sample_id"] for row in source_rows}
    if not set(EXPECTED_PH).issubset(sample_ids):
        raise ValueError("Workbook cần có cả hai mẫu đệm F004 và F007.")
    if not all(re.fullmatch(r"D\d{3}", sample_id) for sample_id in sample_ids - set(EXPECTED_PH)):
        raise ValueError("Chỉ chấp nhận các mẫu đệm F004/F007 và mẫu đất dạng D###.")

    buffers = defaultdict(list)
    measurements = defaultdict(list)
    for row in source_rows:
        if row["sample_id"] in EXPECTED_PH:
            buffers[row["sample_id"]].append(_number(row, "baseline_ph"))
        else:
            measurements[row["sample_id"]].append(row)

    buffer_means = {
        sample_id: sum(values) / len(values)
        for sample_id, values in buffers.items()
    }
    denominator = buffer_means["F007"] - buffer_means["F004"]
    if denominator == 0:
        raise ValueError("Hai dung dịch đệm có cùng baseline_ph; không thể hiệu chuẩn.")
    slope = (EXPECTED_PH["F007"] - EXPECTED_PH["F004"]) / denominator
    intercept = EXPECTED_PH["F004"] - slope * buffer_means["F004"]
    calibration = {
        "method": "two_point_linear_calibration",
        "buffer_reference_ph": EXPECTED_PH,
        "buffer_mean_baseline_ph": buffer_means,
        "slope": slope,
        "intercept": intercept,
        "warning": (
            "Nếu không truyền --registered-samples, nhãn mẫu đất được suy ra từ "
            "baseline_ph sau hiệu chuẩn, không phải pH tham chiếu độc lập."
        ),
    }

    sample_labels = {}
    for sample_id, rows in measurements.items():
        mean_baseline = sum(_number(row, "baseline_ph") for row in rows) / len(rows)
        sample_labels[sample_id] = slope * mean_baseline + intercept
    sample_labels.update(EXPECTED_PH)

    samples = []
    for sample_id in sorted(sample_ids):
        is_buffer = int(sample_id in EXPECTED_PH)
        ph_source = "buffer" if is_buffer else "two_point_calibration"
        note = (
            "Dung dịch đệm pH 4" if sample_id == "F004" else
            "Dung dịch đệm pH 7" if sample_id == "F007" else
            "pH tham chiếu là trung bình baseline_ph sau hiệu chuẩn hai điểm."
        )
        reference_ph = sample_labels[sample_id]
        samples.append({
            "sample_id": sample_id,
            "reference_ph": round(reference_ph, 4),
            "ph_source": ph_source,
            "is_buffer": is_buffer,
            "note": note,
        })

    sample_columns = SAMPLE_COLUMNS
    if args.registered_samples:
        samples, sample_columns = _merge_registered_samples(
            args.registered_samples, samples
        )
    samples_by_id = {sample["sample_id"]: sample for sample in samples}

    records = []
    labeled = []
    for row in source_rows:
        sample_id = row["sample_id"]
        is_buffer = int(sample_id in EXPECTED_PH)
        registered_sample = samples_by_id[sample_id]
        reference_ph = registered_sample["reference_ph"]
        record = {
            "sample_id": sample_id,
            "operator_id": row["operator_id"],
            "measured_at": row["received_at"],
            "baseline_ph": _number(row, "baseline_ph"),
            "temperature_c": _number(row, "temperature_c"),
            "moisture_pct": _number(row, "moisture_pct"),
            "stabilization_time_s": _number(row, "stabilization_time_s"),
            "is_buffer": is_buffer,
            "source_record_id": row["id"],
            "sensor_ph_group": row.get("ph_group", ""),
        }
        records.append(record)
        labeled.append({
            **record,
            "reference_ph": round(reference_ph, 4),
            "ph_source": registered_sample["ph_source"],
            "ph_group": _ph_group(reference_ph),
        })

    output = Path(args.out)
    output.mkdir(parents=True, exist_ok=True)
    _write_csv(output / "records.csv", RECORD_COLUMNS, records)
    _write_csv(output / "samples.csv", sample_columns, samples)
    _write_csv(output / "labeled.csv", LABELED_COLUMNS, labeled)
    (output / "calibration.json").write_text(
        json.dumps(calibration, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Xuất {len(records)} lượt đo, {len(sample_ids)} mẫu "
        f"({len(measurements)} mẫu đất) vào {output}"
    )
    print(
        f"Đệm F004: baseline trung bình {buffer_means['F004']:.4f} -> pH 4; "
        f"F007: {buffer_means['F007']:.4f} -> pH 7"
    )


if __name__ == "__main__":
    main()
