import Foundation
import llama

struct Classification: Sendable, Codable {
    var label: String
    var backend: String
    var modelFile: String
    var promptTokens: Int
    var loadMs: Double
    var promptMs: Double
    var totalMs: Double
    var footprintBeforeMB: Double
    var footprintAfterLoadMB: Double
    var footprintPeakMB: Double
    var availableMB: Double
}

extension Classification {
    func logFields(event: String, source: String) -> [String: String] {
        let f = { (v: Double) in String(format: "%.0f", v) }
        return ["event": event, "source": source, "model": modelFile, "label": label, "backend": backend,
                "prompt_tokens": "\(promptTokens)", "load_ms": f(loadMs), "prompt_ms": f(promptMs), "total_ms": f(totalMs),
                "footprint_before_mb": f(footprintBeforeMB), "footprint_load_mb": f(footprintAfterLoadMB),
                "footprint_peak_mb": f(footprintPeakMB), "available_mb": f(availableMB)]
    }
}

enum ClassifierError: Error, CustomStringConvertible {
    case load, context, tokenize, tooLong(Int), process(Int32), grammar
    var description: String {
        switch self {
        case .load: "model load failed"
        case .context: "context init failed"
        case .tokenize: "tokenize failed"
        case .tooLong(let n): "prompt too long: \(n) tokens"
        case .process(let c): "llama_process returned \(c)"
        case .grammar: "grammar init failed"
        }
    }
}

/// Load, classify, free on every call (as the intent will). n_ctx 512, mmap, GBNF over the 5 labels, greedy, max 8 tokens,
/// GPU first with a CPU-only fallback (KB§8, §9, §11).
actor LlamaClassifier {
    static let shared = LlamaClassifier()
    static let grammar = #"root ::= "impersonation" | "phishing" | "money_bait" | "suspicious" | "normal""#
    private static let nCtx: UInt32 = 512, maxNew = 8

    private init() { llama_backend_init() }

    func classify(prompt: String, model: URL) throws -> Classification {
        do { return try run(prompt: prompt, model: model, cpuOnly: false) }
        catch ClassifierError.tooLong(let n) { throw ClassifierError.tooLong(n) }   // same length on CPU: no second try
        catch { return try run(prompt: prompt, model: model, cpuOnly: true) }
    }

    private func run(prompt: String, model url: URL, cpuOnly: Bool) throws -> Classification {
        let t0 = Date(), fp0 = Memory.physFootprintMB()
        var mp = llama_model_default_params()
        mp.load_mode = LLAMA_LOAD_MODE_MMAP
        mp.use_extra_bufts = false // keep weights as clean mmapped pages (KB§9)
        mp.n_gpu_layers = cpuOnly ? 0 : -1
        var devices: [ggml_backend_dev_t?] = [ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU), nil]
        let model: OpaquePointer? = cpuOnly
            ? devices.withUnsafeMutableBufferPointer { buf in
                mp.devices = buf.baseAddress
                return llama_model_load_from_file(url.path, mp)
            }
            : llama_model_load_from_file(url.path, mp)
        guard let model else { throw ClassifierError.load }
        defer { llama_model_free(model) }

        var cp = llama_context_default_params()
        cp.n_ctx = Self.nCtx
        cp.n_batch = Self.nCtx
        if cpuOnly { cp.offload_kqv = false; cp.op_offload = false }
        guard let ctx = llama_init_from_model(model, cp) else { throw ClassifierError.context }
        defer { llama_free(ctx) }
        let loadMs = Date().timeIntervalSince(t0) * 1000, fpLoad = Memory.physFootprintMB()

        let vocab = llama_model_get_vocab(model)
        let tokens = try tokenize(vocab, prompt)
        guard tokens.count + Self.maxNew <= Int(Self.nCtx) else { throw ClassifierError.tooLong(tokens.count) }

        guard let chain = llama_sampler_chain_init(llama_sampler_chain_default_params()) else { throw ClassifierError.grammar }
        defer { llama_sampler_free(chain) }
        guard let gbnf = llama_sampler_init_grammar(vocab, Self.grammar, "root") else { throw ClassifierError.grammar }
        llama_sampler_chain_add(chain, gbnf)
        llama_sampler_chain_add(chain, llama_sampler_init_greedy())

        guard let batch = llama_batch_ext_init(ctx) else { throw ClassifierError.context }
        defer { llama_batch_ext_free(batch) }
        let tp = Date()
        for (i, tok) in tokens.enumerated() {
            let idx = llama_batch_ext_add_token(batch, 0, tok)
            var pos = llama_pos(i)
            llama_batch_ext_set_pos(batch, idx, &pos)
            llama_batch_ext_set_output_logits(batch, idx, i == tokens.count - 1)
        }
        var rc = llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch)
        guard rc == 0 else { throw ClassifierError.process(rc) }
        llama_synchronize(ctx) // llama_process can return before the GPU finishes
        let promptMs = Date().timeIntervalSince(tp) * 1000

        var out = "", n = tokens.count
        for _ in 0..<Self.maxNew {
            let tok = llama_sampler_sample(chain, ctx, -1)
            if llama_vocab_is_eog(vocab, tok) { break }
            out += piece(vocab, tok)
            llama_batch_ext_clear(batch)
            let idx = llama_batch_ext_add_token(batch, 0, tok)
            var pos = llama_pos(n)
            llama_batch_ext_set_pos(batch, idx, &pos)
            llama_batch_ext_set_output_logits(batch, idx, true)
            n += 1
            rc = llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch)
            guard rc == 0 else { throw ClassifierError.process(rc) }
            llama_synchronize(ctx) // every generated token: logits are read only after the GPU is done (Aikido)
        }
        return Classification(
            label: out, backend: cpuOnly ? "cpu-fallback" : "gpu", modelFile: url.lastPathComponent,
            promptTokens: tokens.count, loadMs: loadMs, promptMs: promptMs,
            totalMs: Date().timeIntervalSince(t0) * 1000, footprintBeforeMB: fp0, footprintAfterLoadMB: fpLoad,
            footprintPeakMB: Memory.peakFootprintMB(), availableMB: Memory.availableMB())
    }

    private func tokenize(_ vocab: OpaquePointer?, _ text: String) throws -> [llama_token] {
        let utf8 = Array(text.utf8CString)
        var buf = [llama_token](repeating: 0, count: utf8.count + 8)
        let n = llama_tokenize(vocab, utf8, Int32(utf8.count - 1), &buf, Int32(buf.count), true, true)
        guard n >= 0 else { throw ClassifierError.tokenize }
        return Array(buf.prefix(Int(n)))
    }

    private func piece(_ vocab: OpaquePointer?, _ tok: llama_token) -> String {
        var buf = [CChar](repeating: 0, count: 64)
        let n = llama_token_to_piece(vocab, tok, &buf, Int32(buf.count), 0, false)
        return n > 0 ? String(decoding: buf.prefix(Int(n)).map { UInt8(bitPattern: $0) }, as: UTF8.self) : ""
    }
}
