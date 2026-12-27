import AppKit
import SwiftUI
import UniformTypeIdentifiers

struct Setup: Codable, Equatable {
    var name:String?
    var project:String?
    var topic:String
    var venues:[String]
    var year:String
    var count:Int
    var auto:Bool?
    var at:String?
    static let initial=Setup(topic:"",venues:[],year:"latest",count:1,auto:false,at:"08:00")
    var title:String {topic.isEmpty ? "不限方向" : topic}
    var object: [String:Any] {
        var out:[String:Any]=["topic":topic,"venues":venues,"year":year,"count":count]
        if let name {out["name"]=name}
        if let project,!project.isEmpty {out["project"]=project}
        if let auto {out["auto"]=auto}
        if let at {out["at"]=at}
        return out
    }
    var cleanProfile:Setup {var c=self; c.auto=nil; c.at=nil; c.name=nil; return c}
}

struct Issue: Codable, Identifiable {
    struct Volume:Codable {var name:String; var year:String; var count:Int}
    var id:Int
    var day:String
    var time:String
    var topic:String
    var project:String?
    var venues:[String]
    var year:String
    var total:Int
    var requested:Int?
    var originalCount:Int?
    var matched:Int
    var candidates:Int
    var abstracts:Int
    var volumes:[Volume]
    var automatic:Bool
    var notes:[String]
}
struct Paper:Codable,Identifiable {
    var id:String {uid}
    var uid:String
    var issue:Int
    var saved:Int64
    var finished:Int64
    var archived:Int64?
    var recordPath:String?
    var hasPDF:Bool?
    var hasTranslation:Bool?
    var legacyTranslation:Bool?
    var hasReview:Bool?
    var hasReport:Bool?
    var tags:[String]?
    var project:String?
    var manual:Bool?
    var feedback:String?
    var hidden:Bool {feedback=="dislike"}
    var highlights:[String]?
    var zhAbstract:String?
    var points:[String] {
        if let highlights,!highlights.isEmpty {return highlights}
        return [method,result,why].filter{!$0.isEmpty}
    }
    var preview:String {points.first ?? zhAbstract ?? authors}
    var status:ReadFilter {finished>0 ? .read:(finished<0 ? .reading:.unread)}
    // Translation is opt-in. No additional bookmark is required for the project list.
    var inReadingQueue:Bool {hasTranslation == true && finished <= 0 && feedback == nil}
    var projectKey:String {project ?? ""}
    var projectName:String {projectKey.isEmpty ? "未分组":projectKey}
    var inArchive:Bool {(archived ?? 0)>0}
    var canOpen:Bool {hasPDF==true || !pdf.isEmpty}
    static func sourceURL(_ link:String) -> URL? {
        let allowed=["neurips.cc","iclr.cc","icml.cc","cvpr.thecvf.com","openaccess.thecvf.com","arxiv.org","doi.org","openreview.net","api2.openreview.net","proceedings.neurips.cc","papers.nips.cc","proceedings.mlr.press"]
        guard let url=URL(string:link),url.scheme=="https",let host=url.host,allowed.contains(host),url.user==nil,url.password==nil,url.port==nil else {return nil}
        return url
    }
    var title:String
    var venue:String
    var year:String
    var url:String
    var authors:String
    var abstract:String
    var original:String
    var pdf:String
    var published:String
    var zh:String
    var why:String
    var method:String
    var result:String
    var evidence:String
    var tag:String
    var label:String {venue+" "+(published.isEmpty ? year : published)}
    var markdown:String {
        ["# "+(zh.isEmpty ? title:zh),label,authors,project,tags?.joined(separator:" · "),
         points.isEmpty ? nil:"## 论文亮点",points.map{"- "+$0}.joined(separator:"\n"),
         (zhAbstract ?? "").isEmpty ? nil:"## 中文摘要",zhAbstract,
         url.isEmpty ? nil : "[来源](\(url))",original.isEmpty ? nil : "[原文](\(original))",
         pdf.isEmpty ? nil : "[PDF](\(pdf))",manual == true ? nil:"*Codex 根据公开元数据整理，请核对原论文。*"]
            .compactMap{$0}.filter{!$0.isEmpty}.joined(separator:"\n\n")
    }
}
struct Library:Decodable {
    var filed:[Paper] {papers.filter{!$0.hidden}}
    func projectQueue(_ name:String)->[Paper] {
        papers.filter { ($0.project ?? "") == name && $0.inReadingQueue }
    }
    var archiveRoot:String?
    var config:Setup
    var profiles:[Setup]
    var issues:[Issue]
    var papers:[Paper]
    var today:String
    var connected:Bool?
    var journals:[String]
    var conferences:[String]
    var error:String
    static let empty=Library(config:.initial,profiles:[],issues:[],papers:[],today:"",connected:false,journals:[],conferences:[],error:"")
}

