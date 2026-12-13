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
    public var apply: ((Int) -> Int?)?
    public var onLoss: (() -> Void)?
    private var host = false
    private var listener: NWListener?
    private var browser: NWBrowser?
    private var socket: NWConnection?
    private var watchdog: Task<Void,Never>?
    private var deadline = ContinuousClock.now
    private var sent: ContinuousClock.Instant?
    private static let service = "_trainsim._tcp"
    nonisolated static let alphabet = Array("ABCDEFGHJKLMNPQRSTUVWXYZ23456789")
    public init() {}

    private func parameters() -> NWParameters {
        let tls = NWProtocolTLS.Options()
        let key = Array(code.utf8).withUnsafeBytes { DispatchData(bytes:$0) }
        let identity = Array("TrainSim-M2-v1".utf8).withUnsafeBytes { DispatchData(bytes:$0) }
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
        phase = .driving
        deadline = .now + .seconds(1)
        send(.ready)
    }

    public func request(_ next: Int) {
        guard !host, phase == .driving, !pending, (-8...5).contains(next), next != step else { return }
        sent = .now
        pending = true
        send(.command,next)
    }

    private enum Kind: UInt8 { case ready, command, accepted, pulse, echo }
    private func send(_ kind: Kind,_ value: Int = 0) {
        socket?.send(content:Data([kind.rawValue,UInt8(value+8)]),completion:.idempotent)
    }

    private func read(_ connection: NWConnection) {
        connection.receive(minimumIncompleteLength:2,maximumLength:2) { [weak self,weak connection] data,_,done,error in
            Task { @MainActor in
                guard let self, let connection, self.socket === connection else { return }
                guard !done, error == nil, let data, data.count == 2,
                      let kind = Kind(rawValue:data.first!), data.last! <= 13,
                      ContinuousClock.now < self.deadline else { self.close("通信終了"); return }
                let value = Int(data.last!) - 8
                switch (self.host,self.phase,kind) {
                case (false,.waiting,.ready): self.phase = .driving
                case (_, .driving,.pulse): self.send(.echo)
                case (_, .driving,.echo): break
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
