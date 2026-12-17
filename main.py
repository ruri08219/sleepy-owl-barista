#!/usr/bin/env python3
"""Brewed to Perfection: A Sleepy Owl Barista's First Latte Art entry.

Writes the AI-generated picture carried in this repo (owl.png: a tiny,
sleepy owl barista in a cafe apron, one eye half-shut, pouring steamed
milk into a ceramic mug to reveal a hilariously crooked heart) to
/output/entry.png, after verifying it against the competition gate:
a whole PNG, at most 1 MiB (1,048,576 bytes) and at most 1024 by 1024
pixels.

Checks before the copy:
  * PNG signature present and IHDR is the first chunk (length 13),
    with width/height read from the IHDR data.
  * Every chunk in the stream is bounds-checked and its stored CRC
    is compared with zlib.crc32 over chunk type + data.
  * The stream must end exactly with a zero-length IEND chunk, with
    no trailing bytes: a truncated file is not a whole PNG.
  * Byte-size and dimension caps enforced.

Check after the copy:
  * /output/entry.png is re-read; its bytes and sha256 must match the
    source exactly (byte-identical round trip).

Standard library only. Run: python3 main.py
"""

import hashlib
import os
import struct
import sys
import zlib

SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "owl.png")
OUTPUT_DIR = "/output"
OUTPUT_PATH = os.path.join(OUTPUT_DIR, "entry.png")
MAX_BYTES = 1_048_576
MAX_DIMENSION = 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def chunk_header(data, offset):
    """Return (length, chunk_type) for the chunk starting at offset."""
    if offset + 8 > len(data):
        raise ValueError("truncated PNG: chunk header cut off at %d" % offset)
    (length,) = struct.unpack(">I", data[offset:offset + 4])
    chunk_type = data[offset + 4:offset + 8]
    if offset + 12 + length > len(data):
        raise ValueError(
            "truncated PNG: %s chunk overruns file at %d"
            % (chunk_type.decode("latin-1"), offset)
        )
    return length, chunk_type


def check_crc(data, offset, length, chunk_type):
    """Compare the chunk's stored CRC with crc32(type + data)."""
    data_end = offset + 8 + length
    (stored,) = struct.unpack(">I", data[data_end:data_end + 4])
    computed = zlib.crc32(chunk_type)
    computed = zlib.crc32(data[offset + 8:data_end], computed)
    if stored != computed:
        raise ValueError(
            "corrupt PNG: %s CRC mismatch (stored %08x, computed %08x)"
            % (chunk_type.decode("latin-1"), stored, computed)
        )


def validate_png(data):
    """Validate the whole PNG; return (width, height, chunk_count)."""
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG file: bad signature")
    if len(data) < 33:
        raise ValueError("not a PNG file: too short for IHDR")

    length, chunk_type = chunk_header(data, 8)
    if chunk_type != b"IHDR":
        raise ValueError("not a PNG file: first chunk is not IHDR")
    if length != 13:
        raise ValueError("not a PNG file: IHDR length %d, expected 13" % length)
    check_crc(data, 8, length, chunk_type)
    width, height = struct.unpack(">II", data[16:24])

    offset = 8
    chunk_count = 0
    saw_iend = False
    while offset < len(data):
        length, chunk_type = chunk_header(data, offset)
        check_crc(data, offset, length, chunk_type)
        chunk_count += 1
        offset += 12 + length
        if chunk_type == b"IEND":
            if length != 0:
                raise ValueError("not a PNG file: IEND has %d bytes" % length)
            saw_iend = True
            break
    if not saw_iend:
        raise ValueError("not a PNG file: missing IEND (truncated file)")
    if offset != len(data):
        raise ValueError("not a PNG file: trailing bytes after IEND")
    return width, height, chunk_count


def main():
    with open(SOURCE, "rb") as handle:
        data = handle.read()
    width, height, chunk_count = validate_png(data)
    size = len(data)
    digest = hashlib.sha256(data).hexdigest()
    print(
        "owl.png: %dx%d, %d bytes, %d chunks, sha256 %s"
        % (width, height, size, chunk_count, digest)
    )
    if size > MAX_BYTES:
        raise SystemExit("entry too large: %d bytes > %d" % (size, MAX_BYTES))
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise SystemExit(
            "entry too big: %dx%d exceeds %dx%d"
            % (width, height, MAX_DIMENSION, MAX_DIMENSION)
        )
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(OUTPUT_PATH, "wb") as handle:
        handle.write(data)
    with open(OUTPUT_PATH, "rb") as handle:
        written = handle.read()
    if written != data or hashlib.sha256(written).hexdigest() != digest:
        raise SystemExit("output mismatch: %s differs from owl.png" % OUTPUT_PATH)
    print(
        "wrote %s: %dx%d, %d bytes, sha256 %s (byte-identical to owl.png)"
        % (OUTPUT_PATH, width, height, size, digest)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
