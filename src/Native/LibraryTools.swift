import SwiftUI
import PDFKit
import UniformTypeIdentifiers

enum FileFilter:String,CaseIterable {
    case all="全部文献", local="已下载", translated="已翻译", reviewed="已精读", imported="手动导入"
    func matches(_ p:Paper)->Bool {
        switch self {
        case .all:true
        case .local:p.hasPDF == true
        case .translated:p.hasTranslation == true
        case .reviewed:p.hasReview == true
        case .imported:p.manual == true
        }
    }
}

enum Vault {
    // An isolated library must never inherit or change the main library's vault.
    static var preferences:UserDefaults? {
        ProcessInfo.processInfo.environment["PAPERDAY_HOME"] == nil ? .standard : nil
    }
    static func valid(_ path:String)->Bool {
        var directory:ObjCBool=false
        return !path.isEmpty && FileManager.default.fileExists(
            atPath:(path as NSString).appendingPathComponent(".obsidian"),isDirectory:&directory
        ) && directory.boolValue
    }
    static func open(_ path:String){
        let allowed=CharacterSet(charactersIn:"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
        if let encoded=path.addingPercentEncoding(withAllowedCharacters:allowed),
           let url=URL(string:"obsidian://open?path="+encoded),NSWorkspace.shared.open(url){return}
        NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:path)])
    }
}

extension Desk {
    var labels:[String] { Array(Set(lib.filed.flatMap{$0.tags ?? []})).sorted() }
    var filtering:Bool {archiveProject != nil || !query.isEmpty || !venue.isEmpty || readFilter != .all || !tagFilter.isEmpty || fileFilter != .all}
    func clearFilters(){
        if archiveProject != nil {archiveProject=nil}
        if !query.isEmpty {query=""}
        if !venue.isEmpty {venue=""}
        if readFilter != .all {readFilter = .all}
        if !tagFilter.isEmpty {tagFilter=""}
        if fileFilter != .all {fileFilter = .all}
    }
    func changeReading(_ state:ReadFilter) {
        guard !waiting,let p=current,state != .all else{return}
        waiting=true
        transmit?(["cmd":"mark","uid":p.uid,"field":"finished","value":state == .read,"reading":state == .reading])
    }
    func editLabels(_ p:Paper) {
        guard !busy && !saving && !waiting else {say("请等当前操作完成");return}
        formError="";panel = .labels(p.uid)
    }
    func showImport(_ url:URL?=nil){
        guard ready,!busy,!saving,!waiting,panel==nil else {say("请等当前操作完成");return}
        formError="";importURL=url;panel = .add
    }
    func dropPDF(_ providers:[NSItemProvider])->Bool{
        guard providers.count==1,let provider=providers.first else {say("请一次拖入一篇 PDF");return false}
        provider.loadItem(forTypeIdentifier:UTType.fileURL.identifier,options:nil){item,_ in
            let url=(item as? URL) ?? (item as? Data).flatMap{URL(dataRepresentation:$0,relativeTo:nil)}
            DispatchQueue.main.async {
                guard let url,url.isFileURL,url.pathExtension.lowercased()=="pdf" else{self.say("请拖入 PDF 文件");return}
                if self.panel?.id==Panel.add.id && !self.saving {self.importURL=url}
                else {self.showImport(url)}
            }
        }
        return true
    }
}

struct ProjectField:View {
    @EnvironmentObject var d:Desk
    @Binding var name:String
    var body:some View {
        HStack(spacing:10) {
            Label("项目",systemImage:"folder").foregroundStyle(.secondary)
            TextField("输入新项目名，留空则不分组",text:$name)
                .textFieldStyle(.roundedBorder).accessibilityLabel("项目名称")
            if !d.projects.isEmpty {
                Menu("选择项目") {
                    ForEach(d.projects,id:\.self){item in Button(item){name=item}}
                    Divider()
                    Button("未分组"){name=""}
                }.fixedSize()
            }
        }.controlSize(.large)
    }
}

