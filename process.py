import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import List, Optional

TELUGU_CHAR_PATTERN = re.compile(r"[\u0C00-\u0C7F]+")


def extract_pdf_text(path: Path) -> str:
    """
    Extract text from PDF using pypdf.
    Install if needed: pip install pypdf
    """
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency 'pypdf'. Install with: pip install pypdf"
        ) from exc

    reader = PdfReader(str(path))
    text_chunks: List[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text:
            text_chunks.append(text)
    return "\n".join(text_chunks)


def extract_jp2_text(path: Path, tesseract_cmd: Optional[str] = None) -> str:
    """
    Extract text from JP2 image using Tesseract OCR.
    Install requirements:
      pip install pillow pytesseract
    Also install Tesseract OCR app on your system.
    """
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency 'Pillow'. Install with: pip install pillow"
        ) from exc

    try:
        import pytesseract
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency 'pytesseract'. Install with: pip install pytesseract"
        ) from exc

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    try:
        with Image.open(path) as image:
            # Telugu OCR language pack: 'tel'
            text = pytesseract.image_to_string(image, lang="tel")
        return text or ""
    except Exception as exc:
        raise RuntimeError(
            f"JP2 OCR failed for {path.name}. Ensure Tesseract is installed "
            "and Telugu language data is available."
        ) from exc


def flatten_json(value, parent_key: str = "") -> List[str]:
    lines: List[str] = []
    if isinstance(value, dict):
        for key, val in value.items():
            new_key = f"{parent_key}.{key}" if parent_key else str(key)
            lines.extend(flatten_json(val, new_key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            new_key = f"{parent_key}[{index}]"
            lines.extend(flatten_json(item, new_key))
    else:
        if parent_key:
            lines.append(f"{parent_key}: {value}")
        else:
            lines.append(str(value))
    return lines


def read_json_lines(path: Path) -> List[str]:
    with path.open("r", encoding="utf-8", errors="replace") as file:
        data = json.load(file)
    return flatten_json(data)


def read_csv_lines(path: Path) -> List[str]:
    lines: List[str] = []
    with path.open("r", encoding="utf-8", errors="replace", newline="") as file:
        reader = csv.reader(file)
        for row in reader:
            cleaned = " | ".join(col.strip() for col in row if col is not None)
            if cleaned:
                lines.append(cleaned)
    return lines


def read_text_lines(path: Path) -> List[str]:
    with path.open("r", encoding="utf-8", errors="replace") as file:
        return [line.strip() for line in file if line.strip()]


def keep_telugu_only(lines: List[str]) -> List[str]:
    """
    Keep only Telugu Unicode block characters from any input lines.
    Removes English letters, numbers, and other symbols.
    """
    cleaned_lines: List[str] = []
    for raw in lines:
        chunks = TELUGU_CHAR_PATTERN.findall(raw)
        cleaned = " ".join(chunks).strip()
        if cleaned:
            cleaned_lines.append(cleaned)
    return cleaned_lines


def pdf_to_telugu_lines(text: str) -> List[str]:
    lines: List[str] = []
    for raw in text.splitlines():
        chunks = TELUGU_CHAR_PATTERN.findall(raw)
        cleaned = " ".join(chunks).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


def number_lines(lines: List[str]) -> List[str]:
    return [f"{index}. {line}" for index, line in enumerate(lines, start=1)]


def convert_file(
    input_path: Path, output_path: Path, tesseract_cmd: Optional[str] = None
) -> int:
    suffix = input_path.suffix.lower()

    if suffix == ".pdf":
        raw_text = extract_pdf_text(input_path)
        content_lines = pdf_to_telugu_lines(raw_text)
    elif suffix == ".json":
        content_lines = read_json_lines(input_path)
    elif suffix == ".csv":
        content_lines = read_csv_lines(input_path)
    elif suffix == ".jp2":
        raw_text = extract_jp2_text(input_path, tesseract_cmd=tesseract_cmd)
        content_lines = raw_text.splitlines()
    elif suffix in {".utf8", ".txt"}:
        content_lines = read_text_lines(input_path)
    else:
        raise ValueError(
            f"Unsupported file type: {input_path.name}. "
            "Supported: .pdf, .json, .csv, .jp2, .utf8, .txt"
        )

    # Apply Telugu-only filtering for all file types.
    telugu_only_lines = keep_telugu_only(content_lines)
    numbered = number_lines(telugu_only_lines)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        file.write("\n".join(numbered))
        if numbered:
            file.write("\n")
    return len(numbered)


def gather_input_files(path: Path) -> List[Path]:
    supported = {".pdf", ".json", ".csv", ".jp2", ".utf8", ".txt"}
    if path.is_file():
        return [path]
    if path.is_dir():
        return sorted(
            [p for p in path.iterdir() if p.is_file() and p.suffix.lower() in supported]
        )
    raise FileNotFoundError(f"Input path not found: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Convert PDF/JSON/CSV/JP2/UTF8/TXT files to TXT with serial-numbered lines. "
            "Output is Telugu-only for all file types."
        )
    )
    parser.add_argument(
        "input",
        help="Input file or directory path",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default="converted_txt",
        help="Output directory (default: converted_txt)",
    )
    parser.add_argument(
        "--tesseract-cmd",
        default=None,
        help=(
            "Optional full path to tesseract executable "
            "(example: C:\\Program Files\\Tesseract-OCR\\tesseract.exe)"
        ),
    )
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()

    try:
        files = gather_input_files(input_path)
    except Exception as exc:
        print(f"Error: {exc}")
        sys.exit(1)

    if not files:
        print("No supported files found to convert.")
        sys.exit(0)

    total = 0
    success = 0
    print(f"Starting conversion for {len(files)} file(s)...")
    for file_path in files:
        output_path = output_dir / f"{file_path.stem}.txt"
        try:
            line_count = convert_file(
                file_path, output_path, tesseract_cmd=args.tesseract_cmd
            )
            print(f"[OK] {file_path.name} -> {output_path.name} ({line_count} lines)")
            success += 1
            total += line_count
        except Exception as exc:
            print(f"[FAIL] {file_path.name}: {exc}")

    print(
        f"Finished. Converted {success}/{len(files)} files. "
        f"Total output lines: {total}"
    )


if __name__ == "__main__":
    main()