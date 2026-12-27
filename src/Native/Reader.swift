import SwiftUI

struct EmptyShelf:View {
    @EnvironmentObject var d:Desk
    let symbol:String
    let heading:String
    let detail:String
    var filtered=false
    var body:some View{
        VStack(spacing:13){
            Image(systemName:symbol).font(.system(size:48,weight:.light))
                .symbolRenderingMode(.hierarchical).foregroundStyle(accent).padding(.bottom,8)
            Text(heading).font(.system(size:22,weight:.semibold))
            Text(detail).font(.system(size:14)).multilineTextAlignment(.center).foregroundStyle(.secondary)
            Button(filtered ? "清除筛选":d.project != nil ? "前往论文库":"前往今日推荐"){
                if filtered {d.clearFilters()}
                else if d.project != nil {d.go(.library)}
                else {d.go(.today)}
            }.controlSize(.large).glassControl().padding(.top,9)
        }.padding(.bottom,74).frame(maxWidth:.infinity,maxHeight:.infinity)
    }
}

struct History:View {
    @EnvironmentObject var d:Desk
    var body:some View{
        let hiddenCounts=Dictionary(grouping:d.lib.papers.filter(\.hidden),by:\.issue).mapValues(\.count)
        VStack(spacing:15){
            Text(Page.history.rawValue).font(.system(size:22,weight:.bold))
                .frame(maxWidth:.infinity,minHeight:44,alignment:.leading)
                .padding(.leading,d.sidebar ? 26:176).padding(.top,13)
            if d.lib.issues.isEmpty {
                EmptyShelf(symbol:"clock.arrow.circlepath",heading:"还没有推荐记录",detail:"每次生成的论文都会按时间保存在这里。")
            }else{
                ScrollView {
                    LazyVStack(spacing:1){
                        ForEach(d.lib.issues){ issue in
                            Button{d.go(.history,issue:issue.id)}label:{
                                HStack(spacing:18){
                                    VStack(spacing:5){
                                        Text(issue.day==d.lib.today ? "今天":issue.day).fontWeight(.semibold)
                                        Text(issue.time).foregroundStyle(.secondary)
                                    }.frame(width:92).monospacedDigit()
                                    VStack(alignment:.leading,spacing:7){
                                        Text(issue.topic.isEmpty ? "不限方向":issue.topic).font(.system(size:16,weight:.semibold))
                                        Text(issue.venues.joined(separator:"  ·  ")).foregroundStyle(.secondary)
                                    }.lineLimit(2).frame(maxWidth:.infinity,alignment:.leading)
                                    let n=d.issueSizes[issue.id] ?? 0
                                    let read=d.issueRead[issue.id] ?? 0
                                    let hidden=hiddenCounts[issue.id] ?? 0
                                    Text(hidden>0 ? (hidden==n ? "已隐藏":"已隐藏 \(hidden) / \(n)"):"已读 \(read) / \(n)")
                                        .foregroundStyle(.secondary).monospacedDigit()
                                    Image(systemName:"chevron.right").font(.caption.bold()).foregroundStyle(.tertiary)
                                }.padding(.horizontal,17).padding(.vertical,20).contentShape(Rectangle())
                            }.buttonStyle(QuietButton(radius:14))
                            if d.lib.issues.last?.id != issue.id {Divider().padding(.leading,19)}
                        }
                    }.padding(8).background(.regularMaterial,in:RoundedRectangle(cornerRadius:22))
                    .frame(maxWidth:860).padding(.horizontal,22).padding(.bottom,32)
                }
            }
        }
    }
}

struct Reader:View {
    @EnvironmentObject var d:Desk
    @FocusState private var searching:Bool
    private var oneRecommendation:Bool {d.issue != nil && d.collectionCount==1}
    private var readingFilters:[ReadFilter] {
        d.project == nil ? ReadFilter.allCases : [.all,.reading,.unread]
    }
    private var detailedFilters:[String] {
        [d.archiveProject.map{$0.isEmpty ? "未分组":$0} ?? "",d.venue,d.tagFilter.isEmpty ? "":"#"+d.tagFilter,d.fileFilter == .all ? "":d.fileFilter.rawValue]
            .filter{!$0.isEmpty}
    }