struct ImportPane:View{
    @EnvironmentObject var d:Desk
    @ViewState var title=""
    @ViewState var link=""
    @ViewState var labels=""
    @ViewState var project=""
    @ViewState var hover=false
    @ViewState var manualTitle=false
    var body:some View {
        VStack(alignment:.leading,spacing:15) {
            Text("导入论文").font(.system(size:22,weight:.bold))
            Button{choose()}label:{
                VStack(spacing:8){
                    Image(systemName:d.importURL == nil ? "doc.badge.plus":"doc.richtext")
                        .font(.system(size:26,weight:.medium)).foregroundStyle(accent)
                    Text(d.importURL?.lastPathComponent ?? "拖入 PDF 或点此选择").font(.headline).lineLimit(1).truncationMode(.middle)
                    Text(d.importURL == nil ? "本地保存原件的副本，最多 100 MB":"点此重新选择文件").font(.callout).foregroundStyle(.secondary)
                }.frame(maxWidth:.infinity,minHeight:116)
                    .background(accent.opacity(hover ? 0.17:0.055),in:RoundedRectangle(cornerRadius:16))
                    .overlay(RoundedRectangle(cornerRadius:16).stroke(accent.opacity(0.42),style:StrokeStyle(lineWidth:1,dash:[5,4])))
                    .contentShape(Rectangle())
            }.buttonStyle(.plain)
            if d.importURL == nil {
                Text("或粘贴链接").foregroundStyle(.secondary)
                TextField("arXiv、DOI 或 OpenReview",text:$link).textFieldStyle(.roundedBorder)
                    .onChange(of:link){_,_ in d.formError="";manualTitle=false;title=""}
            }else{
                Button("改用链接导入"){d.importURL=nil;title=""}.buttonStyle(.link)
            }
            if d.importURL != nil || manualTitle {
                TextField("论文标题",text:$title).textFieldStyle(.roundedBorder)
            }
            ProjectField(name:$project)
            TextField("标签（选填，多个用逗号分隔）",text:$labels).textFieldStyle(.roundedBorder)
            if !d.formError.isEmpty {
                Text(d.formError).foregroundStyle(.orange).fixedSize(horizontal:false,vertical:true)
            }else{
                Text("导入后在论文库中查看。翻译和精读由你手动启动。").foregroundStyle(.secondary).font(.callout)
            }
            HStack{
                if d.saving {ProgressView().controlSize(.small);Text("正在导入…")}
                Spacer()
                Button("取消"){d.panel=nil}.glassControl().keyboardShortcut(.cancelAction)
                Button("导入"){
                    d.formError="";d.saving=true
                    d.transmit?(["cmd":"import","link":link,"path":d.importURL?.path ?? "","title":title,"tags":labels,"project":project.trim])
                }.glassControl(primary:true).keyboardShortcut(.defaultAction)
                .disabled(d.importURL == nil && link.trim.isEmpty)
            }
        }.controlSize(.large).disabled(d.saving)
        .onAppear {project=d.project ?? d.lib.config.project ?? ""}
        .onDrop(of:[UTType.fileURL.identifier],isTargeted:$hover,perform:d.dropPDF)
        .onChange(of:d.importURL,initial:true){_,url in
            d.formError="";manualTitle=false
            guard let url else{return}
            title=url.deletingPathExtension().lastPathComponent
            if let bytes=try? url.resourceValues(forKeys:[.fileSizeKey]).fileSize,bytes>100*1024*1024 {
                d.formError="请选择小于 100 MB 的 PDF。";return
            }
            if let meta=PDFDocument(url:url)?.documentAttributes?[PDFDocumentAttribute.titleAttribute] as? String,
               !meta.trim.isEmpty && !["untitled","unknown"].contains(meta.trim.lowercased()) {title=meta.trim}
        }
        .onChange(of:d.formError){_,value in if !value.isEmpty && d.importURL == nil {manualTitle=true}}
        .interactiveDismissDisabled(d.saving)
    }
    func choose(){
        let box=NSOpenPanel()
        box.allowedContentTypes=[.pdf];box.prompt="选择";box.allowsMultipleSelection=false
        if box.runModal() == .OK {d.importURL=box.url}
    }
}

