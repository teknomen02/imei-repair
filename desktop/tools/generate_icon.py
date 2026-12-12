from __future__ import annotations

from pathlib import Path
import struct


SIZE = 64
SCALE = 4
HIRES = SIZE * SCALE


def rounded_rect_contains(x: float, y: float, x0: float, y0: float, x1: float, y1: float, radius: float) -> bool:
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = min(max(x, x0 + radius), x1 - radius)
    cy = min(max(y, y0 + radius), y1 - radius)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius**2


def blend(base: tuple[int, int, int], overlay: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    return tuple(round(first * (1 - amount) + second * amount) for first, second in zip(base, overlay))


def point_in_polygon(x: float, y: float, points: tuple[tuple[int, int], ...]) -> bool:
    inside = False
    previous = points[-1]
    for current in points:
        x1, y1 = previous
        x2, y2 = current
        crosses = (y1 > y) != (y2 > y)
        if crosses and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
        previous = current
    return inside


def paint_line(
    pixels: list[list[tuple[int, int, int, int]]],
    start: tuple[int, int],
    end: tuple[int, int],
    color: tuple[int, int, int, int],
    thickness: int,
) -> None:
    x0, y0 = start
    x1, y1 = end
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for step in range(steps + 1):
        x = round(x0 + (x1 - x0) * step / steps)
        y = round(y0 + (y1 - y0) * step / steps)
        for dy in range(-thickness, thickness + 1):
            for dx in range(-thickness, thickness + 1):
                if dx * dx + dy * dy <= thickness * thickness:
                    px, py = x + dx, y + dy
                    if 0 <= px < HIRES and 0 <= py < HIRES:
                        pixels[py][px] = color


def build_pixels() -> list[list[tuple[int, int, int, int]]]:
    pixels = [[(0, 0, 0, 0) for _ in range(HIRES)] for _ in range(HIRES)]
    for y in range(HIRES):
        for x in range(HIRES):
            if rounded_rect_contains(x, y, 8, 8, HIRES - 9, HIRES - 9, 54):
                progress = (x + y) / (2 * HIRES)
                base = blend((9, 19, 34), (18, 54, 75), progress * 0.8)
                glow = max(0, 1 - ((x - 190) ** 2 + (y - 65) ** 2) ** 0.5 / 180)
                pixels[y][x] = (*blend(base, (53, 206, 164), glow * 0.24), 255)

    def rounded_shape(x0: int, y0: int, x1: int, y1: int, radius: int, color) -> None:
        for y in range(max(0, y0), min(HIRES, y1 + 1)):
            for x in range(max(0, x0), min(HIRES, x1 + 1)):
                if rounded_rect_contains(x, y, x0, y0, x1, y1, radius):
                    pixels[y][x] = color

    rounded_shape(75, 27, 180, 231, 22, (20, 38, 57, 255))
    rounded_shape(84, 37, 171, 218, 14, (20, 70, 92, 255))
    rounded_shape(89, 42, 166, 213, 11, (13, 37, 59, 255))
    rounded_shape(112, 33, 143, 37, 2, (133, 230, 160, 255))

    shield = ((128, 83), (158, 95), (155, 132), (128, 152), (101, 132), (98, 95))
    for y in range(82, 154):
        for x in range(97, 160):
            if point_in_polygon(x, y, shield):
                pixels[y][x] = (41, 183, 142, 255)
    paint_line(pixels, (114, 118), (125, 130), (238, 255, 246, 255), 4)
    paint_line(pixels, (125, 130), (145, 105), (238, 255, 246, 255), 4)

    rounded_shape(111, 223, 145, 228, 2, (54, 91, 112, 255))
    return pixels


def downsample(
    pixels: list[list[tuple[int, int, int, int]]],
) -> list[list[tuple[int, int, int, int]]]:
    result = []
    for y in range(SIZE):
        row = []
        for x in range(SIZE):
            samples = [
                pixels[y * SCALE + dy][x * SCALE + dx]
                for dy in range(SCALE)
                for dx in range(SCALE)
            ]
            row.append(tuple(sum(sample[channel] for sample in samples) // len(samples) for channel in range(4)))
        result.append(row)
    return result


def write_ico(path: Path, pixels: list[list[tuple[int, int, int, int]]]) -> None:
    xor_bitmap = bytearray()
    mask_bitmap = bytearray()
    for y in range(SIZE - 1, -1, -1):
        mask_row = bytearray((SIZE + 7) // 8)
        for x, (red, green, blue, alpha) in enumerate(pixels[y]):
            xor_bitmap.extend((blue, green, red, alpha))
            if alpha < 128:
                mask_row[x // 8] |= 1 << (7 - x % 8)
        mask_bitmap.extend(mask_row)

    image_size = 40 + len(xor_bitmap) + len(mask_bitmap)
    bitmap_header = struct.pack(
        "<IiiHHIIiiII",
        40,
        SIZE,
        SIZE * 2,
        1,
        32,
        0,
        len(xor_bitmap) + len(mask_bitmap),
        0,
        0,
        0,
        0,
    )
    image_data = bitmap_header + xor_bitmap + mask_bitmap
    directory = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", SIZE, SIZE, 0, 0, 1, 32, image_size, 22)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(directory + entry + image_data)


def main() -> None:
    destination = Path(__file__).parents[1] / "assets" / "old_gsm_tools.ico"
    write_ico(destination, downsample(build_pixels()))
    print(f"Generated {destination}")


if __name__ == "__main__":
    main()
