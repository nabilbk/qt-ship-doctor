from __future__ import annotations

import struct

import pytest

from qt_ship_doctor.pe import PEError, looks_like_pe, parse_bytes, parse_file
from qt_ship_doctor.pewriter import build_pe, write_pe


@pytest.mark.parametrize(
    ("machine", "plus"), [("x64", True), ("x86", False), ("arm64", True), ("arm", False)]
)
def test_machine_and_format(machine, plus):
    info = parse_bytes(build_pe(machine=machine))
    assert info.machine == machine
    assert info.is_pe32_plus is plus
    assert info.is_dll is False
    assert info.imports == [] and info.delay_imports == []


def test_imports_delay_imports_and_dll_flag(tmp_path):
    p = write_pe(
        tmp_path / "Qt6Gui.dll",
        dll=True,
        imports=["Qt6Core.dll", "KERNEL32.dll"],
        delay_imports=["Qt6Network.dll", "WS2_32.dll"],
    )
    info = parse_file(p)
    assert info.is_dll
    assert info.imports == ["Qt6Core.dll", "KERNEL32.dll"]
    assert info.delay_imports == ["Qt6Network.dll", "WS2_32.dll"]
    assert looks_like_pe(p)


def test_signature_present_and_absent():
    signed = parse_bytes(build_pe(signed=True))
    assert signed.signed and signed.signature is not None
    assert signed.signature.is_pkcs7 and signed.signature.revision == 0x0200
    assert not parse_bytes(build_pe()).signed


def test_security_directory_pointing_outside_file_is_ignored():
    data = bytearray(build_pe(signed=True))
    sig = parse_bytes(bytes(data)).signature
    assert sig is not None
    truncated = bytes(data[: sig.offset + 4])  # blob cut in the middle
    assert parse_bytes(truncated).signed is False


def test_unknown_machine_is_reported_not_rejected():
    data = bytearray(build_pe())
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    struct.pack_into("<H", data, pe_off + 4, 0x1234)
    assert parse_bytes(bytes(data)).machine == "unknown(0x1234)"


def test_old_style_delay_import_uses_virtual_addresses():
    data = bytearray(build_pe(machine="x86", delay_imports=["Legacy.dll"]))
    info = parse_bytes(bytes(data))
    assert info.delay_imports == ["Legacy.dll"]
    # Rewrite the descriptor as a VC6-style one: attributes 0 and name as a VA.
    idx = data.find(struct.pack("<I", 1) + struct.pack("<I", _name_rva(data, b"Legacy.dll")))
    assert idx > 0
    image_base = 0x400000
    struct.pack_into("<II", data, idx, 0, _name_rva(data, b"Legacy.dll") + image_base)
    assert parse_bytes(bytes(data)).delay_imports == ["Legacy.dll"]


def _name_rva(data: bytes, name: bytes) -> int:
    off = data.find(name + b"\0")
    return off - 0x200 + 0x1000  # section raw pointer 0x200 maps to RVA 0x1000


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda d: b"XX" + d[2:], "MZ"),
        (lambda d: d[:0x30], "MZ"),
        (lambda d: d[:0x80] + b"NE\0\0" + d[0x84:], "PE signature"),
        (lambda d: d[:0x90], "truncated"),
        (lambda d: _patch(d, 0x80 + 24, struct.pack("<H", 0x999)), "magic"),
    ],
)
def test_malformed_headers_raise(mutate, message):
    with pytest.raises(PEError, match=message):
        parse_bytes(mutate(build_pe(imports=["A.dll"])))


def _patch(d: bytes, off: int, blob: bytes) -> bytes:
    return d[:off] + blob + d[off + len(blob) :]


def test_import_rva_outside_sections_raises():
    data = build_pe(imports=["A.dll"])
    # data directory 1 (imports) lives at opt + 112 + 8 for PE32+
    off = 0x80 + 24 + 112 + 8
    with pytest.raises(PEError, match="outside every section"):
        parse_bytes(_patch(data, off, struct.pack("<I", 0x7FFF0000)))


def test_import_rva_in_uninitialised_data_raises():
    data = bytearray(build_pe(imports=["A.dll"]))
    sect = 0x80 + 24 + 240
    struct.pack_into("<I", data, sect + 8, 0x10000)  # VirtualSize much larger than raw data
    off = 0x80 + 24 + 112 + 8
    struct.pack_into("<I", data, off, 0x1000 + 0x8000)
    with pytest.raises(PEError, match="uninitialised"):
        parse_bytes(bytes(data))


def test_unterminated_string_raises():
    data = bytearray(build_pe(imports=["A.dll"]))
    i = data.find(b"A.dll\0")
    data[i : i + 6] = b"A" * 6
    end = 0x200 + 0x200
    data[i:end] = b"Z" * (end - i)
    with pytest.raises(PEError):
        parse_bytes(bytes(data))


def test_looks_like_pe_on_missing_or_text_file(tmp_path):
    t = tmp_path / "x.dll"
    t.write_text("version https://git-lfs.github.com/spec/v1\n")
    assert not looks_like_pe(t)
    assert not looks_like_pe(tmp_path / "missing.dll")
