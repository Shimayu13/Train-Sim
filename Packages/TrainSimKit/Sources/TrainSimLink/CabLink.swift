import Network
import Foundation
import Observation

/// One encrypted TCP stream per driving session. Closing it invalidates all queued input.
@Observable @MainActor public final class CabLink {
    public enum Phase { case idle, searching, connecting, approval, waiting, driving }
    public private(set) var phase = Phase.idle
    public private(set) var message = ""
    public private(set) var code = ""
    public private(set) var step = 0
    public private(set) var pending = false
    public private(set) var receipts = 0
    public private(set) var inputHeld = false
    public private(set) var handleRevision = 0
    private var barriers = 0
    public var apply: ((Int) -> Int?)?
    public var onLoss: (() -> Void)?
    private var host = false
    private var listener: NWListener?
    private var browser: NWBrowser?
    private var socket: NWConnection?
    private var watchdog: Task<Void,Never>?
    private var deadline = ContinuousClock.now
    // Viewport setup compiles Metal pipelines synchronously on the main queue.
    // Early echoes must not shorten this one-time grace period.
    private var viewportStartup: ContinuousClock.Instant?
    private func beginDriving() {
        phase = .driving
        let now = ContinuousClock.now
        viewportStartup = viewport ? now + .seconds(15) : nil
        deadline = viewportStartup ?? now + .seconds(1)
    }

    private var sent: ContinuousClock.Instant?
    private static let service = "_trainsim._tcp"
    nonisolated static let alphabet = Array("ABCDEFGHJKLMNPQRSTUVWXYZ23456789")
    private let viewport: Bool
    @ObservationIgnored private var buffer = WindowBuffer()
    @ObservationIgnored private var motion = ViewMotion()
    public private(set) var geometry: WindowSample?

    public func renderPosition(at time: Double) -> Double? {
        guard let frame = display(at:time) else { return nil }
        return motion.follow(frame, now:time)
    }
    public func hostTime(_ local: Double) -> Double { local + (offset ?? 0) }
    private var offset: Double?
    private var bestRTT = Double.infinity
    private var ping: Double?
    private var sending = false
    public init(viewport: Bool = false) { self.viewport = viewport }

    public func display(at time: Double) -> WindowSample? {
        guard viewport, phase == .driving else { return nil }
        return buffer.display(at:time + (offset ?? 0))
    }

    public func publish(_ sample: WindowSample) {
        guard viewport, host, phase == .driving, !sending, let connection = socket else { return }
        buffer.append(sample)
        sending = true
        connection.send(content: sample.packet(Kind.window.rawValue), completion:.contentProcessed { [weak self,weak connection] error in
            Task { @MainActor in
                guard let self, let connection, self.socket === connection else { return }
                self.sending = false
                if error != nil { self.close("車窓送信エラー") }
            }
        })
    }

    private func parameters() -> NWParameters {
        let tls = NWProtocolTLS.Options()
        let key = Array((viewport ? "window3-"+code : code).utf8).withUnsafeBytes { DispatchData(bytes:$0) }
        let identity = Array((viewport ? "TrainSim-Pad-v3" : "TrainSim-M2-v1").utf8).withUnsafeBytes { DispatchData(bytes:$0) }
        sec_protocol_options_add_pre_shared_key(tls.securityProtocolOptions,key as __DispatchData,identity as __DispatchData)
        sec_protocol_options_append_tls_ciphersuite(tls.securityProtocolOptions,tls_ciphersuite_t(rawValue:0x00A8)!)
        let tcp = NWProtocolTCP.Options()
        tcp.noDelay = true
        return NWParameters(tls:tls,tcp:tcp)
    }

    public func listen() {
        close()
        host = true
        code = String((0..<16).map { _ in Self.alphabet.randomElement()! })
        do {
            let server = try NWListener(using:parameters())
            listener = server
            server.service = .init(name:"TrainSim-"+code.prefix(4),type:Self.service)
            server.newConnectionHandler = { [weak self,weak server] connection in
                Task { @MainActor in
                    guard let self, let server, self.listener === server, self.socket == nil else {
                        connection.cancel()
                        return
                    }
                    self.attach(connection)
                }
            }
            server.stateUpdateHandler = { [weak self,weak server] state in
                if case .failed = state {
                    Task { @MainActor in
                        guard let server, self?.listener === server else { return }
                        self?.close("受付失敗")
                    }
                }
            }
            server.start(queue:.main)
            start()
        } catch { close("受付失敗") }
    }

    public func join(_ input: String) {
        close()
        host = false
        code = input.uppercased().filter { !$0.isWhitespace }
        guard code.count == 16, code.allSatisfy(Self.alphabet.contains) else { close("コードは英数字16文字です"); return }
        let search = NWBrowser(for:.bonjour(type:Self.service,domain:nil),using:.tcp)
        browser = search
        search.browseResultsChangedHandler = { [weak self,weak search] results,_ in
            Task { @MainActor in
                guard let self, let search, self.browser === search, self.socket == nil else { return }
                for result in results {
                    if case let .service(name,_,_,_) = result.endpoint, name == "TrainSim-"+self.code.prefix(4) {
                        self.attach(NWConnection(to:result.endpoint,using:self.parameters()))
                        break
                    }
                }
            }
        }
        search.start(queue:.main)
        start()
    }