    var body:some View{
        GeometryReader { geo in
            let usable=geo.size.width-(d.sidebar ? 0:148)
            let showStates=(d.page == .library || d.page == .archive) && d.collectionCount>1 && usable>=(d.project==nil ? 748:910)
            let showList = !d.focus && (d.collectionCount>1 || (d.page == .archive && d.collectionCount==1))
            let listWidth=min(316,max(210,geo.size.width*0.31))
            let width=geo.size.width-23-(showList ? listWidth+12:0)
            VStack(spacing:0) {
                if !d.focus {
                    topBar(showStates:showStates)
                    let extras=(showStates || d.readFilter == .all ? []:[d.readFilter.rawValue])+detailedFilters
                    if !extras.isEmpty {
                        HStack(spacing:10){
                            Image(systemName:"line.3.horizontal.decrease.circle.fill").foregroundStyle(accent)
                            Text(extras.joined(separator:"  ·  ")).lineLimit(1).help(extras.joined(separator:"、"))
                            if !showList && d.current != nil {
                                Button("清除筛选"){clear()}.buttonStyle(.link).fixedSize()
                            }
                            Spacer(minLength:0)
                        }.font(.callout).padding(.horizontal,14).padding(.bottom,12)
                    }
                    if let issue=d.issue,!issue.notes.isEmpty {
                        Button{d.panel = .issue}label:{
                            Label(issue.notes.joined(separator:"  "),systemImage:"info.circle")
                                .font(.callout).foregroundStyle(.secondary).lineLimit(1).frame(maxWidth:.infinity,alignment:.leading)
                        }.buttonStyle(.plain).padding(.horizontal,14).padding(.bottom,12)
                    }
                }
                if let p=d.current {
                    HStack(spacing:12){
                        if showList {results.frame(width:listWidth)}
                        Article(p:p,width:width).frame(maxWidth:.infinity)
                    }
                }else if d.filtering {
                    EmptyShelf(symbol:"magnifyingglass",heading:"没有匹配的论文",detail:"试试其他关键词，或清除当前筛选。",filtered:true)
                }else if d.page == .archive {
                    EmptyShelf(symbol:"archivebox",heading:"还没有归档文献",detail:"标为已读后，已有的原文、译文和精读笔记会按项目自动归档。")
                }else if d.page == .saved {
                    EmptyShelf(symbol:"bookmark",heading:"还没有收藏",detail:"点击阅读页右上角的书签即可收藏。")
                }else if d.project != nil {
                    EmptyShelf(symbol:"book.closed",heading:"没有待读的译文",detail:"这个项目只显示已翻译且未读完的论文。\n可以去论文库选择下一篇翻译。")
                }else if d.page == .library && d.lib.papers.contains(where:{$0.hidden}) {
                    EmptyShelf(symbol:"eye.slash",heading:"暂无可显示的论文",detail:"标为「不感兴趣」的论文可以在推荐历史中恢复。")
                }else{
                    EmptyShelf(symbol:"books.vertical",heading:d.lib.papers.isEmpty ? "论文库还是空的":"所有文献均已归档",detail:d.lib.papers.isEmpty ? "拖入 PDF，或点上方导入按钮粘贴论文链接。":"在「已归档」中可以继续阅读或移回论文库。")
                }
            }.padding(.top,d.focus ? 0:13).padding(.bottom,d.focus ? 0:10)
            .padding(.leading,d.focus ? 0:d.sidebar ? 12:10).padding(.trailing,d.focus ? 0:11)
        }
        .onChange(of:d.searchToken){_,_ in startSearch()}
        .onAppear{if d.searchRequested {startSearch()}}
        .onChange(of:d.page){_,_ in if !d.searchRequested {searching=false}}
    }

    private func clear(){
        d.clearFilters()
        searching=false
    }
    private func startSearch(){
        d.searchRequested=false
        DispatchQueue.main.async {searching=true}
    }