struct LabelsPane:View{
    @EnvironmentObject var d:Desk
    let uid:String
    @ViewState var value=""
    @ViewState var project=""
    var body:some View{
        VStack(alignment:.leading,spacing:15){
            Text("项目与标签").font(.title2.bold())
            ProjectField(name:$project)
            Text("更换项目会同步整理文献记录和已有文件。").font(.callout).foregroundStyle(.secondary)
            Divider()
            Text("标签").font(.headline)
            TextField("例如  多模态大模型，医学影像",text:$value,axis:.vertical)
                .lineLimit(1...4).textFieldStyle(.roundedBorder)
            Text("多个标签用逗号分隔，清空后保存可移除全部标签。").font(.callout).foregroundStyle(.secondary)
            if !d.labels.isEmpty {
                ScrollView{
                    Flow{
                        ForEach(d.labels,id:\.self){label in
                            let items=value.components(separatedBy:CharacterSet(charactersIn:",，、;；")).map{$0.trim}.filter{!$0.isEmpty}
                            let chosen=items.contains(label)
                            Button((chosen ? "✓  ":"＋  ")+label){
                                value=(chosen ? items.filter{$0 != label}:items+[label]).joined(separator:"，")
                            }.glassControl(primary:chosen).controlSize(.regular)
                        }
                    }
                }.frame(maxHeight:125)
            }
            if !d.formError.isEmpty{Text(d.formError).foregroundStyle(.orange)}
            HStack {
                Spacer()
                Button("取消"){d.panel=nil}.glassControl().keyboardShortcut(.cancelAction)
                Button("保存"){
                    d.saving=true;d.transmit?(["cmd":"tags","uid":uid,"tags":value,"project":project.trim])
                }.glassControl(primary:true).keyboardShortcut(.defaultAction)
            }
        }.onAppear{
            let item=d.lib.papers.first{$0.uid==uid}
            value=item?.tags?.joined(separator:"，") ?? ""
            project=item?.project ?? ""
        }
        .controlSize(.large).disabled(d.saving).interactiveDismissDisabled(d.saving)
    }
}

struct NoteSettings:View{
    @EnvironmentObject var d:Desk
    @ViewState var path=""
    @ViewState var automatic=false
    @ViewState var warning=""
    var body:some View{
        VStack(alignment:.leading,spacing:18){
            Text("Obsidian 笔记").font(.title2.bold())
            HStack{
                VStack(alignment:.leading,spacing:5){
                    Text(path.isEmpty ? "请选择笔记库":URL(fileURLWithPath:path).lastPathComponent).font(.headline)
                    Text(path.isEmpty ? "选择包含 .obsidian 的文件夹":path+"/PaperDay").font(.callout).foregroundStyle(.secondary).lineLimit(2).truncationMode(.middle)
                }
                Spacer()
                Button("选择…"){
                    let box=NSOpenPanel()
                    box.canChooseFiles=false;box.canChooseDirectories=true;box.prompt="选择笔记库"
                    if box.runModal() == .OK,let next=box.url?.path {
                        if Vault.valid(next){path=next;warning=""}else{warning="该文件夹中未找到 .obsidian，请选择笔记库根目录。"}
                    }
                }.glassControl()
            }
            Toggle("精读完成后自动写入笔记",isOn:$automatic).toggleStyle(.switch).disabled(path.isEmpty && !automatic)
            Text("每篇论文对应一份 Markdown 笔记。「我的思考」留给你写，自动整理区域如果被手动改过，也会保留原样。")
                .foregroundStyle(.secondary).lineSpacing(4).fixedSize(horizontal:false,vertical:true)
            if !warning.isEmpty{Text(warning).foregroundStyle(.orange)}
            HStack{
                Spacer()
                Button("取消"){d.panel=nil}.glassControl().keyboardShortcut(.cancelAction)
                Button("保存"){
                    d.vault=path;d.autoNotes=automatic
                    Vault.preferences?.set(path,forKey:"notesVault")
                    Vault.preferences?.set(automatic,forKey:"autoNotes")
                    d.panel=nil;d.say("已保存笔记偏好")
                }.glassControl(primary:true).keyboardShortcut(.defaultAction).disabled(automatic && !Vault.valid(path))
            }
        }.controlSize(.large).onAppear{path=d.vault;automatic=d.autoNotes}
    }
}