    private func start() {
        phase = .searching
        deadline = .now + .seconds(host ? 120 : 25)
        watchdog = Task { [weak self] in
            while !Task.isCancelled {
                do { try await Task.sleep(for:.milliseconds(150)) } catch { return }
                guard let self else { return }
                if ContinuousClock.now >= self.deadline || (self.sent.map { $0.duration(to:.now) >= .seconds(1) } ?? false) {
                    self.close("応答なし・再接続してください")
                    return
                }
                if self.phase == .driving { self.send(.pulse) }
            }
        }
    }

    private func attach(_ connection: NWConnection) {
        socket = connection
        phase = .connecting
        deadline = min(deadline,.now + .seconds(15))
        connection.stateUpdateHandler = { [weak self,weak connection] state in
            Task { @MainActor in
                guard let self, let connection, self.socket === connection else { return }
                switch state {
                case .ready:
                    self.browser?.cancel()
                    self.browser = nil
                    self.listener?.cancel()
                    self.listener = nil
                    self.phase = self.host ? .approval : .waiting
                    self.deadline = .now + .seconds(30)
                    self.read(connection)
                case .failed, .cancelled: self.close("接続終了")
                default: break
                }
            }
        }
        connection.start(queue:.main)
    }

    public func approve() {
        guard host, phase == .approval else { return }
        beginDriving()
        send(.ready)
    }

    /// TCP orders the phone's acknowledgement after every command from the old run.
    /// Discard those commands until all outstanding state changes are acknowledged.
    public func synchronizeHandle(step: Int, held: Bool) {
        guard host, !viewport, phase == .driving, (-8...5).contains(step) else { return }
        self.step = step
        inputHeld = held
        barriers += 1
        send(held ? .hold : .resume,step)
    }

    public func request(_ next: Int) {
        guard !viewport, !host, phase == .driving, !inputHeld, !pending, (-8...5).contains(next), next != step else { return }
        sent = .now
        pending = true
        send(.command,next)
    }

    public private(set) var guidesVisible = false
    public func showGuides(_ visible: Bool) {
        guard viewport, !host, phase == .driving else { return }
        send(visible ? .guideOn : .guideOff)
    }

    public private(set) var photographing = false
    public private(set) var alignment: PhotoAlignment?
    private var parts: [UInt8] = []

    public func targets(_ visible: Bool) {
        guard host, phase == .driving else { return }
        photographing = visible
        alignment = nil
        parts.removeAll()
        send(visible ? .marksOn : .marksOff)
    }

    public func submit(_ result: PhotoAlignment) {
        guard phase == .driving, photographing else { return }
        var packet = Data()
        if viewport && host {
            packet.append(Kind.measure.rawValue)
            packet.append(contentsOf:result.bytes)
            packet.append(Data(count:WindowSample.packetSize-packet.count))
        } else if !viewport && !host {
            for byte in result.bytes { packet.append(contentsOf:[Kind.measure.rawValue,byte]) }
        } else { return }
        socket?.send(content:packet,completion:.idempotent)
    }

    public private(set) var screenInset: Double?

    /// Distance from the display top to the windshield, in Mac viewport widths.
    public func publishInset(_ inset: Double) {
        guard host, viewport, phase == .driving, inset != screenInset,
              (0...4).contains(inset), let socket else { return }
        screenInset = inset
        var data = Data([Kind.inset.rawValue])
        withUnsafeBytes(of:inset.bitPattern.littleEndian) { data.append(contentsOf:$0) }
        data.append(Data(count:WindowSample.packetSize-data.count))
        socket.send(content:data,completion:.idempotent)
    }

    private enum Kind: UInt8 { case ready, command, accepted, pulse, echo, window, hold, resume, synchronized, guideOn, guideOff, marksOn, marksOff, measure, inset }
    private func send(_ kind: Kind,_ value: Int = 0) {
        if viewport {
            let now = ProcessInfo.processInfo.systemUptime
            if kind == .pulse && !host {
                if ping != nil { return }
                ping = now
            }
            let sample = WindowSample(time:now,meters:0,lateral:0,aspect:1,epoch:0)
            socket?.send(content:sample.packet(kind.rawValue),completion:.idempotent)
            return
        }
        socket?.send(content:Data([kind.rawValue,UInt8(value+8)]),completion:.idempotent)
    }

