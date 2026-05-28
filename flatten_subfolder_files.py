import argparse
import shutil
from pathlib import Path


def unique_path(path: Path) -> Path:
    """
    Create a unique file path if target already exists.
    Example: book.txt -> book_1.txt -> book_2.txt
    """
    if not path.exists():
        return path

    stem = path.stem
    suffix = path.suffix
    index = 1
    while True:
        candidate = path.with_name(f"{stem}_{index}{suffix}")
        if not candidate.exists():
            return candidate
        index += 1


def flatten_files(
    input_root: Path, output_dir: Path, move_files: bool = False, in_place: bool = False
) -> int:
    """
    For each file found under nested subfolders, copy/move it to output_dir
    with the file name set to the immediate parent folder name.
    """
    if not input_root.exists() or not input_root.is_dir():
        raise FileNotFoundError(f"Input folder not found: {input_root}")

    output_dir.mkdir(parents=True, exist_ok=True)
    processed = 0

    all_files = sorted([p for p in input_root.rglob("*") if p.is_file()])
    for file_path in all_files:
        if not file_path.is_file():
            continue
        # Skip files already inside output folder.
        if not in_place and output_dir in file_path.parents:
            continue
        # Skip files directly in the input root; process subfolder files only.
        if file_path.parent == input_root:
            continue

        parent_folder_name = file_path.parent.name
        extension = file_path.suffix
        target_name = f"{parent_folder_name}{extension}"
        target_path = unique_path(output_dir / target_name)

        if move_files:
            shutil.move(str(file_path), str(target_path))
            action = "MOVED"
        else:
            shutil.copy2(file_path, target_path)
            action = "COPIED"

        processed += 1
        print(f"[{action}] {file_path} -> {target_path}")

    # If moving files, clean up now-empty subfolders.
    if move_files:
        all_dirs = sorted(
            [p for p in input_root.rglob("*") if p.is_dir()],
            key=lambda p: len(p.parts),
            reverse=True,
        )
        for dir_path in all_dirs:
            if dir_path == input_root:
                continue
            if not any(dir_path.iterdir()):
                dir_path.rmdir()
                print(f"[DELETED EMPTY FOLDER] {dir_path}")

    return processed


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Flatten files from nested subfolders into one folder. "
            "Each output file is renamed to its immediate parent folder name."
        )
    )
    parser.add_argument(
        "input_folder",
        nargs="?",
        default=".",
        help="Root folder that contains subfolders (default: current folder)",
    )
    parser.add_argument(
        "-o",
        "--output-folder",
        default="all_files_out",
        help="Output folder for flattened files (default: all_files_out)",
    )
    parser.add_argument(
        "--move",
        action="store_true",
        help="Move files instead of copying them",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Flatten into input folder itself (moves files to root input folder)",
    )
    args = parser.parse_args()

    input_root = Path(args.input_folder).expanduser().resolve()
    output_dir = input_root if args.in_place else Path(args.output_folder).expanduser().resolve()

    total = flatten_files(
        input_root,
        output_dir,
        move_files=args.move,
        in_place=args.in_place,
    )
    print(f"\nDone. Total files processed: {total}")
    print(f"Output folder: {output_dir}")


if __name__ == "__main__":
    main()
