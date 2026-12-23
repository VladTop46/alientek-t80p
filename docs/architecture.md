# Architecture / ATK research

All addresses are reconstructed for the exact stock T80P 4.0.5 image.
They must not be transferred to other revisions without validation.

## Container

32-byte little-endian header: `<16sBBHHHIHBB`.
Payload size at 0x18; decoded CRC-16/MODBUS at 0x16; block size 58, key index 30.
For each block, keep bytes at key indices unchanged:
`a = block[pos]`, `j = a`, repeatedly shift j right until in bounds, `k = block[j]`.
Decode other bytes using `((x ^ k) - a) & 255`. Encode with `((x + a) & 255) ^ k`.
CRC is computed over decoded bytes, not the transmitted encoded payload.

## Flash map

| Item | Address / value |
|---|---|
| Application base | 0x2800 |
| Stock image end (exclusive) | 0xEEE8 |
| Russian image end (exclusive) | 0xF3E8 |
| Persistent-data boundary inferred from code | 0xF400 |
| Remaining space before boundary | 24 bytes |

Never expand the image blindly: erase/program granularity and other revisions
may impose further restrictions. The updater caps decoded payload at 52,200 bytes.

## Rendering

| MCU address | Inferred purpose |
|---|---|
| 0x5940 | OLED command |
| 0x595E | Framebuffer flush (four pages, 128 columns) |
| 0x59B8 | Clear framebuffer |
| 0x5E4C | Display initialization |
| 0x5F42 | Text drawing |
| 0x4F04 | Glyph lookup |
| 0x56BA | SPI-style resource read (0x03 + 24-bit address) |
| 0x5722 | Single-byte resource read |
| 0xECF8 | Multibyte font descriptor |

Bitmap input is row-major, MSB first. The runtime 128×32 buffer uses four bytes
per column. Code calls read functions with external-resource offsets such as
0x354F (512 bytes) before drawing 128×32 images. The physical external memory
and its contents have not been independently dumped.

The localization inserts an internal resource read hook at 0xEEF8 and a
missing-glyph handler at 0xF3C0. Built-in glyph index starts at 0xEF1C;
8×16 glyphs start at 0xEFA0. Original SPI reads below 0xE000 are preserved.
The original logo assets are not replaced: selection logic is adjusted to choose
the full-screen non-Chinese variant for all languages.

## HID

The updater uses 64-byte HID reports (leading zero report ID for write),
command/sequence/length fields and CRC16. It probes command 0x10,
sends header 0x11, prepares with 0x12, transfers original encoded blocks via
0x13 and finalizes with 0x14. No automatic retries or bootloader replacement.
Mock tests inspect transfer order and payload. Actual firmware identity still
requires checking the display after restart.

See [the Russian technical notes](reverse-engineering.ru.md) for UI pointer
tables and patch details.
