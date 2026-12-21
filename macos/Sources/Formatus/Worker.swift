import Foundation

struct Request: Encodable, Sendable {
    let version = 1
    var method: String
    var id: String?
    var text: String?
    var sources: [String]?
    var paths: [String]?
    var path: String?
    var mode: String?
    var preview: Bool?
}

struct Source: Decodable, Identifiable, Sendable {
    let id, name, preview: String
    let records, created: Int
}

struct Job: Decodable, Identifiable, Sendable {
    let id, objective, route, state, phase, summary: String
    let sources, events: [String]
    let created: Int
    var active: Bool { ["Running","Pausing","Cancelling"].contains(state) }
    var usable: Bool { ["Qualified","Experimental","Indexed"].contains(state) }
}

struct ResultData: Decodable, Sendable {
    var jobs: [Job]?
    var sources: [Source]?
    var installed: Bool?
    var free: Int64?
    var answer: String?
    var added: [String]?
}

struct Failure: LocalizedError {
    let errorDescription: String?
    init(_ message: String) { errorDescription = message }
}

struct Reply: Decodable {
    let version: Int
    let error: String?
    let result: ResultData?

    func checked() throws -> ResultData {
        guard version == 1 else { throw Failure("Update the worker and app together.") }
        guard let result else { throw Failure(error ?? "The worker stopped.") }
        return result
    }
}

enum Worker {
    static func call(_ request: Request, resources: URL? = Bundle.main.resourceURL) async throws -> ResultData {
        let process = Process()
        return try await withTaskCancellationHandler {
            try await Task.detached(priority: .userInitiated) {
                guard let resources else { throw Failure("Reinstall the app bundle.") }
                let python = resources.appendingPathComponent("runtime/bin/python3.12").path
                let script = resources.appendingPathComponent("engine/entry.py").path
                guard FileManager.default.isExecutableFile(atPath: python) else {
                    throw Failure("The offline runtime is missing. Open the packaged app.")
                }
                let input = Pipe(), output = Pipe()
                process.executableURL = URL(fileURLWithPath:"/usr/bin/sandbox-exec")
                process.arguments = ["-p","(version 1)(allow default)(deny network*)",python,"-I","-B",script,"rpc"]
                process.environment = ["HOME":NSHomeDirectory(),"LANG":"en_US.UTF-8","PATH":"/usr/bin:/bin"]
                process.currentDirectoryURL = resources
                process.standardInput = input
                process.standardOutput = output
                process.standardError = FileHandle.nullDevice
                let bytes = try JSONEncoder().encode(request)
                guard bytes.count < 65536 else { throw Failure("Select fewer files.") }
                try process.run()
                try input.fileHandleForWriting.write(contentsOf: bytes + Data([10]))
                try input.fileHandleForWriting.close()
                let data = try output.fileHandleForReading.readToEnd() ?? Data()
                process.waitUntilExit()
                guard process.terminationStatus == 0, let reply = try? JSONDecoder().decode(Reply.self, from:data)
                else { throw Failure("The local worker stopped. Refresh to recover saved work.") }
                return try reply.checked()
            }.value
        } onCancel: {
            if process.isRunning { process.terminate() }
        }
    }
}