    private func receiveWindow(_ data: Data) {
        if !host, phase == .driving, data.first == Kind.inset.rawValue {
            let bits = data.withUnsafeBytes { $0.loadUnaligned(fromByteOffset:1,as:UInt64.self) }
            let value = Double(bitPattern:UInt64(littleEndian:bits))
            if (0...4).contains(value) { screenInset = value }
            return
        }
        if !host, phase == .driving && photographing, data.first == Kind.measure.rawValue {
            alignment = PhotoAlignment(bytes:Array(data.dropFirst().prefix(6)))
            return
        }
        guard let sample = WindowSample(packet:data), let kind = Kind(rawValue:data[0]) else {
            close("車窓データを読み取れません。MacとiPadのアプリのバージョンを確認してください")
            return
        }
        let now = ProcessInfo.processInfo.systemUptime
        switch (host,phase,kind) {
        case (false,.waiting,.ready):
            beginDriving()
            send(.pulse)
            return
        case (false,.driving,.marksOn), (false,.driving,.marksOff):
            photographing = kind == .marksOn
            if photographing { alignment = nil }
            return
        case (true,.driving,.guideOn), (true,.driving,.guideOff):
            guidesVisible = kind == .guideOn
            return
        case (false,.driving,.window):
            if offset == nil { offset = sample.time - now }
            if geometry?.line != sample.line || geometry?.lighting != sample.lighting || geometry?.aspect != sample.aspect || geometry?.style != sample.style || geometry?.lateral != sample.lateral {
                geometry = sample
            }
            buffer.append(sample)
            return
        case (_,.driving,.pulse):
            send(.echo)
            return
        case (_,.driving,.echo):
            if let start = ping {
                let rtt = now-start
                if rtt < bestRTT {
                    bestRTT = rtt
                    offset = sample.time - (start+now)/2
                }
                ping = nil
            }
        default: close("車窓通信エラー"); return
        }
        // Only a round-trip echo refreshes the viewport link. Stale frames
        // still expire independently in WindowBuffer after 240 ms.
        let current = ContinuousClock.now
        deadline = max(viewportStartup ?? current, current + .seconds(5))
    }

    private func read(_ connection: NWConnection) {
        let length = viewport ? WindowSample.packetSize : 2
        connection.receive(minimumIncompleteLength:length,maximumLength:length) { [weak self,weak connection] data,_,done,error in
            Task { @MainActor in
                guard let self, let connection, self.socket === connection else { return }
                guard !done, error == nil, let data, data.count == length else {
                    self.close("通信終了")
                    return
                }
                guard ContinuousClock.now < self.deadline else {
                    self.close("応答なし・再接続してください")
                    return
                }
                if self.viewport {
                    self.receiveWindow(data)
                    if self.socket === connection { self.read(connection) }
                    return
                }
                if self.host, self.phase == .driving, data.first == Kind.measure.rawValue {
                    if self.photographing {
                        self.parts.append(data[1])
                        if self.parts.count == 6 {
                            self.alignment = PhotoAlignment(bytes:self.parts)
                            self.parts.removeAll()
                        }
                    }
                    self.read(connection)
                    return
                }
                guard
                      let kind = Kind(rawValue:data.first!), data.last! <= 13,
                      ContinuousClock.now < self.deadline else { self.close("通信終了"); return }
                let value = Int(data.last!) - 8
                switch (self.host,self.phase,kind) {
                case (false,.driving,.marksOn), (false,.driving,.marksOff):
                    self.photographing = kind == .marksOn
                case (false,.waiting,.ready): self.phase = .driving
                case (_, .driving,.pulse): self.send(.echo)
                case (_, .driving,.echo): break
                case (false,.driving,.hold), (false,.driving,.resume):
                    self.sent = nil
                    self.pending = false
                    self.inputHeld = kind == .hold
                    self.step = value
                    self.handleRevision += 1
                    self.send(.synchronized)
                case (true,.driving,.synchronized) where self.barriers > 0:
                    self.barriers -= 1
                case (true,.driving,.command) where self.inputHeld || self.barriers > 0:
                    break
                case (true,.driving,.command):
                    guard let actual = self.apply?(value), actual == value else { self.close(); return }
                    self.step = actual
                    self.send(.accepted,actual)
                case (false,.driving,.accepted) where self.pending:
                    self.step = value
                    self.sent = nil
                    self.pending = false
                    self.receipts += 1
                default: self.close("通信手順エラー"); return
                }
                if kind == .echo || kind == .ready { self.deadline = .now + .seconds(1) }
                self.read(connection)
            }
        }
    }

    public func close(_ reason: String = "") {
        viewportStartup = nil
        buffer = WindowBuffer()
        photographing = false
        alignment = nil
        parts.removeAll()
        guidesVisible = false
        screenInset = nil
        geometry = nil
        motion = ViewMotion()
        bestRTT = .infinity
        offset = nil
        ping = nil
        sending = false
        barriers = 0
        inputHeld = false
        let lost = host && phase == .driving
        watchdog?.cancel()
        watchdog = nil
        socket?.cancel()
        socket = nil
        listener?.cancel()
        listener = nil
        browser?.cancel()
        browser = nil
        step = 0
        sent = nil
        pending = false
        phase = .idle
        code = ""
        message = reason
        let notify = onLoss
        apply = nil
        onLoss = nil
        if lost { notify?() }
    }
}