enum Page:String,CaseIterable {
    case today="今日推荐", library="论文库", saved="我的收藏", archive="已归档", history="推荐历史"
    var glyph:String {
        switch self {case .today: "sun.max.fill";case .library:"books.vertical.fill";case .saved:"bookmark.fill";case .archive:"archivebox.fill";case .history:"clock.arrow.circlepath"}
    }
}
enum Panel: Identifiable {
    case settings, sources, profiles, profile(Int?), issue, add, labels(String), notes
    var id:String {String(describing:self)}
}
enum ReadFilter:String, CaseIterable {case all="全部状态", unread="未读", reading="阅读中", read="已读"}

@MainActor
final class Desk:ObservableObject {
    @Published var lib=Library.empty
    @Published var draft=Setup.initial
    @Published var ready=false
    @Published var page=Page.today
    @Published var project:String?
    @Published var archiveProject:String? {didSet{refilter()}}
    var archiveProjects:[String] {
        Array(Set(lib.filed.filter(\.inArchive).map(\.projectKey))).sorted {
            if $0.isEmpty || $1.isEmpty {return !$0.isEmpty && $1.isEmpty}
            return $0.localizedStandardCompare($1) == .orderedAscending
        }
    }
    var archiveFolder:URL? {
        guard page == .archive else{return nil}
        if archiveProject != nil || archiveProjects.count==1,
           let path=(current ?? lib.filed.first{$0.inArchive && (archiveProject==nil || $0.projectKey==archiveProject)})?.recordPath,
           !path.isEmpty {
            return URL(fileURLWithPath:path).deletingLastPathComponent().deletingLastPathComponent()
        }
        guard let root=lib.archiveRoot,!archiveProjects.isEmpty else{return nil}
        return URL(fileURLWithPath:root)
    }
    var projects:[String] {
        let names=lib.filed.compactMap(\.project)+lib.profiles.compactMap(\.project)+[lib.config.project ?? ""]
        return Set(names.filter{!$0.isEmpty}).sorted{$0.localizedStandardCompare($1) == .orderedAscending}
    }
    var projectTitle:String {project?.isEmpty == true ? "未分组":project ?? ""}
    @Published var editing=true
    @Published var sidebar=true
    @Published var focus=false
    @Published var selected:String?
    @Published var historyID:Int?
    @Published var query="" {didSet{refilter()}}
    @Published var venue="" {didSet{refilter()}}
    @Published var readFilter=ReadFilter.all {didSet{refilter()}}
    @Published var searchToken=0
    @Published var tagFilter="" {didSet{refilter()}}
    @Published var fileFilter=FileFilter.all {didSet{refilter()}}
    @Published var importURL:URL?
    @Published var formError=""
    @Published var vault=Vault.preferences?.string(forKey:"notesVault") ?? ""
    @Published var autoNotes=Vault.preferences?.bool(forKey:"autoNotes") ?? false
    @Published var panel:Panel?
    @Published var documentProgress=""
    @Published var pendingPDF=[String:PendingPDF]()
    @Published var progress=""
    @Published var stopping=false
    @Published var saving=false
    @Published var signingIn=false
    @Published var loginError=""
    @Published var error=""
    @Published var toast=""
    @Published var size=min(19,max(14,UserDefaults.standard.object(forKey:"readingSize") as? Int ?? 15))
    @Published var removing=false
    @Published var visible:[Paper]=[]
    private(set) var collectionCount=0
    @Published var allVenues:[String]=[]
    @Published var savedCount=0
    var index=[String:String]()
    var issueSizes=[Int:Int]()
    var issueRead=[Int:Int]()
    var revision:[Any]=[]
    var searchRequested=false
    weak var hostWindow:NSWindow?
    var checking=false
    var waiting=false
    var transmit:(([String:Any])->Void)?
    var cancelRun:(()->Void)?
    var transient:Task<Void,Never>?
    var isRunning:Bool {!progress.isEmpty}
    var today:Issue? {lib.issues.first{$0.day==lib.today}}
    var issue:Issue? {
        if page == .today {return today}
        if page == .history {return lib.issues.first{$0.id==historyID}}
        return nil
    }
    var home:Bool {page == .today && (editing || today == nil || isRunning || todayPapers.isEmpty)}
    var showHistory:Bool {page == .history && historyID == nil}
    var reader:Bool {!home && !showHistory}
    var current:Paper? {visible.first{$0.uid==selected}}
    var currentIndex:Int {visible.firstIndex{$0.uid==selected} ?? 0}
    var manual:Bool {lib.config.auto != true}
    var status:Bool {lib.connected==true}
    var loginLabel:String {signingIn ? "等待浏览器登录":"登录 Codex"}
    var years:[String] {
        let now=Calendar.current.component(.year,from:Date())
        return ["latest"]+(0...3).map{String(now-$0)}
    }
    var dateLine:String {
        let d=DateFormatter()
        d.locale=Locale(identifier:"zh_CN")
        d.dateFormat="M 月 d 日  ·  EEEE"
        return d.string(from:Date())
    }
    var matchesToday:Bool {
        guard let i=today else{return false}
        return (draft.project ?? "")==(i.project ?? "") && draft.topic==i.topic && draft.year==i.year && draft.venues==i.venues && (i.automatic || draft.count==(i.originalCount ?? i.requested ?? lib.config.count))
    }
    var todayPapers:[Paper] {
        guard let id=today?.id else{return []}
        return lib.papers.filter{$0.issue==id && $0.feedback==nil}
    }
    var skipped:Paper? {
        guard matchesToday,todayPapers.isEmpty,let id=today?.id else{return nil}
        return lib.papers.first{$0.issue==id && $0.feedback != nil}
    }
    // The cover and the reader must point to the same paper, even after a filter change.
    var todayPick:Paper? {
        guard matchesToday else {return nil}
        let papers=todayPapers
        return papers.first{!$0.inArchive && $0.finished<0} ?? papers.first{!$0.inArchive && $0.finished==0} ?? papers.first{!$0.inArchive} ?? papers.first
    }
    func homeAction() {
        guard ready,home,!isRunning,!saving,panel==nil else {return}
        if skipped != nil {
            save(draft,generate:true,replaceOne:true)
        }else if matchesToday {
            let pick=todayPick
            go(.today)
            if let pick {selected=pick.uid}
        }else{
            save(draft,generate:true)
        }
    }
    func go(_ dest:Page,edit:Bool=false,issue:Int?=nil,project:String?=nil) {
        NSApp.keyWindow?.makeFirstResponder(nil)
        self.project=dest == .library ? project:nil
        page=dest; editing=edit; historyID=issue; focus=false
        clearFilters()
        selected=nil;refilter()
    }
    func openProject(_ name:String,from paper:Paper) {
        go(.library,project:name)
        if visible.contains(where:{$0.uid == paper.uid}) {selected=paper.uid}
    }
    func searchLibrary() {
        guard panel==nil,ready else{return}
        searchRequested=home || showHistory
        go(.library)
        DispatchQueue.main.async {self.searchToken+=1}
    }
    func step(_ n:Int){
        guard reader else {return}
        let j=currentIndex+n
        if visible.indices.contains(j){selected=visible[j].uid}
    }
    func say(_ msg:String) {
        transient?.cancel();toast=msg
        transient=Task {try? await Task.sleep(nanoseconds:msg.count>16 ? 5_500_000_000:2_150_000_000);if !Task.isCancelled {self.toast=""}}
    }
    func apply(_ profile:Setup){
        guard !isRunning else {say("请等当前推荐完成");return}
        draft=profile.cleanProfile;draft.auto=lib.config.auto;draft.at=lib.config.at
        if !years.contains(draft.year){draft.year="latest"}
        go(.today,edit:true)
    }
    func profile(_ at:Int?=nil){
        if saving || isRunning {say("请等待当前操作完成");return}
        if at==nil && draft.venues.isEmpty {panel = .sources;return}
        panel = .profile(at)
    }
    func saveProfiles(_ list:[Setup]){
        guard !saving else {return}
        saving=true
        transmit?(["cmd":"profiles","items":list.map(\.object)])
    }
    func save(_ config:Setup,generate:Bool=false,replaceOne:Bool=false){
        guard !saving && !busy && !waiting else {say("请等当前任务结束");return}
        guard !config.venues.isEmpty else{panel = .sources;return}
        guard config.topic.count<=200 else {say("研究方向最多输入 200 个字符");return}
        error=""
        if generate {progress="正在检查登录状态";go(.today,edit:true)}
        else {saving=true}
        transmit?(["cmd":generate ? "saveGenerate":"save","config":config.object,"replaceOne":replaceOne])
    }
    func respond(_ paper:Paper,_ reason:String){
        guard !busy,!waiting,!checking,!saving else {say("请等当前操作完成");return}
        waiting=true
        transmit?(["cmd":"feedback","uid":paper.uid,"reason":reason])
    }
    func stop(){guard busy && !stopping else{return};stopping=true;cancelRun?()}
    func mark(_ field:String){
        guard let p=current,reader,!waiting else{return}
        waiting=true
        transmit?(["cmd":"mark","field":field,"uid":p.uid,"value":field=="saved" ? p.saved==0:p.finished<=0])
    }
    func lookup(_ s:String)->String {s.precomposedStringWithCompatibilityMapping.lowercased()}
    func reindex() {
        index.removeAll(keepingCapacity:true)
        for p in lib.papers {
            let terms=[p.title,p.zh,p.venue,p.year,p.authors,p.abstract,p.tag,p.zhAbstract ?? "",p.project ?? ""]
            index[p.uid]=lookup((terms+p.points+(p.tags ?? [])).joined(separator:" "))
        }
        recount();refilter()
    }
    func recount(){
        issueSizes=[:];issueRead=[:];var count=0
        for p in lib.papers {
            issueSizes[p.issue,default:0]+=1
            if p.finished > 0 {issueRead[p.issue,default:0]+=1}
            if p.saved != 0 && !p.hidden {count+=1}
        }
        savedCount=count
    }
    func refilter(){
        let id=issue?.id
        var base=page == .history ? lib.papers:lib.filed
        if page == .saved {base=base.filter{$0.saved>0}.sorted{$0.saved>$1.saved}}
        else if page == .archive {
            let projects=archiveProjects
            if let name=archiveProject,!projects.contains(name) {archiveProject=nil;return}
            let groups=Dictionary(grouping:base.filter(\.inArchive),by:\.projectKey)
            base=projects.flatMap { name in
                (groups[name] ?? []).sorted{($0.archived ?? 0)>($1.archived ?? 0)}
            }
        }
        else if page == .library {
            if let project {base=lib.projectQueue(project)}
            else {base=base.filter{!$0.inArchive}}
        }
        else if page == .today {base=todayPapers}
        else {base=base.filter{$0.issue==id}}
        if page == .library {base.sort{($0.finished<0 ? 0:1)<($1.finished<0 ? 0:1)}}
        // Stay in the same layout while the user is typing or changing filters.
        collectionCount=base.count
        allVenues=Array(Set(base.map(\.venue))).sorted()
        let words=lookup(query).split(whereSeparator:\.isWhitespace).map(String.init)
        visible=base.filter{p in
            if page == .archive,let name=archiveProject,p.projectKey != name {return false}
            if !venue.isEmpty && venue != p.venue {return false}
            if readFilter != .all && readFilter != p.status{return false}
            if !tagFilter.isEmpty && p.tags?.contains(tagFilter) != true {return false}
            if !fileFilter.matches(p){return false}
            return words.allSatisfy{index[p.uid]?.contains($0)==true}
        }
        if !visible.contains(where:{$0.uid==selected}){selected=visible.first?.uid}
        if visible.isEmpty {focus=false}
    }
    func open(_ link:String) {
        guard let url=Paper.sourceURL(link) else {say("链接不可用");return}
        NSWorkspace.shared.open(url)
    }
    func copyPaper(){
        guard let p=current else{return}
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(p.markdown,forType:.string)
        say("已复制 Markdown 笔记")
    }
    func exportNotes(){
        guard let win=hostWindow,!visible.isEmpty else{return}
        let notes=visible.map(\.markdown).joined(separator:"\n\n---\n\n")
        let dialog=NSSavePanel()
        dialog.allowedContentTypes=[UTType(filenameExtension:"md") ?? .plainText]
        dialog.nameFieldStringValue="PaperDay.md";dialog.canCreateDirectories=true
        dialog.beginSheetModal(for:win){answer in
            guard answer == .OK,let url=dialog.url else{return}
            do {try notes.write(to:url,atomically:true,encoding:.utf8);self.say("已导出 Markdown 文件")}
            catch {self.say("写入失败，请检查文件位置")}
        }
    }
    func sync(force:Bool=false){
        guard ready,!checking,!saving,!waiting,!busy else{return}
        let df=DateFormatter();df.locale=Locale(identifier:"en_US_POSIX");df.dateFormat="yyyy-MM-dd"
        if force || !manual || df.string(from:Date()) != lib.today {
            checking=true;transmit?(["cmd":"sync","revision":revision])
        }
    }
    func load(){error="";transmit?(["cmd":"state"])}
    func login(){
        guard ready,!signingIn,!busy,!saving else{return}
        signingIn=true;loginError="";error=""
        transmit?(["cmd":"login"])
    }
    func decode<T:Decodable>(_ raw:Any?, as type:T.Type) throws -> T {
        try JSONDecoder().decode(type,from:JSONSerialization.data(withJSONObject:raw ?? [:]))
    }
    func receive(_ msg:[String:Any],cmd:String){
        let action=msg["event"] as? String ?? "error"
        if cmd=="sync" {checking=false}
        do {
            switch action {
            case "unchanged": return
            case "login":
                guard msg["connected"] as? Bool == true else {fail(cmd,"登录未完成，请重新登录。");return}
                signingIn=false;loginError="";lib.connected=true
                say("已连接 Codex")
            case "started":
                lib.config=try decode(msg["config"],as:Setup.self)
            case "sourceReady":
                if let uid=msg["uid"] as? String {sourceReady(uid)}
            case "needsPDF":
                documentProgress="";stopping=false
                guard let uid=msg["uid"] as? String,let task=msg["task"] as? String else{return}
                pendingPDF[uid]=PendingPDF(task:task,reason:msg["message"] as? String ?? "请手动选择原文")
                if current?.uid != uid {say("原文需手动下载，请回到对应论文继续")}
            case "document":
                acceptDocument(try decode(msg,as:DocumentUpdate.self))
            case "progress":
                if cmd=="document" {documentProgress=msg["message"] as? String ?? "正在处理";return}
                progress=msg["message"] as? String ?? "正在生成推荐"
            case "cancelled":
                if cmd=="document" {documentProgress="";stopping=false;say("已停止文献处理");return}
                progress="";stopping=false;editing=false;refilter();say("生成已停止，原有推荐已保留");sync(force:true)
            case "profiles":
                saving=false;lib.profiles=try decode(msg["items"],as:[Setup].self);panel=nil;say("方案已更新")
            case "settings":
                let prefs=panel?.id==Panel.settings.id
                lib.config=try decode(msg["config"],as:Setup.self)
                if prefs {draft.auto=lib.config.auto;draft.at=lib.config.at}
                else {draft=lib.config}
                saving=false;panel=nil
                lib.error=msg["error"] as? String ?? ""
                say("已保存设置")
            case "removed":
                removing=false
                guard let id=msg["uid"] as? String else {fail(cmd,"未能确认移除结果");return}
                let oldIndex=currentIndex
                let response=msg["data"] as? [String:Any]
                var next=try decode(response,as:Library.self)
                next.connected=lib.connected
                revision=response?["revision"] as? [Any] ?? []
                pendingPDF[id]=nil
                let wasSelected=selected==id
                lib=next
                if page == .history && historyID != nil && issue == nil {go(.history)}
                else if page == .today && today == nil {go(.today,edit:true)}
                reindex()
                if collectionCount==0 {clearFilters()}
                if wasSelected && !visible.isEmpty {selected=visible[min(oldIndex,visible.count-1)].uid}
                var notice=msg["trashed"] as? Bool == true ? "已移除论文，文件已移到废纸篓":"已移除论文"
                if msg["protected"] as? Bool == true {notice+="。未能核实的归档文件已保留"}
                say(notice)
            case "imported":
                saving=false
                let response=msg["data"] as? [String:Any]
                var next=try decode(response,as:Library.self)
                next.connected=lib.connected;revision=response?["revision"] as? [Any] ?? []
                let id=msg["uid"] as? String
                lib=next;panel=nil;importURL=nil
                let paper=lib.papers.first{$0.uid==id}
                if let paper, paper.hidden {go(.history,issue:paper.issue)}
                else if let paper,paper.inReadingQueue,let name=paper.project,!name.isEmpty {go(.library,project:name)}
                else {go(paper?.inArchive==true ? .archive:.library)}
                selected=id;reindex()
                say(msg["created"] as? Bool == true ? "已导入论文库":"论文已存在，已定位到原记录")
            case "tagged":
                saving=false;panel=nil
                if let uid=msg["uid"] as? String,let i=lib.papers.firstIndex(where:{$0.uid==uid}){
                    lib.papers[i].tags=msg["tags"] as? [String]
                    lib.papers[i].project=msg["project"] as? String
                    lib.papers[i].recordPath=msg["recordPath"] as? String
                    if !tagFilter.isEmpty && !labels.contains(tagFilter){tagFilter=""}
                    if let project,project != (lib.papers[i].project ?? "") {
                        openProject(lib.papers[i].project ?? "",from:lib.papers[i])
                    }
                    reindex();say(msg["protected"] as? Bool == true ? "已保存，原目录中改动过的文件已保留":"已保存项目与标签")
                }
            case "feedback":
                waiting=false
                let response=msg["data"] as? [String:Any]
                var next=try decode(response,as:Library.self)
                next.connected=lib.connected
                revision=response?["revision"] as? [Any] ?? []
                let oldIndex=currentIndex
                let id=msg["uid"] as? String
                let wasSelected=selected==id
                lib=next
                reindex()
                if wasSelected && selected != id && !visible.isEmpty {selected=visible[min(oldIndex,visible.count-1)].uid}
                if page == .today && todayPapers.isEmpty {go(.today,edit:true)}
                switch msg["reason"] as? String {
                case "seen":say("已读，已归档至「"+(lib.papers.first{$0.uid==id}?.projectName ?? "未分组")+"」")
                case "dislike":say("已隐藏，可在推荐历史中恢复")
                default:say("已恢复原状态")
                }
            case "marked":
                waiting=false
                guard let id=msg["uid"] as? String,let idx=lib.papers.firstIndex(where:{$0.uid==id}),
                      let stamp=msg["value"] as? Int64 else{return}
                let oldIndex=currentIndex
                let wasSelected=selected==id
                let wasArchived=lib.papers[idx].inArchive
                let bookmark=msg["field"] as? String=="saved"
                if bookmark {lib.papers[idx].saved=stamp}else{
                    lib.papers[idx].finished=stamp
                    if let archived=msg["archived"] as? Int64 {lib.papers[idx].archived=archived}
                    if let record=msg["recordPath"] as? String {lib.papers[idx].recordPath=record}
                    if stamp<=0 && lib.papers[idx].feedback=="seen" {lib.papers[idx].feedback=nil}
                }
                recount();refilter()
                if wasSelected && selected != id && !visible.isEmpty {
                    selected=visible[min(oldIndex,visible.count-1)].uid
                }
                if bookmark {say(stamp>0 ? "已收藏":"已取消收藏")}
                else if stamp>0 && lib.papers[idx].inArchive {say("已读，已归档至「"+lib.papers[idx].projectName+"」")}
                else if wasArchived && !lib.papers[idx].inArchive {say("已移出归档，恢复为"+lib.papers[idx].status.rawValue)}
                else {say("已标为"+lib.papers[idx].status.rawValue)}
            case "state":
                let initLoad = !ready
                let oldToday=today?.id
                let response=msg["data"] as? [String:Any]
                var next=try decode(response,as:Library.self)
                if next.connected==nil {next.connected=lib.connected}
                revision=response?["revision"] as? [Any] ?? []
                lib=next;ready=true;error=""
                if initLoad || (cmd=="saveGenerate" && manual) || (cmd=="sync" && today?.id != oldToday && today?.automatic==true && panel==nil) {draft=lib.config}
                if !years.contains(draft.year){draft.year="latest"}
                if cmd=="saveGenerate" {
                    progress="";stopping=false;editing=false
                    if page == .today {selected=nil}
                    else {say("新一期推荐已就绪")}
                }
                reindex()
            default:
                fail(cmd,msg["message"] as? String ?? "本地服务暂时不可用")
            }
        }catch{fail(cmd,"未能读取本地数据，请检查资料库格式。")}
    }
    func fail(_ cmd:String,_ message:String){
        if cmd=="login" {
            signingIn=false;loginError=message;lib.connected=false
            if !home && panel==nil {say(message)}
            return
        }
        if ["import","tags"].contains(cmd){saving=false;formError=message;return}
        if cmd=="sync" {checking=false;return}
        if cmd=="remove" {removing=false;say(message);sync(force:true);return}
        if cmd=="document" {
            documentProgress="";stopping=false;say(message)
            return
        }
        if cmd=="saveGenerate"{progress="";stopping=false}
        if cmd=="mark" || cmd=="feedback"{waiting=false}
        saving=false
        error=message;panel=nil
        if !home {say(message)}
    }
}
