// A single recoverable Finder trash operation for one staged PaperDay folder.
import Foundation

let fm = FileManager.default
let userRoot = fm.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/PaperDay")
let env = ProcessInfo.processInfo.environment
let root = env["PAPERDAY_HOME"].map { URL(fileURLWithPath:$0) } ?? userRoot
let stage = root.appendingPathComponent("removing").standardizedFileURL
guard CommandLine.arguments.count == 2 else {exit(2)}
let url = URL(fileURLWithPath: CommandLine.arguments[1]).standardizedFileURL
guard url.deletingLastPathComponent().path == stage.path,
      url.lastPathComponent.hasPrefix("PaperDay - "),
      let values = try? url.resourceValues(forKeys:[.isDirectoryKey, .isSymbolicLinkKey]),
      values.isDirectory == true, values.isSymbolicLink == false else {exit(2)}
do {
    var result:NSURL?
    try fm.trashItem(at:url, resultingItemURL:&result)
    if let path = result?.path {FileHandle.standardOutput.write(Data(path.utf8))}
} catch {
    FileHandle.standardError.write(Data(error.localizedDescription.utf8))
    exit(1)
}
