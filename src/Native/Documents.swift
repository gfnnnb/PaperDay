import AppKit
import SwiftUI
import UniformTypeIdentifiers

struct DocumentUpdate: Decodable {
    let uid,task,path,notice,recordPath:String
    let archived:Int64
    let hasPDF,hasTranslation,hasReview,legacyTranslation:Bool
    let notePath:String?
    let hasReport:Bool?
}

struct PendingPDF {
    let task, reason:String
    var action:String {
        switch task {
        case "review": "精读"
        case "translate": "翻译"
        default: "打开"
        }
    }
}

extension Paper {
    func browserOriginal(browserOnly:Bool) -> URL? {
        guard browserOnly, hasPDF != true else {return nil}
        return [pdf,original,url].lazy.compactMap(Self.sourceURL).first
    }

    var browserOriginal:URL? {
        guard hasPDF != true, let resources=Bundle.main.resourceURL else {return nil}
        return browserOriginal(browserOnly:DocumentRuntime.command(for:"document", resources:resources).browserOnly)
    }
}

extension Desk {
    var busy:Bool {removing || isRunning || !documentProgress.isEmpty}
    var unreadCount:Int {lib.filed.filter{!$0.inArchive && $0.finished==0}.count}
    var inboxCount:Int {lib.filed.filter{!$0.inArchive}.count}

    func beginDocument(_ task:String,p:Paper,path:String=""){
        guard !busy && !saving && !waiting else {say("请等当前任务结束");return}
        documentProgress="正在准备文献"
        let updateNote=autoNotes && (task=="review" || (task=="translate" && p.hasReport==true))
        let destination=task=="note" || updateNote ? vault:""
        transmit?(["cmd":"document","task":task,"uid":p.uid,"path":path,"vault":destination])
    }

    func attach(_ p:Paper,then task:String="attach") {
        guard let win=hostWindow,!busy else{return}
        let dialog=NSOpenPanel()
        dialog.allowedContentTypes=[.pdf]
        dialog.canChooseDirectories=false
        dialog.allowsMultipleSelection=false
        dialog.prompt=task=="attach" ? "关联 PDF" : "选择 PDF"
        dialog.message="为「"+(p.zh.isEmpty ? p.title:p.zh)+"」选择原文。保留原件，资料库只保存副本。"
        dialog.beginSheetModal(for:win){answer in
            guard answer == .OK,let url=dialog.url else{return}
            if task=="translate" || task=="review" {
                self.confirmAnalysis(task,p,file:url)
            }else{
                self.beginDocument(task,p:p,path:url.path)
            }
        }
    }

    func request(_ task:String,_ p:Paper){
        guard !busy else {say("请等当前任务结束");return}
        if task=="translate" && p.hasTranslation==true {beginDocument("showTranslation",p:p);return}
        if task=="review" && p.hasReview==true {beginDocument("showReview",p:p);return}
        if task=="open",let url=p.browserOriginal {
            if NSWorkspace.shared.open(url) {markOnOpen(p.uid)}
            else {say("无法在浏览器打开原文")}
            return
        }
        if !p.canOpen || (p.hasPDF != true && pendingPDF[p.uid] != nil) {
            if task=="open" && !p.canOpen {attach(p);return}
            let reason=pendingPDF[p.uid]?.reason ?? "暂无 PDF 直链，请先手动下载原文"
            pendingPDF[p.uid]=PendingPDF(task:task,reason:reason)
            return
        }
        if task=="open" {beginDocument(task,p:p);return}
        confirmAnalysis(task,p)
    }