    private func topBar(showStates:Bool)->some View{
        HStack(spacing:10){
            if d.page == .history {
                QuietIcon("chevron.left","返回推荐历史"){d.go(.history)}
            }
            Text(d.project != nil ? d.projectTitle:(d.page == .history ? (d.issue?.day ?? "往期推荐"):d.page.rawValue))
                .font(.system(size:20,weight:.semibold)).lineLimit(1).truncationMode(.middle)
                .layoutPriority(d.project==nil ? 1:0)
            if let issue=d.issue,!issue.topic.isEmpty {
                Text(issue.topic).font(.system(size:13)).foregroundStyle(.secondary)
                    .lineLimit(1).help(issue.topic).padding(.leading,3)
            }
            if showStates {
                Picker("阅读状态",selection:$d.readFilter){
                    ForEach(readingFilters,id:\.self){f in Text(f == .all ? (d.project == nil ? "全部":"已译待读"):f.rawValue).tag(f)}
                }.labelsHidden().pickerStyle(.segmented).frame(width:252).padding(.leading,8)
            }
            Spacer(minLength:0)
            if oneRecommendation && !d.filtering {
                QuietIcon("magnifyingglass","搜索论文库"){d.searchLibrary()}
            }else{
                searchField
                filterMenu(showStates:showStates)
            }
            if d.issue != nil {
                recommendationOptions
            }else if d.page == .archive,let folder=d.archiveFolder {
                QuietIcon("folder","打开归档目录"){NSWorkspace.shared.open(folder)}
            }else if d.page == .library {
                if let name=d.project,!name.isEmpty,let record=d.lib.filed.first(where:{$0.project==name && !$0.inArchive && $0.recordPath?.isEmpty==false})?.recordPath {
                    QuietIcon("folder","打开项目文件夹"){
                        NSWorkspace.shared.open(URL(fileURLWithPath:record).deletingLastPathComponent().deletingLastPathComponent())
                    }
                }
                Button {d.showImport()}label:{
                    Label("导入",systemImage:"square.and.arrow.down").font(.system(size:13,weight:.medium))
                        .padding(.horizontal,15).frame(height:36).contentShape(Capsule())
                }.buttonStyle(QuietButton(radius:18)).crystal(18).disabled(d.busy).help("导入论文")
            }
        }
        .frame(height:46).padding(.leading,d.sidebar ? 12:158)
        .padding(.trailing,7).padding(.bottom,11)
    }

    private var recommendationOptions:some View {
        Menu {
            Button{d.panel = .issue}label:{Label("查看筛选记录",systemImage:"info.circle")}
            if d.page == .today {
                Button{d.go(.today,edit:true);d.panel = .sources}label:{Label("调整条件…",systemImage:"slider.horizontal.3")}
                Divider()
                let action = !d.matchesToday ? "按新条件推荐":d.draft.count==1 ? "换一篇":"换一批"
                Button {d.save(d.draft,generate:true)}label:{Label(action+"（使用 Codex 额度）",systemImage:"arrow.clockwise")}
                    .disabled(d.saving || d.busy)
            }
        }label:{
            HStack(spacing:7){
                Image(systemName:"slider.horizontal.3")
                Text("推荐选项")
                Image(systemName:"chevron.down").font(.system(size:10,weight:.semibold))
            }.font(.system(size:13,weight:.medium)).frame(width:112,height:36).contentShape(Capsule())
        }.menuStyle(.borderlessButton).menuIndicator(.hidden).frame(width:112,height:36).crystal(18)
            .accessibilityLabel("推荐选项")
    }

