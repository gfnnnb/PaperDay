import Foundation

enum DocumentRuntime {
    private static let system = URL(fileURLWithPath: "/usr/bin/python3")

    static func command(for operation: String, resources: URL,
                        env: [String:String] = ProcessInfo.processInfo.environment,
                        executable: (String) -> Bool = FileManager.default.isExecutableFile(atPath:))
        -> (program: URL, arguments: [String], usesCore: Bool) {
        let interpreter = python(for:operation,env:env,executable:executable)
        let core = resources.deletingLastPathComponent().appendingPathComponent("Helpers/PaperDayCore")
        // The standalone core has its own entry point. An installed PDF environment
        // still runs the bundled scripts so it can provide its optional libraries.
        if interpreter == system && executable(core.path) {return (core, [], true)}
        return (interpreter, ["-I","-B",resources.appendingPathComponent("launch.py").path], false)
    }

    static func python(for operation: String,
                       home: URL = FileManager.default.homeDirectoryForCurrentUser,
                       env: [String:String] = ProcessInfo.processInfo.environment,
                       executable: (String) -> Bool = FileManager.default.isExecutableFile(atPath:)) -> URL {
        guard ["document","import"].contains(operation) else {return system}
        let support = home.appendingPathComponent("Library/Application Support")
        let runtime = env["PAPERDAY_RUNTIME"].map { URL(fileURLWithPath: $0) }
            ?? support.appendingPathComponent("PaperDay/runtime")
        let python = runtime.appendingPathComponent("python/bin/python")
        if executable(python.path) {return python}
        let legacy = support.appendingPathComponent("CodexResearchSkills/python/bin/python")
        return env["PAPERDAY_RUNTIME"] == nil && executable(legacy.path) ? legacy : system
    }
}