    func confirmAnalysis(_ task:String,_ p:Paper,file:URL?=nil){
        guard let win=hostWindow else{return}
        let alert=NSAlert()
        let translation=task=="translate"
        let remote=p.hasPDF != true && file==nil
        let title=translation ? "翻译":"精读"
        alert.messageText=translation ? "生成中文版 PDF？":"生成精读笔记？"
        let detail=translation ? "按原稿的纸张和栏数排版，保留图表、公式和章节书签。无法可靠提取的内容会附上原页。":"整理研究问题、方法、关键实验、基线和局限，附实验对比表与原文页码。"
        let source=file.map{"将关联「"+$0.lastPathComponent+"」。"} ?? (remote ? "将先尝试下载原文，失败后可手动选择 PDF。":"")
        let upgrade=translation && p.legacyTranslation==true ? "旧译文和批注会保留在历史版本，批注不会自动迁移。":""
        let note = !autoNotes || vault.isEmpty ? "" : translation
            ? (p.hasReport==true ? "翻译完成后会为已有的 Obsidian 笔记补上中文版链接。":"")
            : "精读完成后会写入 "+vault+"/PaperDay。"
        let shared=translation ? "PDF 中可提取的文字和内置翻译规则":"PDF 中可提取的文字"
        alert.informativeText=source+upgrade+detail+note+"\n\n确认后将"+shared+"分批发送给 Codex，使用订阅额度。请确认可以分享这些内容。生成后自动打开 PDF。"
        alert.addButton(withTitle:(remote ? "下载并":"开始")+title)
        alert.addButton(withTitle:"取消")
        if remote {alert.addButton(withTitle:"选择本机 PDF…")}
        alert.beginSheetModal(for:win){result in
            if result == .alertFirstButtonReturn {
                self.beginDocument(task,p:p,path:file?.path ?? "")
            }else if result == .alertThirdButtonReturn {
                self.attach(p,then:task)
            }
        }
    }

    func sourceReady(_ uid:String){
        pendingPDF[uid]=nil
        guard let i=lib.papers.firstIndex(where:{$0.uid==uid}),lib.papers[i].hasPDF != true else{return}
        lib.papers[i].hasPDF=true
        refilter()
    }

    func confirmRemoval(_ paper:Paper) {
        guard let win=hostWindow,win.attachedSheet==nil,current?.uid==paper.uid else{return}
        guard !busy,!saving,!waiting,!checking else {say("请等当前操作完成");return}
        let alert=NSAlert()
        alert.alertStyle = .warning
        alert.messageText="移除这篇论文？"
        let title=paper.zh.isEmpty ? paper.title:paper.zh
        let shown=title.count>96 ? String(title.prefix(95))+"…":title
        alert.informativeText="「"+shown+"」将从论文库、收藏、归档和推荐历史中移除。\n\nPaperDay 保存的原文、译文、精读笔记、缓存和可核实的归档副本会移到废纸篓。导入前的原件和 Obsidian 笔记会保留。"
        let cancel=alert.addButton(withTitle:"取消")
        let remove=alert.addButton(withTitle:"移除论文")
        remove.hasDestructiveAction=true
        remove.keyEquivalent=""
        cancel.keyEquivalent="\u{1b}"
        alert.window.defaultButtonCell=cancel.cell as? NSButtonCell
        alert.beginSheetModal(for:win){answer in
            guard answer == .alertSecondButtonReturn else{return}
            guard self.current?.uid==paper.uid,!self.busy,!self.waiting,!self.saving,!self.checking
            else {self.say("论文或任务状态已变，请重新确认");return}
            self.removing=true
            self.transmit?(["cmd":"remove","uid":paper.uid,"confirmed":true])
        }
    }

    func archive(_ p:Paper) {
        if p.inArchive {beginDocument("restore",p:p);return}
        guard let win=hostWindow else{return}
        let alert=NSAlert()
        alert.messageText="归档这篇论文？"
        let destination=lib.archiveRoot.map{($0 as NSString).abbreviatingWithTildeInPath} ?? "已归档"
        alert.informativeText="文献会移入「已归档」，当前阅读状态不变。文献记录和已有文件会按项目复制到「"+destination+"」，不下载原文，也不覆盖同名文件。移出归档时保留磁盘文件。"
        alert.addButton(withTitle:"归档")
        alert.addButton(withTitle:"取消")
        alert.beginSheetModal(for:win){answer in
            if answer == .alertFirstButtonReturn {self.beginDocument("archive",p:p)}
        }
    }

