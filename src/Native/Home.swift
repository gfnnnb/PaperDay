import SwiftUI

struct Home:View {
    @EnvironmentObject var d:Desk
    @Environment(\.colorScheme) var scheme

    var message:String {
        if d.signingIn {return "请在浏览器中使用 ChatGPT 登录，完成后返回 PaperDay。"}
        if !d.status && !d.loginError.isEmpty {return d.loginError}
        if !d.error.isEmpty {return d.error}
        if !d.lib.error.isEmpty {return d.lib.error}
        return d.status || d.matchesToday ? "":"推荐、翻译和精读使用 Codex 订阅额度。导入和整理文献无需登录。"
    }

    var body:some View {
        GeometryReader { geo in
            let w=geo.size.width, h=geo.size.height
            let compact=h<675 || w<980
            let inset=min(90,max(36,w*0.05))
            let deck=min(1080,w*(compact ? 0.835:0.79))
            VStack(spacing:0) {
                toolbar.padding(.horizontal,inset).padding(.top,compact ? 34:min(58,h*0.055))
                HStack(alignment:.center,spacing:min(96,deck*0.078)) {
                    Group {
                        if d.isRunning {
                            working
                        }else{
                            TodayCover(paper:d.todayPick,compact:compact)
                        }
                    }.frame(maxWidth:.infinity,alignment:.leading)
                    HomeLibrary(compact:compact)
                        .frame(width:min(316,max(252,deck*0.312)))
                }
                .frame(width:deck)
                .frame(maxWidth:.infinity,maxHeight:.infinity)
                .padding(.bottom,min(175,h*0.18))
            }
            .overlay(alignment:.bottom) {
                if !d.isRunning && !message.isEmpty && d.documentProgress.isEmpty && d.toast.isEmpty {
                    Text(message).font(.callout).multilineTextAlignment(.center)
                        .textSelection(.enabled).lineLimit(4)
                        .padding(.horizontal,18).padding(.vertical,10).crystal(18)
                        .frame(maxWidth:min(650,w*0.74)).padding(.bottom,36)
                }
            }
            .foregroundStyle(scheme == .dark ? Color.white.opacity(0.95):Color(red:0.145,green:0.132,blue:0.174))
        }
    }

    var toolbar:some View {
        HStack(spacing:9) {
            Image(systemName:"book.pages").font(.system(size:20,weight:.medium))
            Text("PaperDay").font(.system(size:20,weight:.semibold,design:.serif)).tracking(-0.5)
            Spacer()
            HStack(spacing:4){
                QuietIcon("magnifyingglass","搜索论文库"){d.searchLibrary()}
                QuietIcon("square.and.arrow.down","导入论文"){d.showImport()}.disabled(d.busy)
                Menu{
                    Button{d.panel = .profiles}label:{Label("常用方案",systemImage:"square.stack")}.disabled(d.isRunning)
                    Button{d.panel = .settings}label:{Label("偏好设置…",systemImage:"gearshape")}.disabled(d.isRunning)
                }label:{
                    Image(systemName:"ellipsis").font(.system(size:16,weight:.semibold))
                        .frame(width:34,height:34).contentShape(Circle())
                }.menuStyle(.borderlessButton).menuIndicator(.hidden).frame(width:34,height:34)
                    .accessibilityLabel("更多选项").help("常用方案与偏好设置")
            }.padding(4).crystal(21)
        }
    }

    var working:some View {
        VStack(alignment:.leading,spacing:16){
            HStack(spacing:10){
                ProgressView().controlSize(.small)
                Text(d.stopping ? "正在停止生成":"正在生成推荐").font(.headline)
            }
            Text(d.draft.title).font(.system(size:31,weight:.semibold)).lineLimit(2)
            Text(d.progress).font(.system(size:15)).foregroundStyle(.primary.opacity(0.76)).lineLimit(3)
            Button("停止生成"){d.stop()}.disabled(d.stopping).glassControl().controlSize(.large).padding(.top,10)
        }
    }
}

private struct TodayCover:View {
    @EnvironmentObject var d:Desk
    let paper:Paper?
    let compact:Bool