    private var searchField:some View {
        HStack(spacing:7){
            Image(systemName:"magnifyingglass").foregroundStyle(.secondary)
            TextField("搜索论文",text:$d.query).textFieldStyle(.plain).focused($searching)
                .onSubmit{searching=false}.onExitCommand{d.query="";searching=false}
            if !d.query.isEmpty {
                Button{d.query="";searching=true}label:{Image(systemName:"xmark.circle.fill").foregroundStyle(.secondary)}
                    .buttonStyle(.plain).accessibilityLabel("清空搜索")
            }
        }.padding(.horizontal,13).frame(minWidth:118,idealWidth:192,maxWidth:230,minHeight:36)
            .crystal(18).overlay(Capsule().strokeBorder(searching ? accent.opacity(0.65):.clear,lineWidth:1.5).allowsHitTesting(false))
    }

    private func filterMenu(showStates:Bool)->some View {
        let filtered = !detailedFilters.isEmpty || (!showStates && d.readFilter != .all)
        return Menu {
            if !showStates {
                Picker("阅读状态",selection:$d.readFilter){
                    ForEach(readingFilters,id:\.self){f in Text(d.project != nil && f == .all ? "全部待读译文":f.rawValue).tag(f)}
                }.pickerStyle(.inline)
                Divider()
            }
            if d.page == .archive && d.archiveProjects.count>1 {
                Menu("项目"){
                    Picker("归档项目",selection:$d.archiveProject){
                        Text("全部项目").tag(String?.none)
                        ForEach(d.archiveProjects,id:\.self){name in
                            Text(name.isEmpty ? "未分组":name).tag(Optional(name))
                        }
                    }.pickerStyle(.inline)
                }
            }
            if !d.allVenues.isEmpty {
                Menu("来源"){
                    Picker("来源",selection:$d.venue){
                        Text("全部来源").tag("")
                        ForEach(d.allVenues,id:\.self){v in Text(v).tag(v)}
                    }.pickerStyle(.inline)
                }
            }
            if !d.labels.isEmpty {
                Menu("标签"){
                    Picker("标签",selection:$d.tagFilter) {
                        Text("全部标签").tag("")
                        ForEach(d.labels,id:\.self){tag in Text(tag).tag(tag)}
                    }.pickerStyle(.inline)
                }
            }
            Divider()
            Picker("文献",selection:$d.fileFilter){
                ForEach(FileFilter.allCases.filter{d.project == nil || $0 != .translated},id:\.self){f in
                    Text(d.project != nil && f == .all ? "全部译文":f.rawValue).tag(f)
                }
            }.pickerStyle(.inline)
            if d.filtering {Divider();Button("清除筛选"){clear()}}
        }label:{
            Image(systemName:filtered ? "line.3.horizontal.decrease.circle.fill":"line.3.horizontal.decrease")
                .font(.system(size:16,weight:.medium)).foregroundStyle(filtered ? accent:Color.primary)
                .frame(width:36,height:36).contentShape(Circle())
        }.menuStyle(.borderlessButton).menuIndicator(.hidden).frame(width:36,height:36).crystal(18)
            .accessibilityLabel("筛选论文").help("筛选论文")
    }

    private var results:some View{
        VStack(spacing:0){
            HStack{
                Text(d.filtering ? "匹配 \(d.visible.count) 篇":d.project != nil ? "已译待读 \(d.visible.count) 篇":"共 \(d.visible.count) 篇")
                Spacer(minLength:2)
                if d.filtering {
                    Button("清除筛选"){clear()}.buttonStyle(.link)
                }else{
                    let unread=d.visible.filter{$0.finished==0}.count
                    if unread>0 {Text("\(unread) 篇未读")}
                }
            }.font(.system(size:12.5,weight:.medium)).foregroundStyle(.primary.opacity(0.72)).padding(.horizontal,17).frame(height:43)
            ScrollViewReader{scroll in
                ScrollView {
                    LazyVStack(spacing:4){
                        if d.page == .archive {
                            let groups=Dictionary(grouping:d.visible,by:\.projectKey)
                            ForEach(d.archiveProjects,id:\.self){key in
                                if let papers=groups[key] {
                                    HStack(spacing:6){
                                        Image(systemName:"folder")
                                        Text(key.isEmpty ? "未分组":key).lineLimit(1).truncationMode(.middle)
                                        Spacer(minLength:0)
                                        Text("\(papers.count)").monospacedDigit()
                                    }.font(.system(size:12.5,weight:.semibold)).foregroundStyle(.secondary)
                                        .padding(.horizontal,12).padding(.top,9).padding(.bottom,4)
                                    ForEach(papers){p in PaperRow(p:p).id(p.uid)}
                                }
                            }
                        }else{
                            ForEach(d.visible){p in PaperRow(p:p).id(p.uid)}
                        }
                    }.padding(.horizontal,7).padding(.bottom,9)
                }.scrollIndicators(.hidden).onChange(of:d.selected,initial:true){_,id in if let id {scroll.scrollTo(id)}}
            }
        }.clipShape(RoundedRectangle(cornerRadius:22)).crystal(22)
    }
}

