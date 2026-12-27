import AppKit
import SwiftUI

@MainActor
final class App: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window:NSWindow!
    let desk=Desk()
    var generation:Process?
    var stopRequested=false
    var timer:Timer?
    let resources=Bundle.main.resourceURL!
    var running:Bool {desk.busy}

    func applicationDidFinishLaunching(_ note:Notification){
        NSApp.setActivationPolicy(.regular)
        buildMenu()
        let frame=NSScreen.main?.visibleFrame ?? NSRect(x:0,y:0,width:1400,height:900)
        let size=NSSize(width:min(1140,frame.width-32),height:min(784,frame.height-32))
        window=NSWindow(contentRect:NSRect(origin:.zero,size:size),styleMask:[.titled,.closable,.miniaturizable,.resizable,.fullSizeContentView], backing:.buffered,defer:false)
        window.title="PaperDay"
        window.titlebarAppearsTransparent=true
        window.titleVisibility = .hidden
        window.titlebarSeparatorStyle = .none
        window.isMovableByWindowBackground=true
        window.minSize=NSSize(width:886,height:600)
        window.isReleasedWhenClosed=false
        window.delegate=self
        desk.hostWindow=window
        desk.transmit={ [weak self] msg in self?.dispatch(msg) }
        desk.cancelRun={ [weak self] in self?.cancel() }
        let host=NSHostingView(rootView:Shell().environmentObject(desk))
        host.sizingOptions=[]
        window.contentView=host
        window.center()
        window.setFrameAutosaveName("PaperDay.Main")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        timer=Timer.scheduledTimer(withTimeInterval:60,repeats:true){[weak self] _ in
            Task{@MainActor in if NSApp.isActive{self?.desk.sync()}}
        }
        desk.load()
    }
    func applicationDidBecomeActive(_ notification:Notification){desk.sync()}
    func applicationShouldHandleReopen(_ app: NSApplication, hasVisibleWindows visible: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return !running
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if desk.removing {desk.say("正在移除论文，请稍候");return .terminateCancel}
        if running {
            let alert=NSAlert()
            alert.messageText=desk.isRunning ? "正在生成推荐":"正在处理文献"
            alert.informativeText="关闭窗口后任务仍会继续，完成后自动退出。"
            alert.addButton(withTitle:"继续处理")
            alert.addButton(withTitle:"停止并退出")
            if alert.runModal() == .alertSecondButtonReturn {
                cancel()
                window.orderOut(nil)
            }
            return .terminateCancel
        }
        return .terminateNow
    }

    func buildMenu() {
        let menu=NSMenu()
        NSApp.mainMenu=menu
        func section(_ name:String) -> NSMenu {
            let item=NSMenuItem()
            menu.addItem(item)
            let sub=NSMenu(title:name)
            item.submenu=sub
            return sub
        }
        let main=section("PaperDay")
        main.addItem(withTitle:"关于 PaperDay",action:#selector(NSApplication.orderFrontStandardAboutPanel(_:)),keyEquivalent:"")
        main.addItem(withTitle:"偏好设置…",action:#selector(settings),keyEquivalent:",").target=self
        main.addItem(.separator())
        main.addItem(withTitle:"隐藏 PaperDay",action:#selector(NSApplication.hide(_:)),keyEquivalent:"h")
        main.addItem(withTitle:"退出 PaperDay",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        let edit=section("编辑")
        for (title,sel,key) in [("撤销","undo:","z"),("重做","redo:","Z"),("剪切","cut:","x"),("复制","copy:","c"),("粘贴","paste:","v"),("全选","selectAll:","a")] {
            edit.addItem(withTitle:title,action:Selector(sel),keyEquivalent:key)
        }
        let win=section("窗口")
        NSApp.windowsMenu=win
        win.addItem(withTitle:"最小化",action:#selector(NSWindow.performMiniaturize(_:)),keyEquivalent:"m")
        win.addItem(withTitle:"关闭窗口",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
    }

    func cancel() {
        guard running else { return }
        stopRequested = true
        if let child=generation, child.isRunning {
            let pid=child.processIdentifier
            if pid>1 && getpgid(pid)==pid {
                _=kill(-pid,SIGTERM)
            } else {child.terminate()}
        }
    }


    @objc func settings() {
        if desk.ready && !desk.busy && desk.panel==nil && window.attachedSheet==nil {desk.panel = .settings}
    }
    func dispatch(_ msg:[String:Any]) {
        guard let op=msg["cmd"] as? String,let input=try? JSONSerialization.data(withJSONObject:msg) else{return}
        let isRun=op=="saveGenerate" || op=="document"
        if isRun {stopRequested=false;generation=nil}
        let resourceDirectory = resources
        DispatchQueue.global(qos:.userInitiated).async { [self] in
            defer {
                if isRun || op=="remove" { DispatchQueue.main.async { [self] in
                    if isRun {generation=nil}
                    if !window.isVisible && !window.isMiniaturized && !NSApp.isHidden { NSApp.terminate(nil) }
                }}
            }
            let task=Process(), writer=Pipe(), reader=Pipe()
            let command = DocumentRuntime.command(for:op, resources:resourceDirectory)
            task.executableURL = command.program
            task.arguments = command.arguments
            task.currentDirectoryURL = resourceDirectory
            task.standardInput=writer
            task.standardOutput=reader
            task.standardError=FileHandle.standardError
            do {
                try task.run()
                if isRun { DispatchQueue.main.async { [self] in
                    generation=task
                    if stopRequested {cancel()}
                }}
                try writer.fileHandleForWriting.write(contentsOf:input)
                try writer.fileHandleForWriting.close()
                var buffered=Data(), gotFinal=false
                while true {
                    let chunk=reader.fileHandleForReading.availableData
                    if chunk.isEmpty {break}
                    buffered.append(chunk)
                    while let end=buffered.firstIndex(of:10) {
                        let line=Data(buffered[..<end])
                        buffered.removeSubrange(...end)
                        if let obj=try? JSONSerialization.jsonObject(with:line) as? [String:Any],let ev=obj["event"] as? String {
                            if ev != "progress" && ev != "started" && ev != "sourceReady" { gotFinal=true }
                            DispatchQueue.main.async {self.desk.receive(obj,cmd:op)}
                        }
                    }
                }
                task.waitUntilExit()
                if !gotFinal {
                    if isRun && DispatchQueue.main.sync(execute: { self.stopRequested }) {
                        DispatchQueue.main.async {self.desk.receive(["event":"cancelled"],cmd:op)}
                    } else {DispatchQueue.main.async {self.desk.fail(op,"本地服务意外退出，请检查应用和文档运行环境。")}}
                }
            } catch { DispatchQueue.main.async {self.desk.fail(op,"无法启动本地服务，请确认应用已完整安装。")} }
        }
    }
}
let app=NSApplication.shared
let delegate=MainActor.assumeIsolated {App()}
app.delegate=delegate
app.run()
