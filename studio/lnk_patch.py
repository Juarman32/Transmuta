from __future__ import annotations

from pathlib import Path
import argparse
import struct

STRING_FIELDS = (
    ("name", 0x04),
    ("relative", 0x08),
    ("working", 0x10),
    ("arguments", 0x20),
    ("icon", 0x40),
)


def patch_icon_environment_blocks(extra_data: bytes, icon_path: str) -> bytes:
    """Actualiza IconEnvironmentDataBlock sin alterar los demas ExtraData."""
    ansi = icon_path.encode("mbcs")
    unicode = icon_path.encode("utf-16le")
    if len(ansi) > 259 or len(unicode) > 518:
        raise ValueError("Ruta demasiado larga para IconEnvironmentDataBlock")
    result = bytearray()
    offset = 0
    found = False
    while offset + 8 <= len(extra_data):
        size = struct.unpack_from("<I", extra_data, offset)[0]
        if size < 8 or offset + size > len(extra_data):
            break
        signature = struct.unpack_from("<I", extra_data, offset + 4)[0]
        block = bytearray(extra_data[offset:offset + size])
        if signature == 0xA0000007:
            if size < 788:
                raise ValueError("IconEnvironmentDataBlock truncado")
            block[8:268] = ansi + bytes(260 - len(ansi))
            block[268:788] = unicode + bytes(520 - len(unicode))
            found = True
        result.extend(block)
        offset += size
    result.extend(extra_data[offset:])
    if not found:
        raise ValueError("HasExpIcon esta activo pero falta IconEnvironmentDataBlock")
    return bytes(result)


def mask_icon_environment_payload(extra_data: bytes) -> bytes:
    """Enmascara solo el payload del icono para comparar el resto de ExtraData."""
    masked = bytearray()
    offset = 0
    while offset + 8 <= len(extra_data):
        size = struct.unpack_from("<I", extra_data, offset)[0]
        if size < 8 or offset + size > len(extra_data):
            break
        signature = struct.unpack_from("<I", extra_data, offset + 4)[0]
        block = bytearray(extra_data[offset:offset + size])
        if signature == 0xA0000007 and size >= 788:
            block[8:788] = bytes(780)
        masked.extend(block)
        offset += size
    masked.extend(extra_data[offset:])
    return bytes(masked)


def patch_icon(original: bytes, icon_path: str) -> bytes:
    if len(original) < 76 or struct.unpack_from("<I", original, 0)[0] != 76:
        raise ValueError("No es un acceso directo Shell Link valido")
    flags = struct.unpack_from("<I", original, 20)[0]
    is_unicode = bool(flags & 0x80)
    offset = 76
    if flags & 0x01:
        size = struct.unpack_from("<H", original, offset)[0]
        offset += 2 + size
    if flags & 0x02:
        size = struct.unpack_from("<I", original, offset)[0]
        offset += size
    string_start = offset
    entries: list[tuple[str, bytes]] = []
    for name, bit in STRING_FIELDS:
        if not flags & bit:
            continue
        count = struct.unpack_from("<H", original, offset)[0]
        start = offset
        byte_count = count * (2 if is_unicode else 1)
        offset += 2 + byte_count
        if offset > len(original):
            raise ValueError(f"Cadena {name} truncada")
        entries.append((name, original[start:offset]))
    original_extra_data = original[offset:]
    extra_data = original_extra_data
    if flags & 0x4000:
        extra_data = patch_icon_environment_blocks(extra_data, icon_path)

    encoded = icon_path.encode("utf-16le" if is_unicode else "mbcs")
    count = len(icon_path) if is_unicode else len(encoded)
    if count > 65535:
        raise ValueError("Ruta de icono demasiado larga")
    icon_entry = struct.pack("<H", count) + encoded
    entries = [(name, icon_entry if name == "icon" else raw) for name, raw in entries]
    if not any(name == "icon" for name, _ in entries):
        entries.append(("icon", icon_entry))

    result = bytearray(original[:string_start])
    for _, raw in entries:
        result.extend(raw)
    result.extend(extra_data)
    struct.pack_into("<I", result, 20, flags | 0x40)

    # Garantias estructurales: solo cambia LinkFlags.HasIconLocation y StringData.IconLocation.
    reparsed_flags = struct.unpack_from("<I", result, 20)[0]
    if reparsed_flags != (flags | 0x40):
        raise AssertionError("Cambio inesperado de LinkFlags")
    if mask_icon_environment_payload(original_extra_data) != mask_icon_environment_payload(extra_data):
        raise AssertionError("Se ha modificado un bloque ExtraData ajeno al icono")
    return bytes(result)


def main() -> None:
    parser = argparse.ArgumentParser(description="Cambia solo StringData.IconLocation preservando el resto del LNK")
    parser.add_argument("original", type=Path)
    parser.add_argument("icon", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    patched = patch_icon(args.original.read_bytes(), str(args.icon))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(patched)
    print(f"OK {args.original.name}: {args.original.stat().st_size} -> {len(patched)} bytes; icono={args.icon}")


if __name__ == "__main__":
    main()