    var title:String {
        if let skipped=d.skipped {return skipped.hidden ? "已隐藏今天的推荐":"今天的推荐已看过"}
        guard let p=paper else{return d.draft.project ?? d.draft.title}
        return p.zh.isEmpty ? p.title:p.zh
    }
    var sources:String {
        if let skipped=d.skipped {
            if let project=skipped.project,!project.isEmpty {return project}
            return skipped.label
        }
        if let p=paper {return p.label}
        if d.draft.project != nil {return d.draft.title}
        let venues=d.draft.venues
        if venues.isEmpty {return "选择论文来源"}
        return venues.prefix(3).joined(separator:"  ·  ")+(venues.count>3 ? " 等 \(venues.count) 个来源":"")
    }
    var detail:String {
        if let skipped=d.skipped {return skipped.hidden ? "可从推荐历史恢复":"已保留在论文库"}
        if let p=paper {
            let total=d.todayPapers.count
            if total>1 {return "已读 \(d.todayPapers.filter{$0.finished>0}.count) / \(total)"}
            return p.inArchive ? "已归档":p.status.rawValue
        }
        if d.draft.year != "latest" {return d.draft.year+" 年"}
        return d.draft.venues.allSatisfy{d.lib.conferences.contains($0)} ? "最新一届":"近期论文"
    }
    var primaryLabel:String {
        if needsLogin {return d.loginLabel}
        if d.skipped != nil {return "换一篇"}
        if !d.matchesToday {return "推荐 \(d.draft.count) 篇"}
        if let p=paper,!p.inArchive,p.finished<0 {return "继续阅读"}
        guard let p=paper, !p.inArchive, p.finished==0 else {return "查看今日推荐"}
        return (d.issueRead[p.issue] ?? 0)>0 ? "继续阅读":"阅读今日推荐"
    }
    var needsLogin:Bool {!d.status && (!d.matchesToday || d.skipped != nil)}

    var headline:some View {
        let headlineSize:CGFloat=paper == nil ? (compact ? 36:43):(compact ? 27:32)
        let lines:Int=paper == nil ? 2:3
        return VStack(alignment:.leading,spacing:compact ? 12:15) {
            BalancedTitle {
                Text(title)
                    .font(.system(size:headlineSize,weight:.semibold))
                    .tracking(0.35).lineSpacing(3).lineLimit(lines)
                    .multilineTextAlignment(.leading).minimumScaleFactor(0.84)
                    .fixedSize(horizontal:false,vertical:true)
            }
            HStack(spacing:13) {
                Text(sources).lineLimit(1)
                Rectangle().fill(.primary.opacity(0.28)).frame(width:1,height:13)
                Text(detail).fixedSize()
                if let name=paper?.project,!name.isEmpty {
                    Label(name,systemImage:"folder").lineLimit(1).truncationMode(.middle)
                }
            }
            .font(.system(size:compact ? 14:15,weight:.medium,design:.rounded))
            .foregroundStyle(.primary.opacity(0.72))
        }.contentShape(Rectangle())
    }

    var headingLabel:String {
        let action=paper == nil ? "编辑推荐条件":"阅读论文"
        return "\(action)，\(title)，\(sources)，\(detail)"
    }
    var headingHelp:String {
        paper == nil ? "编辑推荐条件\n"+d.draft.venues.joined(separator:"、"):title
    }
    var body:some View {
        VStack(alignment:.leading,spacing:0) {
            HStack(spacing:14) {
                if paper != nil {
                    Text("今日推荐").fontWeight(.semibold)
                    Circle().frame(width:3,height:3)
                }
                Text(d.dateLine)
                if !d.manual {Label("每天 "+(d.lib.config.at ?? "08:00"),systemImage:"clock")}
            }
            .font(.system(size:14,weight:.medium)).tracking(0.6)
            .foregroundStyle(.primary.opacity(0.64))
            .padding(.bottom,compact ? 13:17)
            Button {
                if paper != nil {d.homeAction()} else {d.panel = .sources}
            } label:{
                headline
            }
            .buttonStyle(.plain)
            .help(headingHelp).accessibilityLabel(headingLabel)

            HStack(spacing:13) {
                Button {if needsLogin {d.login()} else {d.homeAction()}} label:{
                    Label(primaryLabel,systemImage:needsLogin ? "person.crop.circle":paper != nil ? "book":(d.skipped != nil ? "arrow.clockwise":"sparkles"))
                        .font(.system(size:15,weight:.semibold))
                        .padding(.horizontal,23).frame(minWidth:137,minHeight:46).contentShape(Capsule())
                }
                .buttonStyle(CoverButton())
                .disabled(d.saving || (paper == nil && d.busy) || (needsLogin && d.signingIn))
                .help(needsLogin ? "在浏览器中使用 ChatGPT 登录":paper != nil ? "打开今日推荐":"使用 Codex 订阅额度检索并推荐论文")
                if let skipped=d.skipped {
                    Button {
                        if skipped.hidden {d.respond(skipped,"undo")}
                        else {d.go(.history,issue:skipped.issue);d.selected=skipped.uid}
                    } label:{
                        Label(skipped.hidden ? "撤销隐藏":"查看记录",systemImage:skipped.hidden ? "arrow.uturn.backward":"clock.arrow.circlepath")
                            .font(.system(size:14,weight:.medium)).padding(.horizontal,17).frame(height:46)
                    }.buttonStyle(QuietButton(radius:23)).crystal(23)
                }
                Button {d.panel = .sources} label:{
                    HStack(spacing:6) {
                        Image(systemName:"slider.horizontal.3")
                        if d.skipped==nil {Text("调整条件")}
                    }.accessibilityLabel("调整条件")
                        .font(.system(size:14,weight:.medium))
                        .padding(.horizontal,d.skipped==nil ? 19:13).frame(height:46).contentShape(Capsule())
                }.buttonStyle(QuietButton(radius:23)).crystal(23)
                    .overlay(Capsule().strokeBorder(.white.opacity(0.23),lineWidth:0.75).allowsHitTesting(false))
                    .help("调整研究方向、会议、期刊、年份和篇数")
            }.padding(.top,compact ? 27:35)
        }
    }
}

