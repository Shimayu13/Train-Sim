import Compression
import CryptoKit
import Foundation
import Metal

/// Retain only the original header, path samples and draw table on the CPU.
/// The uncompressed SwiftPM resources use the same validation and GPU layout.
struct RoutePack {
    let metadata: Data
    let mesh: MTLBuffer

    init(_ url: URL, gpu: MTLDevice, magic: String) throws {
        let bad = CocoaError(.fileReadCorruptFile)
        let file = try Data(contentsOf: url, options: .alwaysMapped)
        guard file.count >= 16 else { throw bad }
        func word(_ data: Data, _ offset: Int) -> Int {
            data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset: offset, as: UInt32.self).littleEndian) }
        }
        let packed = file.starts(with: "M3Z1".utf8)
        let header: Data
        if packed {
            guard file.count >= 64 else { throw bad }
            header = file.subdata(in: 48..<64)
        } else {
            header = file.prefix(16)
        }
        guard header.starts(with: magic.utf8) else { throw bad }
        let n = word(header, 4), a = word(header, 8), b = word(header, 12)
        let south = magic == "M3A4"
        let head = south ? 16 + n*32 : 16 + n*(magic == "KW01" ? 44 : 36) + (b+1)*4
        let tail = south ? 362*4 : 0
        let size = (south ? a+b : a)*16
        guard head+tail <= file.count, head <= 16<<20, size > 0, size%48 == 0,
              size <= gpu.maxBufferLength else { throw bad }
        if !packed {
            guard file.count == head+size+tail,
                  let buffer = file.withUnsafeBytes({ gpu.makeBuffer(bytes: $0.baseAddress!+head, length: size) })
            else { throw bad }
            metadata = file.subdata(in: 0..<head) + file.suffix(tail)
            mesh = buffer
            return
        }
        let start = 48+head+tail
        guard word(file,4)==head, word(file,8)==tail, word(file,12)==size, start <= file.count,
              SHA256.hash(data: file[48..<start]).elementsEqual(file[16..<48]) else { throw bad }
        metadata = file.subdata(in: 48..<start)
        guard let buffer = gpu.makeBuffer(length: size, options: .storageModeShared) else {
            throw CocoaError(.fileReadUnknown)
        }
        let block = 4<<20
        try file.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
            var cursor = start
            for offset in stride(from: 0, to: size, by: block) {
                guard cursor+36 <= raw.count else { throw bad }
                let count = Int(raw.loadUnaligned(fromByteOffset: cursor, as: UInt32.self).littleEndian)
                let length = min(block, size-offset)
                let stored = count == 0 ? length : count
                let hash = raw[(cursor+4)..<(cursor+36)]
                cursor += 36
                guard stored <= length, cursor+stored <= raw.count else { throw bad }
                let dest = buffer.contents().advanced(by: offset)
                let source = raw.baseAddress!.advanced(by: cursor)
                if count == 0 {
                    dest.copyMemory(from: source, byteCount: length)
                } else {
                    let written = compression_decode_buffer(dest.assumingMemoryBound(to: UInt8.self),
                        length, source.assumingMemoryBound(to: UInt8.self), count, nil, COMPRESSION_LZ4_RAW)
                    guard written == length else { throw bad }
                }
                var digest = SHA256()
                digest.update(bufferPointer: UnsafeRawBufferPointer(start: dest, count: length))
                guard digest.finalize().elementsEqual(hash) else { throw bad }
                cursor += stored
            }
            guard cursor == raw.count else { throw bad }
        }
        mesh = buffer
    }
}
