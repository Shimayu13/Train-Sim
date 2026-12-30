"""Build a lossless M3Z1 container on the macOS host. Never edit generator inputs."""
import ctypes as c
import hashlib
import os
from pathlib import Path
import struct
import sys
import tempfile

BLOCK = 4 << 20
LZ4_RAW = 0x101
lib = c.CDLL("/usr/lib/libcompression.dylib")
for fn in (lib.compression_encode_buffer, lib.compression_decode_buffer):
    fn.argtypes = [c.c_void_p,c.c_size_t,c.c_void_p,c.c_size_t,c.c_void_p,c.c_int]
    fn.restype = c.c_size_t


def layout(src):
    magic,n,a,b = struct.unpack("<4sIII",src.read(16))
    if magic == b"M3A4":
        return 16+32*n, 362*4, (a+b)*16
    if magic in (b"KW01", b"JO01"):
        return 16+n*(44 if magic == b"KW01" else 36)+4*(b+1), 0, a*16
    raise ValueError(f"Unsupported route header {magic}")


def package(path, dest):
    if path.resolve() == dest.resolve():
        raise ValueError("Refusing to replace source")
    with path.open("rb") as src:
        head,tail,size = layout(src)
        total = os.fstat(src.fileno()).st_size
        if head+tail+size != total or size == 0 or size%48:
            raise ValueError(f"Invalid pack: {path}")
        src.seek(0)
        meta = src.read(head)
        src.seek(head+size)
        meta += src.read(tail)
        src.seek(head)
        encoded = c.create_string_buffer(BLOCK)
        check = c.create_string_buffer(BLOCK+1)
        tmp = tempfile.NamedTemporaryFile(dir=dest.parent,delete=False)
        try:
            with tmp:
                tmp.write(struct.pack("<4sIII",b"M3Z1",head,tail,size))
                tmp.write(hashlib.sha256(meta).digest())
                tmp.write(meta)
                for i in range(0,size,BLOCK):
                    length = min(BLOCK,size-i)
                    raw = src.read(length)
                    if len(raw)!=length:
                        raise ValueError("Short route read")
                    count = lib.compression_encode_buffer(encoded,length-1,raw,length,None,LZ4_RAW)
                    if count:
                        n = lib.compression_decode_buffer(check,length+1,encoded,count,None,LZ4_RAW)
                        if n!=length or check[:n]!=raw:
                            raise ValueError(f"Block mismatch at {i}")
                    tmp.write(struct.pack("<I",count))
                    tmp.write(hashlib.sha256(raw).digest())
                    tmp.write(encoded[:count] if count else raw)
                os.fchmod(tmp.fileno(),0o644)
            os.replace(tmp.name,dest)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        print(path.name,total,"->",dest.stat().st_size,flush=True)


if __name__ == "__main__":
    source, bundle = map(Path,sys.argv[1:])
    for name in ("Yokohama","Kawasaki","YokosukaTokyo"):
        path = source / (name+".m3pack")
        package(path,bundle/path.name)