    func acceptDocument(_ result:DocumentUpdate){
        documentProgress="";stopping=false
        guard let i=lib.papers.firstIndex(where:{$0.uid==result.uid}) else{return}
        lib.papers[i].archived=result.archived
        lib.papers[i].recordPath=result.recordPath
        lib.papers[i].hasPDF=result.hasPDF
        lib.papers[i].hasTranslation=result.hasTranslation
        lib.papers[i].hasReview=result.hasReview
        lib.papers[i].hasReport=result.hasReport
        lib.papers[i].legacyTranslation=result.legacyTranslation
        refilter()
        if !result.notice.isEmpty {say(result.notice)}
        else if result.task=="archive" {say("已归档至「"+lib.papers[i].projectName+"」")}
        if result.task=="note",let path=result.notePath,!path.isEmpty{Vault.open(path);return}
        if result.task=="attach" {
            if result.notice.isEmpty {say("已关联原文，阅读状态未变")}
        }else if !result.path.isEmpty {
            openPDF(result.path,readID:["open","showTranslation"].contains(result.task) ? result.uid:nil)
        }
    }

    func openPDF(_ path:String,readID:String?) {
        let url=URL(fileURLWithPath:path)
        guard url.pathExtension.lowercased()=="pdf",FileManager.default.fileExists(atPath:path) else {
            say("PDF 文件不可用");return
        }
        Task { @MainActor in
            let workspace=NSWorkspace.shared
            let wps=workspace.urlForApplication(withBundleIdentifier:"com.kingsoft.wpsoffice.mac")
            let fallback=workspace.urlForApplication(toOpen:url)
            let opened=await tryPDFReaders(wps:wps,fallback:fallback,readID:readID){reader in
                (try? await workspace.open([url],withApplicationAt:reader,configuration:NSWorkspace.OpenConfiguration())) != nil
            }
            if !opened {
                workspace.activateFileViewerSelecting([url])
                say("无法打开 PDF，已在访达中定位")
            }
        }
    }

    func markOnOpen(_ readID:String?) {
        // The user may have finished or removed the paper while its reader launched.
        if let id=readID,lib.papers.first(where:{$0.uid==id})?.finished==0 {
            transmit?(["cmd":"mark","uid":id,"field":"finished","value":false,"reading":true,"onOpen":true])
        }
    }

    func tryPDFReaders(wps:URL?,fallback:URL?,readID:String?,open:(URL) async -> Bool) async -> Bool {
        for reader in [wps,fallback == wps ? nil:fallback].compactMap({$0}) {
            guard await open(reader) else{continue}
            markOnOpen(readID)
            return true
        }
        return false
    }
}

struct ManualPDFBar:View {
    @EnvironmentObject var d:Desk
    let p:Paper
    let pending:PendingPDF
    var body:some View {
        let link = !p.pdf.isEmpty ? p.pdf : (p.original.isEmpty ? p.url : p.original)
        VStack(alignment:.leading,spacing:9) {
            HStack {
                Text(pending.reason).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                Spacer()
                Tool("xmark","稍后再说"){d.pendingPDF[p.uid]=nil}
            }
            HStack(spacing:10) {
                if !link.isEmpty {
                    Button("去下载"){d.open(link)}.glassControl().help("在浏览器获取原文")
                }
                Button("选择 PDF 继续"+pending.action+"…"){d.attach(p,then:pending.task)}.glassControl(primary:true)
                if !p.pdf.isEmpty {
                    Button("重试"){d.pendingPDF[p.uid]=nil;d.request(pending.task,p)}
                        .buttonStyle(.plain).foregroundStyle(accent)
                }
            }
        }.padding(.horizontal,20).padding(.vertical,10)
        .background(accent.opacity(0.055)).disabled(d.busy)
    }
}

