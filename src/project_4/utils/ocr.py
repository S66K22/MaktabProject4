import argparse
import base64
import json
import mimetypes
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Default: skips images that already have a .json file
# python your_script.py

# Force re-extraction and overwrite existing .json files
# python your_script.py --overwrite

# Load GEMINI_API_KEY from .env
load_dotenv()

BASE_DIR = Path("src/data/estjt_notices")
MODEL_NAME = "gemini-helium"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
MAX_RETRIES = 4
DELAY_BETWEEN_REQUESTS_SEC = 1.0  # Gentle pacing for free-tier rate limits

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "full_text": {
            "type": "string",
            "description": "Complete extracted Persian text preserving line breaks.",
        },
        "lines": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Each extracted line in reading order.",
        },
    },
    "required": ["full_text", "lines"],
}

SYSTEM_INSTRUCTION = (
    "You are an accurate Persian (Farsi) OCR assistant. "
    "Extract all visible text faithfully in Persian script, preserving "
    "right-to-left reading order, line breaks, Persian numerals, and "
    "half-spaces (ZWNJ)."
)


def create_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from your .env file.")
    return genai.Client(api_key=api_key)


def extract_persian_from_image(client: genai.Client, image_path: Path) -> dict:
    mime_type, _ = mimetypes.guess_type(image_path)
    mime_type = mime_type or "image/jpeg"
    encoded_image = base64.b64encode(image_path.read_bytes()).decode("utf-8")

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            interaction = client.interactions.create(
                model=MODEL_NAME,
                system_instruction=SYSTEM_INSTRUCTION,
                input=[
                    {
                        "type": "image",
                        "mime_type": mime_type,
                        "data": encoded_image,
                    },
                    {
                        "type": "text",
                        "text": "Extract all Persian text from this image into the requested JSON format.",
                    },
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": RESPONSE_SCHEMA,
                },
                store=False,
            )

            raw_json = (interaction.output_text or "").strip()
            return json.loads(raw_json) if raw_json else {"full_text": "", "lines": []}

        except Exception as err:
            err_msg = str(err)
            is_retryable = any(
                code in err_msg
                for code in ("429", "RESOURCE_EXHAUSTED", "500", "503", "UNAVAILABLE")
            )
            if is_retryable and attempt < MAX_RETRIES:
                wait_sec = 2**attempt
                print(
                    f"  Temporary error ({attempt}/{MAX_RETRIES}), retrying in {wait_sec}s..."
                )
                time.sleep(wait_sec)
            else:
                raise


def write_json_atomically(output_path: Path, payload: dict) -> None:
    tmp_path = output_path.with_suffix(".json.tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    tmp_path.replace(output_path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract Persian text from images inside data/img subfolders."
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-read images and overwrite existing JSON files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not BASE_DIR.is_dir():
        raise FileNotFoundError(f"Directory not found: {BASE_DIR.resolve()}")

    subdirs = sorted(p for p in BASE_DIR.iterdir() if p.is_dir())
    if not subdirs:
        print(f"No subdirectories found inside {BASE_DIR}.")
        return

    client = None  # Only initialize if at least one image needs processing
    processed = 0
    skipped = 0
    failed = []

    for folder in subdirs:
        images = sorted(
            p
            for p in folder.iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )

        if not images:
            print(f"[SKIP] {folder.name}: no image found")
            skipped += 1
            continue

        for image_path in images:
            output_path = image_path.with_suffix(".json")

            if output_path.is_file() and not args.overwrite:
                print(f"[SKIP] {output_path}: JSON already exists")
                skipped += 1
                continue

            if client is None:
                client = create_client()

            action = "OVERWRITE" if output_path.is_file() else "READ"
            print(f"[{action}] {image_path}")
            try:
                extracted_data = extract_persian_from_image(client, image_path)
                result = {
                    "source_file": image_path.name,
                    "folder": folder.name,
                    "model": MODEL_NAME,
                    "data": extracted_data,
                }
                write_json_atomically(output_path, result)

                print(f"[DONE] Saved -> {output_path}")
                processed += 1
                time.sleep(DELAY_BETWEEN_REQUESTS_SEC)

            except Exception as err:
                print(f"[FAIL] {image_path}: {err}")
                failed.append((str(image_path), str(err)))

    print(
        f"\nFinished. Processed: {processed}, Skipped: {skipped}, Failed: {len(failed)}"
    )
    if failed:
        print("Failed files:")
        for path, msg in failed:
            print(f"  - {path}: {msg}")


if __name__ == "__main__":
    main()