struct PaperRow:View {
    @EnvironmentObject var d:Desk
    @Environment(\.colorScheme) private var scheme
    let p:Paper
    var body:some View{
        let active=d.selected==p.uid
        Button{
            NSApp.keyWindow?.makeFirstResponder(nil)
            d.selected=p.uid
        }label:{
            VStack(alignment:.leading,spacing:7){
                HStack(spacing:6){
                    Circle().fill(p.statusColor).frame(width:6,height:6)
                    Text(p.venue+" "+p.year).lineLimit(1)
                    Spacer(minLength:0)
                    Text(p.hidden ? "已隐藏":p.status.rawValue).font(.caption).fixedSize()
                    if p.inArchive {Image(systemName:"archivebox.fill")}
                    if p.saved>0 {Image(systemName:"bookmark.fill").foregroundStyle(accent)}
                }.font(.system(size:12,weight:.medium)).foregroundStyle(.primary.opacity(0.70))
                Text(p.zh.isEmpty ? p.title:p.zh).font(.system(size:14.5,weight:.semibold)).lineLimit(3).lineSpacing(2)
                    .fixedSize(horizontal:false,vertical:true)
                if !p.preview.isEmpty {
                    Text(p.preview).font(.system(size:12.5)).lineSpacing(2).foregroundStyle(.primary.opacity(0.71))
                        .lineLimit(2).fixedSize(horizontal:false,vertical:true)
                }
            }.padding(13).frame(maxWidth:.infinity,alignment:.leading).contentShape(Rectangle())
            .background(active ? Color.white.opacity(scheme == .light ? 0.58:0.12):.clear,in:RoundedRectangle(cornerRadius:15))
        }.buttonStyle(QuietButton(radius:15))
            .accessibilityAddTraits(active ? .isSelected:[])
            .help([p.hasPDF==true ? "PDF":nil,p.hasTranslation==true ? "中文版":nil,p.hasReview==true ? "精读":nil]
                .compactMap{$0}.joined(separator:"  ·  "))
    }
}

private extension Paper {
    var statusColor:Color {finished>0 ? Color.secondary.opacity(0.55):finished<0 ? .orange:.blue}
}