struct DocumentBar:View {
    @EnvironmentObject var d:Desk
    let p:Paper
    let compact:Bool
    var body:some View{
        let canOpen=p.canOpen || p.browserOriginal != nil
        HStack(spacing:compact ? 4:9){
            Button{d.request("translate",p)}label:{
                HStack(spacing:7){
                    Image(systemName:p.hasTranslation==true ? "book":"character.bubble")
                    Text(p.hasTranslation==true ? "读中文版":"翻译成中文")
                }.font(.system(size:14,weight:.semibold)).padding(.horizontal,compact ? 13:18)
                    .frame(height:38).contentShape(Capsule())
            }.buttonStyle(CoverButton())
                .help(p.hasTranslation==true ? "打开中文版，首次打开标为阅读中":"用 paper-translate-html 生成中文 PDF")
            Button{d.request("review",p)}label:{
                Text(p.hasReview==true ? "看精读":"精读").font(.system(size:14,weight:.medium))
                    .padding(.horizontal,compact ? 12:16).frame(height:38)
                    .background(.primary.opacity(0.065),in:Capsule())
            }.buttonStyle(QuietButton(radius:19))
                .help(p.hasReview==true ? "打开精读笔记":"整理关键实验、基线与结果，附引句和页码")
            Button{d.request("open",p)}label:{
                Text(canOpen ? "原文":"关联 PDF").font(.system(size:14,weight:.medium))
                    .padding(.horizontal,10).frame(height:36)
            }.buttonStyle(QuietButton(radius:18))
                .help(canOpen ? "打开原文，首次打开标为阅读中":"选择已下载的本机 PDF")
            Spacer(minLength:0)
            QuietIcon(p.inArchive ? "tray.and.arrow.up":"archivebox",p.inArchive ? "移出归档":"归档"){d.archive(p)}
            Menu{
                Button("项目与标签…"){d.editLabels(p)}
                if p.hasPDF != true {Button("关联本机 PDF…"){d.attach(p)}}
                if p.legacyTranslation==true && p.hasPDF==true {
                    Button("用翻译 Skill 重新翻译…"){d.confirmAnalysis("translate",p)}
                }
                if p.hasReview==true && p.hasReport != true {
                    Button("生成新版实验精读…"){d.confirmAnalysis("review",p)}
                }
                Divider()
                Button("写入并打开 Obsidian 笔记"){
                    if Vault.valid(d.vault){d.beginDocument("note",p:p)}else{d.panel = .notes}
                }
                Button("复制 Markdown 笔记"){d.copyPaper()}
                Button("导出当前列表为 Markdown（\(d.visible.count) 篇）…"){d.exportNotes()}
                if !p.url.isEmpty || !p.original.isEmpty || p.recordPath?.isEmpty==false {Divider()}
                if !p.url.isEmpty {Button("查看来源网页"){d.open(p.url)}}
                if !p.original.isEmpty && p.original != p.url {Button("查看原文网页"){d.open(p.original)}}
                if let path=p.recordPath,!path.isEmpty {
                    Button("在访达中显示文献记录"){
                        NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:path)])
                    }
                }
                Divider()
                Button(role:.destructive){d.confirmRemoval(p)}label:{
                    Label("移除论文…",systemImage:"trash")
                }
            }label:{
                Image(systemName:"ellipsis").font(.system(size:16,weight:.semibold)).frame(width:34,height:34)
            }.menuStyle(.borderlessButton).menuIndicator(.hidden).frame(width:34,height:34)
                .contentShape(Circle()).accessibilityLabel("更多操作").help("项目、标签、笔记、导出与移除论文")
        }.controlSize(.large).disabled(d.busy)
    }
}

struct DocumentStatus:View {
    @EnvironmentObject var d:Desk
    var body:some View{
        HStack(spacing:12){
            ProgressView().controlSize(.small)
            Text(d.stopping ? "正在停止":d.documentProgress).font(.callout)
            Button("停止"){d.stop()}.disabled(d.stopping).buttonStyle(.plain).foregroundStyle(accent)
        }.padding(.horizontal,17).padding(.vertical,10).crystal(23)
    }
}
