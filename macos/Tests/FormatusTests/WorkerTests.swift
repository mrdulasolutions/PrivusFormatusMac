import Foundation
import Testing
@testable import Formatus

@Test func mismatchedVersion() {
    #expect(throws: Failure.self) { _ = try Reply(version:2,error:nil,result:ResultData()).checked() }
}

@Test func destinations() {
    #expect(Destination.allCases.map(\.rawValue) == ["Create","Models","Knowledge","Settings"])
}

@Test func experimentalIsDistinct() throws {
    let object = #"{"id":"1","objective":"task","route":"Fine-tuned","state":"Experimental","phase":"","summary":"","created":1,"events":[],"sources":[]}"#
    let job = try JSONDecoder().decode(Job.self, from:Data(object.utf8))
    #expect(job.usable && !job.active && job.state != "Qualified")
}

@Test func bundledReadOnlyHandshake() async throws {
    if let path = ProcessInfo.processInfo.environment["FORMATUS_RESOURCES"] {
        let state = try await Worker.call(Request(method:"state"),resources:URL(fileURLWithPath:path))
        #expect(state.jobs != nil && state.free != nil)
    } else {
        await #expect(throws: Failure.self) {
            _ = try await Worker.call(Request(method:"state"),resources:nil)
        }
    }
}