struct Article:View {
    @EnvironmentObject var d:Desk
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceTransparency) private var solid
    let p:Paper
    let width:CGFloat
    private var inset:CGFloat {min(70,max(24,width*0.066))}
    private var paperColor:Color {
        scheme == .dark ? Color(red:0.115,green:0.117,blue:0.145):Color(red:1,green:0.997,blue:0.992)
    }

    var body:some View {
        VStack(spacing:0){
            HStack(spacing:5){
                if d.visible.count>1 {
                    QuietIcon("chevron.left","上一篇",size:13){d.step(-1)}.disabled(d.currentIndex==0)
                    Text("\(d.currentIndex+1) / \(d.visible.count)").font(.callout).monospacedDigit().foregroundStyle(.secondary)
                    QuietIcon("chevron.right","下一篇",size:13){d.step(1)}.disabled(d.currentIndex+1>=d.visible.count)
                    Divider().frame(height:14).padding(.horizontal,4)
                }
                readingState
                Spacer(minLength:0)
                if p.issue>0 {
                    ViewThatFits(in:.horizontal){
                        feedbackActions.fixedSize()
                        feedbackActions.labelStyle(.iconOnly)
                    }
                    .disabled(d.busy || d.saving)
                    Divider().frame(height:14).padding(.horizontal,3)
                }
                QuietIcon(p.saved>0 ? "bookmark.fill":"bookmark",p.saved>0 ? "取消收藏":"收藏",active:p.saved>0){d.mark("saved")}
                QuietIcon(d.focus ? "arrow.down.right.and.arrow.up.left":"arrow.up.left.and.arrow.down.right",d.focus ? "退出专注阅读":"专注阅读"){
                    d.focus.toggle()
                }
            }.padding(.leading,d.focus ? 81:16).padding(.trailing,16).padding(.vertical,10)

            ScrollView{
                ArticleText(p:p,compact:width<600).textSelection(.enabled)
                    .frame(maxWidth:738).padding(.horizontal,inset)
                    .padding(.top,width<600 ? 5:12).padding(.bottom,30)
                    .frame(maxWidth:.infinity)
            }.id(p.uid)
            Divider().padding(.horizontal,20)
            if let pending=d.pendingPDF[p.uid],p.hasPDF != true {
                ManualPDFBar(p:p,pending:pending)
            }
            DocumentBar(p:p,compact:width<520)
                .padding(.horizontal,width<520 ? 13:23).frame(height:68)
        }
        .background {
            if d.focus {paperColor} else {
            let shape=RoundedRectangle(cornerRadius:23,style:.continuous)
            shape.fill(.regularMaterial)
                .overlay(shape.fill(paperColor.opacity(solid ? 1:scheme == .dark ? 0.84:0.80)))
                .overlay(shape.strokeBorder(.white.opacity(scheme == .dark ? 0.10:0.7),lineWidth:0.8))
                .shadow(color:.black.opacity(0.045),radius:12,y:4)
            }
        }
    }
    private var feedbackActions:some View {
        HStack(spacing:2){
            if p.feedback != nil {
                feedbackButton(p.hidden ? "恢复显示":"撤销看过","arrow.uturn.backward","undo",
                               p.hidden ? "恢复到论文库，未读完的译文会回到项目清单":"恢复此前的阅读状态")
                if d.skipped?.uid==p.uid {
                    Button{d.save(d.draft,generate:true,replaceOne:true)}label:{
                        Label("换一篇",systemImage:"arrow.clockwise").padding(.horizontal,8).frame(height:32)
                    }.buttonStyle(QuietButton(radius:16)).help("使用 Codex 额度重新推荐一篇，不影响每日设置")
                }
            }else{
                feedbackButton("看过了","checkmark.circle","seen","标为已读，按项目归档并从今日推荐跳过")
                feedbackButton("不感兴趣","hand.thumbsdown","dislike","隐藏这篇论文，保留文件，可在推荐历史中恢复")
            }
        }.font(.system(size:13,weight:.medium)).foregroundStyle(.secondary)
    }
    private func feedbackButton(_ title:String,_ symbol:String,_ action:String,_ help:String)->some View {
        Button{d.respond(p,action)}label:{
            Label(title,systemImage:symbol).lineLimit(1).padding(.horizontal,8).frame(height:32)
        }.buttonStyle(QuietButton(radius:16)).help(help).accessibilityLabel(title)
    }
    private var readingState:some View {
        Menu {
            ForEach([ReadFilter.unread,.reading,.read],id:\.self){state in
                Button{if state != p.status {d.changeReading(state)}}label:{
                    if p.status==state {Label(state.rawValue,systemImage:"checkmark")}
                    else {Text(state == .read && !p.inArchive ? "标为已读并归档":"标为"+state.rawValue)}
                }
            }
        }label:{
            Text(p.status.rawValue).font(.system(size:13,weight:.medium))
                .frame(height:34).contentShape(Capsule())
        }.menuStyle(.borderlessButton).menuIndicator(.visible).frame(width:78,height:34)
            .accessibilityLabel("阅读状态，"+p.status.rawValue).help("设置阅读状态")
    }
}

