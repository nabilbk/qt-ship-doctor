"""Minimal, read-only PE/COFF parser (standard library only).

Only what Qt Ship Doctor needs is decoded:

* machine type and DLL/EXE flag (COFF header),
* the import directory (data directory 1),
* the delay-load import directory (data directory 13),
* the security directory (data directory 4), i.e. whether an Authenticode
  ``WIN_CERTIFICATE`` blob is attached. The certificate chain is NOT validated.

Reference: Microsoft "PE Format" specification (learn.microsoft.com).
The parser is defensive: every offset is bounds-checked and malformed files
raise :class:`PEError` instead of crashing or looping forever.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

MACHINES = {
    0x014C: "x86",
    0x8664: "x64",
    0xAA64: "arm64",
    0x01C4: "arm",
    0x0200: "ia64",
}

IMAGE_FILE_DLL = 0x2000
DIR_IMPORT = 1
DIR_SECURITY = 4
DIR_DELAY_IMPORT = 13

WIN_CERT_TYPE_PKCS_SIGNED_DATA = 0x0002

_MAX_DESCRIPTORS = 4096
_MAX_NAME = 512


class PEError(ValueError):
    """Raised when a file is not a valid (or supported) PE image."""


@dataclass(frozen=True)
class Signature:
    """Authenticode blob found in the security directory (not validated)."""

    offset: int
    size: int
    revision: int
    cert_type: int

    @property
    def is_pkcs7(self) -> bool:
        return self.cert_type == WIN_CERT_TYPE_PKCS_SIGNED_DATA


@dataclass
class PEInfo:
    path: Path
    machine: str
    machine_raw: int
    is_dll: bool
    is_pe32_plus: bool
    imports: list[str] = field(default_factory=list)
    delay_imports: list[str] = field(default_factory=list)
    signature: Signature | None = None

    @property
    def signed(self) -> bool:
        return self.signature is not None


@dataclass(frozen=True)
class _Section:
    va: int
    vsize: int
    raw_ptr: int
    raw_size: int


class _Image:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.sections: list[_Section] = []
        self.size_of_headers = 0

    def u16(self, off: int) -> int:
        return self._unpack("<H", off)

    def u32(self, off: int) -> int:
        return self._unpack("<I", off)

    def u64(self, off: int) -> int:
        return self._unpack("<Q", off)

    def _unpack(self, fmt: str, off: int) -> int:
        size = struct.calcsize(fmt)
        if off < 0 or off + size > len(self.data):
            raise PEError(f"truncated file (read of {size} bytes at offset {off:#x})")
        return struct.unpack_from(fmt, self.data, off)[0]

    def rva_to_offset(self, rva: int) -> int:
        if rva < self.size_of_headers:
            return rva
        for s in self.sections:
            span = max(s.vsize, s.raw_size)
            if s.va <= rva < s.va + span:
                delta = rva - s.va
                if delta >= s.raw_size:
                    raise PEError(f"RVA {rva:#x} points to uninitialised data")
                return s.raw_ptr + delta
        raise PEError(f"RVA {rva:#x} is outside every section")

    def cstring(self, rva: int) -> str:
        off = self.rva_to_offset(rva)
        end = self.data.find(b"\0", off, off + _MAX_NAME)
        if end < 0:
            raise PEError(f"unterminated string at RVA {rva:#x}")
        return self.data[off:end].decode("ascii", errors="replace")


def parse_bytes(data: bytes, path: Path | str = "<memory>") -> PEInfo:
    img = _Image(data)
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise PEError("missing MZ header")
    pe_off = img.u32(0x3C)
    if data[pe_off : pe_off + 4] != b"PE\0\0":
        raise PEError("missing PE signature")
    coff = pe_off + 4
    machine_raw = img.u16(coff)
    n_sections = img.u16(coff + 2)
    opt_size = img.u16(coff + 16)
    characteristics = img.u16(coff + 18)
    opt = coff + 20
    magic = img.u16(opt)
    if magic == 0x10B:
        plus = False
        image_base = img.u32(opt + 28)
        n_dirs_off, dirs_off = opt + 92, opt + 96
    elif magic == 0x20B:
        plus = True
        image_base = img.u64(opt + 24)
        n_dirs_off, dirs_off = opt + 108, opt + 112
    else:
        raise PEError(f"unknown optional header magic {magic:#x}")
    img.size_of_headers = img.u32(opt + 60)
    n_dirs = min(img.u32(n_dirs_off), 16)

    sect_off = opt + opt_size
    for i in range(n_sections):
        base = sect_off + 40 * i
        img.sections.append(
            _Section(
                vsize=img.u32(base + 8),
                va=img.u32(base + 12),
                raw_size=img.u32(base + 16),
                raw_ptr=img.u32(base + 20),
            )
        )

    def directory(index: int) -> tuple[int, int]:
        if index >= n_dirs:
            return 0, 0
        return img.u32(dirs_off + 8 * index), img.u32(dirs_off + 8 * index + 4)

    info = PEInfo(
        path=Path(path),
        machine=MACHINES.get(machine_raw, f"unknown({machine_raw:#06x})"),
        machine_raw=machine_raw,
        is_dll=bool(characteristics & IMAGE_FILE_DLL),
        is_pe32_plus=plus,
    )

    rva, size = directory(DIR_IMPORT)
    if rva and size:
        info.imports = _read_imports(img, rva)

    rva, size = directory(DIR_DELAY_IMPORT)
    if rva and size:
        info.delay_imports = _read_delay_imports(img, rva, image_base)

    # The security directory holds a FILE OFFSET, not an RVA.
    sec_off, sec_size = directory(DIR_SECURITY)
    if sec_off and sec_size >= 8 and sec_off + sec_size <= len(data):
        length = img.u32(sec_off)
        if 8 <= length <= sec_size:
            info.signature = Signature(
                offset=sec_off,
                size=sec_size,
                revision=img.u16(sec_off + 4),
                cert_type=img.u16(sec_off + 6),
            )
    return info


def _read_imports(img: _Image, rva: int) -> list[str]:
    names: list[str] = []
    off = img.rva_to_offset(rva)
    for i in range(_MAX_DESCRIPTORS):
        d = off + 20 * i
        oft, _ts, _fc, name_rva, ft = (img.u32(d + 4 * k) for k in range(5))
        if not (oft or name_rva or ft):
            return names
        if name_rva:
            names.append(img.cstring(name_rva))
    raise PEError("import directory is not terminated")


def _read_delay_imports(img: _Image, rva: int, image_base: int) -> list[str]:
    names: list[str] = []
    off = img.rva_to_offset(rva)
    for i in range(_MAX_DESCRIPTORS):
        d = off + 32 * i
        attrs = img.u32(d)
        name = img.u32(d + 4)
        if not (attrs or name or img.u32(d + 12)):
            return names
        if name:
            # Attribute bit 0 set => RVAs (modern linkers); otherwise VAs (VC6 era).
            if not attrs & 1:
                name -= image_base
            names.append(img.cstring(name))
    raise PEError("delay-import directory is not terminated")


def parse_file(path: Path | str) -> PEInfo:
    p = Path(path)
    return parse_bytes(p.read_bytes(), p)


def looks_like_pe(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            return fh.read(2) == b"MZ"
    except OSError:
        return False
