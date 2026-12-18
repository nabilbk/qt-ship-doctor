"""Tiny PE writer used to build test fixtures and the broken demo folder.

It produces structurally valid PE32/PE32+ images (headers, one ``.rdata``
section with import and delay-import tables, optional opaque payload and an
optional fake Authenticode blob). The images are NOT runnable: there is no
code. They exist so that the analyser can be exercised on Linux, macOS and
Windows without a Qt installation or a Windows toolchain.
"""

from __future__ import annotations

import struct
from collections.abc import Iterable
from pathlib import Path

MACHINE_CODES = {"x86": 0x014C, "x64": 0x8664, "arm64": 0xAA64, "arm": 0x01C4}

_FILE_ALIGN = 0x200
_SECT_ALIGN = 0x1000
_SECT_RVA = 0x1000


def _align(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment


def build_pe(
    *,
    machine: str = "x64",
    dll: bool = False,
    imports: Iterable[str] = (),
    delay_imports: Iterable[str] = (),
    payload: bytes = b"",
    signed: bool = False,
) -> bytes:
    """Return the bytes of a minimal PE image.

    ``payload`` is copied verbatim into the section (used to simulate QML
    sources embedded as uncompressed resources). ``signed`` appends a dummy
    ``WIN_CERTIFICATE`` (PKCS#7 type) and points the security directory at it.
    """
    imports = list(imports)
    delay_imports = list(delay_imports)
    plus = machine in ("x64", "arm64")
    thunk = 8 if plus else 4

    # ---- section body -------------------------------------------------
    body = bytearray()

    def put(blob: bytes) -> int:
        while len(body) % 8:
            body.append(0)
        rva = _SECT_RVA + len(body)
        body.extend(blob)
        return rva

    name_rvas = {n: put(n.encode("ascii") + b"\0") for n in dict.fromkeys(imports + delay_imports)}
    hint_rva = put(struct.pack("<H", 0) + b"qt_ship_doctor_fixture\0")
    thunk_fmt = "<Q" if plus else "<I"
    thunk_table = struct.pack(thunk_fmt, hint_rva) + b"\0" * thunk

    import_rva = import_size = 0
    if imports:
        tables = [(put(thunk_table), put(thunk_table)) for _ in imports]
        desc = b"".join(
            struct.pack("<5I", int_rva, 0, 0, name_rvas[n], iat_rva)
            for n, (int_rva, iat_rva) in zip(imports, tables, strict=True)
        )
        desc += b"\0" * 20
        import_rva, import_size = put(desc), len(desc)

    delay_rva = delay_size = 0
    if delay_imports:
        rows = []
        for n in delay_imports:
            int_rva, iat_rva, hmod_rva = put(thunk_table), put(thunk_table), put(b"\0" * thunk)
            rows.append(struct.pack("<8I", 1, name_rvas[n], hmod_rva, iat_rva, int_rva, 0, 0, 0))
        desc = b"".join(rows) + b"\0" * 32
        delay_rva, delay_size = put(desc), len(desc)

    if payload:
        put(payload)
    if not body:
        body.append(0)

    raw_size = _align(len(body), _FILE_ALIGN)
    vsize = len(body)

    # ---- headers ------------------------------------------------------
    dos = bytearray(0x80)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    opt_size = 240 if plus else 224
    headers_len = 0x80 + 4 + 20 + opt_size + 40
    size_of_headers = _align(headers_len, _FILE_ALIGN)
    characteristics = 0x0002 | (0x2000 if dll else 0) | (0x0100 if not plus else 0x0020)
    coff = struct.pack("<HHIIIHH", MACHINE_CODES[machine], 1, 0, 0, 0, opt_size, characteristics)
    image_size = _align(_SECT_RVA + vsize, _SECT_ALIGN)

    dirs = [(0, 0)] * 16
    dirs[1] = (import_rva, import_size)
    dirs[13] = (delay_rva, delay_size)
    cert = b""
    if signed:
        blob = b"0\x82fake-pkcs7-for-tests"
        length = 8 + len(blob)
        cert = struct.pack("<IHH", length, 0x0200, 0x0002) + blob
        cert += b"\0" * (_align(len(cert), 8) - len(cert))
        dirs[4] = (size_of_headers + raw_size, len(cert))
    dir_bytes = b"".join(struct.pack("<II", a, b) for a, b in dirs)

    subsystem = 3  # console
    if plus:
        opt = struct.pack(
            "<HBBIIIIIQIIHHHHHHIIIIHHQQQQII",
            0x20B,
            14,
            0,
            raw_size,
            0,
            0,
            0,
            _SECT_RVA,
            0x180000000 if dll else 0x140000000,
            _SECT_ALIGN,
            _FILE_ALIGN,
            6,
            0,
            0,
            0,
            6,
            0,
            0,
            image_size,
            size_of_headers,
            0,
            subsystem,
            0x8160,
            0x100000,
            0x1000,
            0x100000,
            0x1000,
            0,
            16,
        )
    else:
        opt = struct.pack(
            "<HBBIIIIIIIIIHHHHHHIIIIHHIIIIII",
            0x10B,
            14,
            0,
            raw_size,
            0,
            0,
            0,
            _SECT_RVA,
            0,
            0x10000000 if dll else 0x400000,
            _SECT_ALIGN,
            _FILE_ALIGN,
            6,
            0,
            0,
            0,
            6,
            0,
            0,
            image_size,
            size_of_headers,
            0,
            subsystem,
            0x8140,
            0x100000,
            0x1000,
            0x100000,
            0x1000,
            0,
            16,
        )
    opt += dir_bytes
    assert len(opt) == opt_size
    section = struct.pack(
        "<8sIIIIIIHHI",
        b".rdata",
        vsize,
        _SECT_RVA,
        raw_size,
        size_of_headers,
        0,
        0,
        0,
        0,
        0x40000040,
    )
    head = bytes(dos) + b"PE\0\0" + coff + opt + section
    head += b"\0" * (size_of_headers - len(head))
    return head + bytes(body) + b"\0" * (raw_size - len(body)) + cert


def write_pe(path: Path | str, **kwargs: object) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(build_pe(**kwargs))  # type: ignore[arg-type]
    return p
