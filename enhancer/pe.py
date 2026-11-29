"""PE32 binary manipulation utilities."""

import struct
from dataclasses import dataclass
from typing import Dict

from .constants import (
    IMAGE_BASE,
    IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE,
    IMAGE_SCN_MEM_WRITE,
)


@dataclass
class SectionInfo:
    """Metadata for a single PE32 section."""

    name: str
    header_off: int
    vsize: int
    vaddr: int
    rsize: int
    rptr: int
    chars: int


class PEBinary:
    """PE32 binary editor for VA translation, patching, and section management."""

    def __init__(self, data: bytearray):
        self.data = data
        self.pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        self.num_sections = struct.unpack_from("<H", data, self.pe_off + 6)[0]
        self.opt_hdr_size = struct.unpack_from("<H", data, self.pe_off + 20)[0]
        self.sec_table_off = self.pe_off + 24 + self.opt_hdr_size
        self.sections: Dict[str, SectionInfo] = {}
        self._load_sections()

    def _load_sections(self) -> None:
        self.sections.clear()
        for i in range(self.num_sections):
            off = self.sec_table_off + i * 40
            name = self.data[off : off + 8].rstrip(b"\x00").decode("ascii", errors="ignore")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", self.data, off + 8)
            chars = struct.unpack_from("<I", self.data, off + 36)[0]
            self.sections[name] = SectionInfo(name, off, vsize, vaddr, rsize, rptr, chars)

    def va_to_off(self, va: int) -> int:
        rva = va - IMAGE_BASE
        for sec in self.sections.values():
            span = max(sec.vsize, sec.rsize)
            if sec.vaddr <= rva < sec.vaddr + span:
                return sec.rptr + (rva - sec.vaddr)
        raise ValueError(f"VA 0x{va:08X} does not map to any PE section")

    def write_bytes(self, va: int, payload: bytes) -> None:
        off = self.va_to_off(va)
        self.data[off : off + len(payload)] = payload

    def write_u8(self, va: int, value: int) -> None:
        self.data[self.va_to_off(va)] = value

    def write_u32(self, va: int, value: int) -> None:
        struct.pack_into("<I", self.data, self.va_to_off(va), value)

    def write_f64(self, va: int, value: float) -> None:
        struct.pack_into("<d", self.data, self.va_to_off(va), value)

    @staticmethod
    def rel32(from_va: int, to_va: int) -> bytes:
        return struct.pack("<i", to_va - (from_va + 5))

    def patch_call(self, from_va: int, to_va: int, nop_pad: int = 0) -> None:
        self.write_bytes(from_va, b"\xe8" + self.rel32(from_va, to_va) + (b"\x90" * nop_pad))

    def replace_dword_refs(self, old_val: int, new_val: int) -> None:
        old_bytes = struct.pack("<I", old_val)
        new_bytes = struct.pack("<I", new_val)
        pos = 0
        while True:
            pos = self.data.find(old_bytes, pos)
            if pos == -1:
                break
            self.data[pos : pos + 4] = new_bytes
            pos += 4

    def add_section(self, name: str, rva: int, size: int, chars: int) -> int:
        raw_off = len(self.data)
        self.data.extend(b"\x00" * size)

        hdr_off = self.sec_table_off + self.num_sections * 40
        padded_name = name.encode("ascii")[:8].ljust(8, b"\x00")
        struct.pack_into(
            "<8sIIIIIIHHI",
            self.data,
            hdr_off,
            padded_name,
            size,
            rva,
            size,
            raw_off,
            0,
            0,
            0,
            0,
            chars,
        )

        self.num_sections += 1
        struct.pack_into("<H", self.data, self.pe_off + 6, self.num_sections)
        struct.pack_into("<I", self.data, self.pe_off + 24 + 56, rva + size)
        self._load_sections()
        return IMAGE_BASE + rva

    def finalize_headers(self) -> None:
        """Disable ASLR and adjust .text/.rdata VirtualSizes and permissions."""
        dll_chars = struct.unpack_from("<H", self.data, self.pe_off + 24 + 70)[0]
        struct.pack_into(
            "<H", self.data, self.pe_off + 24 + 70, dll_chars & ~IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE
        )

        for sec_name in (".text", ".rdata"):
            sec = self.sections[sec_name]
            struct.pack_into("<I", self.data, sec.header_off + 8, sec.rsize)
            struct.pack_into("<I", self.data, sec.header_off + 36, sec.chars | IMAGE_SCN_MEM_WRITE)
