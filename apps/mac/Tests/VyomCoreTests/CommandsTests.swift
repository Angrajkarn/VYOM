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
