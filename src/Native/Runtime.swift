import Foundation

enum DocumentRuntime {
    static func python(for operation: String,
                       home: URL = FileManager.default.homeDirectoryForCurrentUser,
                       env: [String:String] = ProcessInfo.processInfo.environment,
                       executable: (String) -> Bool = FileManager.default.isExecutableFile(atPath:)) -> URL {
        let system = URL(fileURLWithPath: "/usr/bin/python3")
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