struct ArticleText:View {
    @EnvironmentObject var d:Desk
    let p:Paper
    let compact:Bool
    private var size:CGFloat {CGFloat(d.size)}

    var body:some View {
        VStack(alignment:.leading,spacing:0){
            HStack(spacing:9){
                Text(p.label).foregroundStyle(accent)
                if !p.tag.isEmpty {Text("·  "+p.tag).foregroundStyle(.secondary)}
                Spacer(minLength:0)
                if p.hidden {Label("不感兴趣",systemImage:"eye.slash").foregroundStyle(.secondary)}
                else if let name=p.project,!name.isEmpty,d.project != name {
                    Button{
                        if d.page == .archive {d.archiveProject=name}
                        else {d.openProject(name,from:p)}
                    }label:{
                        Label(name,systemImage:"folder").lineLimit(1).truncationMode(.middle)
                    }.buttonStyle(.plain).foregroundStyle(.secondary).help((d.page == .archive ? "查看项目归档 · ":"查看项目待读译文 · ")+name)
                }
                if p.inArchive {Label("已归档",systemImage:"archivebox").foregroundStyle(.secondary).fixedSize()}
                else if p.manual==true {Text("手动导入").foregroundStyle(.secondary).fixedSize()}
            }.font(.system(size:13,weight:.semibold)).lineLimit(2).padding(.bottom,10)

            BalancedTitle {
                Text(verbatim:p.zh.isEmpty ? p.title:p.zh)
                    .font(.system(size:size+(compact ? 7:10),weight:.bold)).lineSpacing(3)
                    .fixedSize(horizontal:false,vertical:true)
            }
            if !p.authors.isEmpty {
                Text(p.authors).font(.system(size:13)).lineSpacing(3).foregroundStyle(.secondary).padding(.top,9)
            }
            if let tags=p.tags,!tags.isEmpty {
                Flow(gap:6){ForEach(tags,id:\.self){tag in
                    Text(tag).font(.caption.weight(.medium)).foregroundStyle(accent).padding(.horizontal,9).padding(.vertical,4)
                        .background(accent.opacity(0.08),in:Capsule())
                }}.padding(.top,11)
            }
            Divider().padding(.top,19)
            if !p.points.isEmpty {
                VStack(alignment:.leading,spacing:9){
                    Text("论文亮点").font(.system(size:size,weight:.semibold)).foregroundStyle(accent)
                    ForEach(Array(p.points.enumerated()),id:\.offset){_,item in
                        HStack(alignment:.firstTextBaseline,spacing:10){
                            Circle().fill(accent.opacity(0.76)).frame(width:5,height:5)
                                .alignmentGuide(.firstTextBaseline){$0[VerticalAlignment.center]+size*0.36}
                            Text(verbatim:item).font(.system(size:size)).lineSpacing(5)
                                .fixedSize(horizontal:false,vertical:true)
                        }
                    }
                }.frame(maxWidth:.infinity,alignment:.leading).padding(16)
                    .background(accent.opacity(0.065),in:RoundedRectangle(cornerRadius:15)).padding(.top,19)
            }
            if let summary=p.zhAbstract,!summary.isEmpty {
                section("中文摘要",summary)
            }else if p.manual==true && !p.abstract.isEmpty {
                section("摘要",p.abstract)
            }else if p.points.isEmpty {
                Text(p.abstract.isEmpty ? "暂无摘要，可打开原文查看。":"可从「更多操作」查看来源网页。")
                    .foregroundStyle(.secondary).font(.callout).padding(.top,18)
            }
        }.frame(maxWidth:.infinity,alignment:.leading)
    }
    private func section(_ title:String,_ text:String)->some View{
        VStack(alignment:.leading,spacing:9){
            Text(title).font(.system(size:size,weight:.semibold))
            Text(verbatim:text).font(.system(size:size)).lineSpacing(7).fixedSize(horizontal:false,vertical:true)
        }.frame(maxWidth:.infinity,alignment:.leading).padding(.top,21)
    }
}
