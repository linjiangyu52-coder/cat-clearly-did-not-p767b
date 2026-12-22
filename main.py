#!/usr/bin/env python3
"""The Raincoat Alibi.

Entry for the make.fun competition "The Cat Clearly Did Not Knock Over
That Mug".

The picture: a round grey British Shorthair sits primly on a kitchen
counter in a tiny yellow raincoat, hood down, huge amber eyes glancing
away in its most convincing innocent face. Beside it, a red coffee mug
lies on its side in a spreading spill, and a trail of wet coffee paw
prints leads from the puddle straight to the cat's neatly placed paws.
There is even one coffee droplet on the raincoat. The cat, clearly,
did not knock over that mug. It was dressed for the weather.

This program validates the bundled picture (picture.jpg, a square
1024x1024 JPEG of at most 1 MiB) by parsing its JPEG markers with the
standard library only, then writes it to /output/entry.png.
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "picture.jpg")
OUTPUT = "/output/entry.png"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1024 * 1024  # 1 MiB

# Start-of-frame markers that carry the image dimensions.
SOF_MARKERS = {
    0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
}
# Markers with no length field / payload.
STANDALONE_MARKERS = {0x01} | set(range(0xD0, 0xD8))


class PictureError(ValueError):
    """Raised when the bundled picture fails validation."""


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) by walking the JPEG marker segments."""
    if len(data) < 4 or data[0:2] != b"\xff\xd8":
        raise PictureError("picture is not a JPEG (missing SOI marker)")
    if data[-2:] != b"\xff\xd9":
        raise PictureError("picture is truncated (missing EOI marker)")

    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise PictureError(f"expected marker at offset {pos}")
        marker = data[pos + 1]
        # Skip padding 0xFF bytes before the real marker code.
        while marker == 0xFF and pos + 2 < len(data):
            pos += 1
            marker = data[pos + 1]
        if marker in STANDALONE_MARKERS:
            pos += 2
            continue
        if marker == 0xDA:  # start of scan: header data ends here
            break
        (segment_length,) = struct.unpack(">H", data[pos + 2:pos + 4])
        if segment_length < 2 or pos + 2 + segment_length > len(data):
            raise PictureError(f"bad segment length at offset {pos}")
        if marker in SOF_MARKERS:
            payload = data[pos + 4:pos + 2 + segment_length]
            if len(payload) < 5:
                raise PictureError("start-of-frame segment too short")
            height, width = struct.unpack(">HH", payload[1:5])
            return width, height
        pos += 2 + segment_length
    raise PictureError("no start-of-frame segment found")


def load_validated_picture(path: str) -> bytes:
    """Read the picture and check size and dimensions against the rules."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        raise PictureError(f"cannot read picture {path}: {exc}") from exc
    if not data:
        raise PictureError("picture is empty")
    if len(data) > MAX_BYTES:
        raise PictureError(
            f"picture is {len(data)} bytes, over the {MAX_BYTES}-byte limit"
        )
    width, height = jpeg_dimensions(data)
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        raise PictureError(
            f"picture is {width}x{height}, expected "
            f"{EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
        )
    return data


def write_output(data: bytes, destination: str = OUTPUT) -> None:
    """Write the picture atomically so a partial file is never left behind."""
    directory = os.path.dirname(destination)
    os.makedirs(directory, exist_ok=True)
    temporary = destination + ".tmp"
    with open(temporary, "wb") as handle:
        handle.write(data)
    os.replace(temporary, destination)
    written = os.path.getsize(destination)
    if written != len(data):
        raise PictureError(
            f"wrote {written} bytes to {destination}, expected {len(data)}"
        )


def main() -> int:
    try:
        data = load_validated_picture(SOURCE)
        write_output(data)
    except (PictureError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"The Raincoat Alibi: wrote {OUTPUT} "
        f"({EXPECTED_WIDTH}x{EXPECTED_HEIGHT} JPEG, {len(data)} bytes). "
        "The cat was dressed for the weather. Case closed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
