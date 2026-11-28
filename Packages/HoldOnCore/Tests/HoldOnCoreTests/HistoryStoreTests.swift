import Foundation
import Testing
@testable import HoldOnCore

@Suite struct HistoryStoreTests {
    func store() -> HistoryStore {
        HistoryStore(url: FileManager.default.temporaryDirectory.appendingPathComponent("hist-\(UUID().uuidString).json"))
    }
    let t0 = Date(timeIntervalSince1970: 1_800_000_000)

    @Test func keepsLastFour() async throws {
        let s = store()
        for i in 1...6 { try await s.record(app: "Messages", sender: "+44 7700 900001", body: "m\(i)", level: .none, now: t0.addingTimeInterval(Double(i))) }
        let st = await s.state(app: "Messages", sender: "+44 7700 900001", now: t0.addingTimeInterval(10))
        #expect(st.messages.map(\.text) == ["m3", "m4", "m5", "m6"])
    }

    @Test func riskyMessageAgingOutLowersTheLevel() async throws {
        let s = store()
        try await s.record(app: "Messages", sender: "Mama", body: "chain text", level: .loud, now: t0)
        try await s.record(app: "Messages", sender: "Mama", body: "hi", level: .none, now: t0.addingTimeInterval(6 * 86400))
        let day10 = await s.state(app: "Messages", sender: "Mama", now: t0.addingTimeInterval(10 * 86400))
        #expect(day10.level == .none && day10.firstRisky == nil && day10.messages.map(\.text) == ["hi"])
    }

    @Test func unreadableFileIsNeverOverwritten() async throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("hist-\(UUID().uuidString).json")
        try Data("not json".utf8).write(to: url)
        let s = HistoryStore(url: url)
        #expect(await s.state(app: "Messages", sender: "x", now: t0).messages.isEmpty)
        await #expect(throws: HistoryError.self) { try await s.record(app: "Messages", sender: "x", body: "a", level: .none, now: t0) }
        #expect(try String(contentsOf: url, encoding: .utf8) == "not json")
    }

    @Test func bidiMarksDoNotSplitTheThread() async throws {
        let s = store()
        try await s.record(app: "Messages", sender: "\u{202A}+49 1534 1234567\u{202C}", body: "a", level: .quiet, now: t0)
        #expect(await s.state(app: "Messages", sender: "+49 1534 1234567", now: t0).level == .quiet)
    }

    @Test func sevenDayExpiryResetsLevel() async throws {
        let s = store()
        try await s.record(app: "Messages", sender: "x", body: "old", level: .loud, now: t0)
        let fresh = await s.state(app: "Messages", sender: "x", now: t0.addingTimeInterval(6 * 86400))
        #expect(fresh.level == .loud && fresh.messages.count == 1)
        let expired = await s.state(app: "Messages", sender: "x", now: t0.addingTimeInterval(8 * 86400))
        #expect(expired == SenderState())
    }

    @Test func keyIsAppPlusSender() async throws {
        let s = store()
        try await s.record(app: "Messages", sender: "Mama", body: "a", level: .quiet, now: t0)
        #expect(await s.state(app: "WhatsApp", sender: "Mama", now: t0).messages.isEmpty)
        #expect(await s.state(app: "Messages", sender: "Mama", now: t0).messages.count == 1)
    }

    @Test func levelOnlyRisesAndFirstRiskyIsKept() async throws {
        let s = store()
        try await s.record(app: "WhatsApp", sender: "~Lin", body: "opener", level: .none, now: t0)
        try await s.record(app: "WhatsApp", sender: "~Lin", body: "small talk", level: .quiet, now: t0.addingTimeInterval(1))
        try await s.record(app: "WhatsApp", sender: "~Lin", body: "money", level: .loud, now: t0.addingTimeInterval(2))
        try await s.record(app: "WhatsApp", sender: "~Lin", body: "later", level: .none, now: t0.addingTimeInterval(3))
        let st = await s.state(app: "WhatsApp", sender: "~Lin", now: t0.addingTimeInterval(4))
        #expect(st.level == .loud)
        #expect(st.firstRisky?.text == "small talk")
    }

    @Test func clearAllForgetsEverything() async throws {
        let s = store()
        try await s.record(app: "Messages", sender: "No Name", body: "a", level: .loud, now: t0)
        try await s.clearAll()
        #expect(await s.state(app: "Messages", sender: "No Name", now: t0).messages.isEmpty)
    }

    @Test func persistsAcrossInstances() async throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("hist-\(UUID().uuidString).json")
        try await HistoryStore(url: url).record(app: "Messages", sender: "x", body: "a", level: .quiet, now: t0)
        #expect(await HistoryStore(url: url).state(app: "Messages", sender: "x", now: t0).level == .quiet)
    }
}
