import CoreGraphics
import XCTest
@testable import VyomCore

final class CommandsTests: XCTestCase {
    func testNoImplicitDispatch() {
        for text in ["click Send", "type Hello", "focus Mail", "scroll down", "point to File"] {
            XCTAssertEqual(Command.parse(text)?.needsReview, true)
        }
        XCTAssertEqual(Command.parse("Type Hello, WORLD"), .write("Hello, WORLD"))
        XCTAssertEqual(Command.parse("type stop"), .write("stop"))
        for text in ["", "send email", "type x\ny", "type x\ty", "scroll down 100", "scroll up -1", "click", "draw -1 0 30 40"] {
            XCTAssertNil(Command.parse(text))
        }
    }

    func testOverlay() {
        XCTAssertEqual(Command.parse("circle Settings"), .circle("Settings"))
        XCTAssertEqual(Command.parse("Arrow to Help"), .arrow("Help"))
        XCTAssertNil(Command.parse("arrow to "))
        XCTAssertEqual(Command.parse("Draw line from 1 2 to 3 4"), .line(1,2,3,4))
        XCTAssertEqual(Command.parse("highlight Settings"), .highlight("Settings"))
        XCTAssertEqual(Command.parse("scroll down 5"), .scroll(-5))
    }

    func testAmbiguousTarget() {
        let a = Label("Save", .zero), b = Label("Save as", .zero)
        XCTAssertEqual(Label.resolve("save", in: [a,b]), a)
        XCTAssertNil(Label.resolve("sav", in: [a,b]))
        XCTAssertNil(Label.resolve("save", in: [a,a]))
        XCTAssertNil(Label.resolve("delete", in: [a,b]))
    }

    func testTakeover() {
        var session = Session()
        let old = session.interrupt()
        XCTAssertTrue(session.accepts(old))
        session.interrupt(paused: true)
        XCTAssertFalse(session.accepts(old))
        let fresh = session.interrupt()
        XCTAssertFalse(session.accepts(old))
        XCTAssertTrue(session.accepts(fresh))
        session.remember("highlight settings")
        session.forget()
        XCTAssertNil(session.last)
        XCTAssertFalse(session.accepts(fresh))
        XCTAssertFalse(session.escape(at: 0))
        XCTAssertFalse(session.escape(at: 1.01))
        XCTAssertTrue(session.escape(at: 1.8))
    }
}

extension CommandsTests {
    func testRepeatedTargets() {
        let a = Label("Save", .zero), b = Label("Save as", .zero)
        let index = LabelIndex([a, b])
        XCTAssertEqual(index.resolve("SAVE"), a)
        XCTAssertEqual(index.resolve("as"), b)
        XCTAssertNil(index.resolve("as", exactOnly: true))
        XCTAssertNil(index.resolve("sav"))
        XCTAssertNil(LabelIndex([a,a]).resolve("save"))
    }
}

extension CommandsTests {
    func testVoiceScope() {
        let permit = ScrollPermit(pid: 42, now: 1)
        XCTAssertEqual(permit.direction(for: "Scroll up", front: 42, now: 2), 6)
        XCTAssertNil(permit.direction(for: "scroll down", front: 42, now: 16))
        XCTAssertNil(permit.direction(for: "scroll down", front: 43, now: 3))
        for instruction in ["click Delete", "type X", "focus Finder", "scroll up 20", "don't scroll up"] {
            XCTAssertNil(permit.direction(for: instruction, front: 42, now: 3))
        }
    }
}

extension CommandsTests {
    func testFastPathMatchesGeneralParser() {
        for verb in ["click", "Click on", "TYPE", "Highlight", "find", "focus", "annotate", "scroll", "stop", ""] {
            for value in ["", " ", " X", "X ", "Item 42", "ON File", "on", "x\ny", "\t", "\u{0}", "\u{7f}",
                          "नमस्ते", "👋🏾", "e\u{301}", String(repeating: "a", count: 1494), String(repeating: "a", count: 1501)] {
                let input = verb + " " + value
                XCTAssertEqual(Command.parse(input), Command.parseGeneral(input))
            }
        }
    }
}

extension CommandsTests {
    func testWorkflow() {
        XCTAssertEqual(WorkflowStep.parse("focus Demo | seek Details | verify Details"),
                       [.focus("Demo"), .seek("Details"), .verify("Details")])
        XCTAssertNil(WorkflowStep.parse("focus Demo | click Reveal | seek Done"))
        XCTAssertEqual(WorkflowStep.parse("focus Notes | click Format | verify Font | focus Mail"),
                       [.focus("Notes"), .click("Format"), .verify("Font"), .focus("Mail")])
        for invalid in ["click File", "focus X | click Go", "focus X | click OK | focus Y",
                        "focus A | type secret", "focus A\nclick X", "focus A | verify ",
                        Array(repeating: "focus A", count: 13).joined(separator: " | ")] {
            XCTAssertNil(WorkflowStep.parse(invalid))
        }
    }
}

extension CommandsTests {
    func testAssessmentRequiresEvidence() {
        XCTAssertTrue(Assessment.describe(#"{"verdict":"met","evidence":"Saved banner","suggestion":""}"#).hasPrefix("Unverified visual match · Saved"))
        for invalid in ["", "click File", #"{"verdict":"met","evidence":"","suggestion":""}"#,
                        #"{"verdict":"approved","evidence":"yes","suggestion":"click"}"#] {
            XCTAssertTrue(Assessment.describe(invalid).hasPrefix("Unknown"))
        }
    }
}

extension CommandsTests {
    func testGoalRecovery() throws {
        func proposal(_ text: String, _ prior: Goal? = nil) -> Goal? {
            Goal(json: "{\"workflow\":\"\(text)\"}", request: "See result", model: "local", prior: prior)
        }
        let goal = try XCTUnwrap(proposal("focus Demo | click Reveal | verify Done"))
        let next = try XCTUnwrap(proposal("focus Demo | click View | verify Done", goal))
        XCTAssertEqual(next.attempt, 2)
        XCTAssertNil(proposal("focus Demo | verify Done", next))
        for invalid in ["focus Demo", "focus Demo | verify Other", "focus Other | verify Done",
                        "focus Demo | click reveal | verify Done", "focus Demo | type bad | verify Done"] {
            XCTAssertNil(proposal(invalid, goal))
        }
    }
}

extension CommandsTests {
    func testFileCheck() async throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: url) }
        try Data("before".utf8).write(to: url)
        let check = try FileCheck(url)
        try Data("after".utf8).write(to: url, options: .atomic)
        try await check.verify()
        let unchanged = try FileCheck(url)
        do {
            try await unchanged.verify()
            XCTFail("Unchanged file accepted")
        } catch FileCheck.Failure.unchanged {}
    }
}