// Use the actual glyph metrics so a long Chinese title doesn't leave one character on its last line.
struct BalancedTitle:Layout {
    func sizeThatFits(proposal:ProposedViewSize,subviews:Subviews,cache:inout ())->CGSize {
        guard let text=subviews.first else {return .zero}
        let full=text.sizeThatFits(.unspecified)
        guard let width=proposal.width, width>0, full.width>width else{return full}
        let wrapped=text.sizeThatFits(.init(width:width,height:nil))
        let lines=(wrapped.height/full.height).rounded()
        guard lines>1,full.width<width*lines*0.93 else{return wrapped}
        // Retain the original line count and type size, letting SwiftUI choose word boundaries.
        var low=full.width/lines, high=width
        for _ in 0..<6 {
            let middle=(low+high)/2
            let height=text.sizeThatFits(.init(width:middle,height:nil)).height
            if abs(height-wrapped.height)<0.5 {high=middle} else {low=middle}
        }
        return CGSize(width:min(width,ceil(high)+1),height:wrapped.height)
    }
    func placeSubviews(in bounds:CGRect,proposal:ProposedViewSize,subviews:Subviews,cache:inout ()) {
        subviews.first?.place(at:bounds.origin,anchor:.topLeading,proposal:.init(width:bounds.width,height:nil))
    }
}

struct CoverButton:ButtonStyle {
    @Environment(\.colorScheme) var scheme
    @Environment(\.isEnabled) var enabled
    @Environment(\.accessibilityReduceMotion) var reduced
    @ViewState private var hover=false

    func makeBody(configuration:Configuration)->some View {
        let ink=Color(red:0.17,green:0.17,blue:0.23)
        let light=scheme == .light
        return configuration.label
            .foregroundStyle(light ? Color.white:ink)
            .background((light ? ink:Color.white).opacity(configuration.isPressed ? 0.80:hover ? 0.90:0.97),in:Capsule())
            .overlay(Capsule().strokeBorder(.white.opacity(0.14),lineWidth:0.8))
            .shadow(color:ink.opacity(light ? 0.16:0.08),radius:hover ? 10:6,y:4)
            .opacity(enabled ? 1:0.5)
            .scaleEffect(configuration.isPressed && !reduced ? 0.975:1)
            .onHover{hover=$0}
            .animation(reduced ? nil:.easeOut(duration:0.12),value:configuration.isPressed)
    }
}

private struct HomeLibrary:View {
    @EnvironmentObject var d:Desk
    @Environment(\.colorScheme) var scheme
    @Environment(\.accessibilityReduceTransparency) var solid
    let compact:Bool

    var body:some View {
        let unread=d.unreadCount
        return VStack(spacing:0) {
            entry(.library,"books.vertical",note:unread>0 ? "\(unread) 篇未读":"")
                .help("论文库\n共 \(d.inboxCount) 篇，\(unread) 篇未读")
            separator
            entry(.saved,"bookmark")
            separator
            entry(.archive,"archivebox")
            separator
            entry(.history,"clock.arrow.circlepath")
        }
        .padding(10)
        .background((scheme == .dark ? Color.black:Color.white).opacity(solid ? 0.94:0.23),in:RoundedRectangle(cornerRadius:27))
        .crystal(27,clear:true)
        .overlay {
            RoundedRectangle(cornerRadius:27,style:.continuous)
                .strokeBorder(LinearGradient(colors:[.white.opacity(scheme == .dark ? 0.25:0.68),
                                                     .white.opacity(0.06),.white.opacity(0.21)],
                                             startPoint:.topLeading,endPoint:.bottomTrailing),lineWidth:0.9)
                .allowsHitTesting(false)
        }
        .shadow(color:Color.black.opacity(0.045),radius:14,y:6)
    }
    var separator:some View {
        Rectangle().fill(.primary.opacity(0.11)).frame(height:0.6).padding(.leading,50).padding(.trailing,17)
    }
    func entry(_ page:Page,_ icon:String,note:String="")->some View {
        Button {d.go(page)} label:{
            HStack(spacing:13) {
                Image(systemName:icon).font(.system(size:17)).frame(width:22)
                Text(page.rawValue).font(.system(size:15,weight:.medium))
                Spacer(minLength:3)
                if !note.isEmpty {
                    Text(note).font(.system(size:12,weight:.medium)).monospacedDigit()
                        .foregroundStyle(.primary.opacity(0.67)).lineLimit(1)
                }
                Image(systemName:"chevron.right").font(.system(size:11,weight:.semibold))
                    .foregroundStyle(.primary.opacity(0.43))
            }.padding(.horizontal,16).frame(height:compact ? 49:55).contentShape(Rectangle())
        }
        .buttonStyle(QuietButton(radius:18)).help(page.rawValue)
    }
}
