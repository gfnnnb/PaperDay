import SwiftUI
import UniformTypeIdentifiers

struct Shell:View{
    @EnvironmentObject var d:Desk
    @Environment(\.colorScheme) var scheme
    @Environment(\.accessibilityReduceMotion) var reduced
    var body:some View{
        GeometryReader { geo in
            ZStack {
                Wall()
                if d.ready && !d.home {
                    (scheme == .dark ? Color.black:Color(white:0.97)).opacity(0.51).allowsHitTesting(false)
                }
                if d.ready {
                    HStack(spacing:0){
                        if d.sidebar && !d.focus && !d.home {
                            Sidebar().frame(width:geo.size.width<990 ? 195:221)
                                .transition(.move(edge:.leading).combined(with:.opacity))
                        }
                        ZStack(alignment:.top){
                            if d.home {Home()}
                            else if d.showHistory {History()}
                            else {Reader()}
                            if !d.focus && !d.home {
                                HStack(spacing:3){
                                    if !d.sidebar {
                                        QuietIcon("sidebar.left","显示侧栏"){withAnimation(reduced ? nil:.snappy){d.sidebar=true}}
                                        QuietIcon("house","返回首页"){d.go(.today,edit:true)}
                                    }
                                    Spacer()
                                    if d.showHistory {
                                        Tool("magnifyingglass","搜索论文库"){d.searchLibrary()}
                                    }
                                }
                                .padding(.leading,86).padding(.trailing,21).padding(.top,19)
                            }
                        }.frame(maxWidth:.infinity,maxHeight:.infinity)
                    }.disabled(d.removing)
                } else {
                    VStack(spacing:18){
                        PaperMark().frame(width:80)
                        if d.error.isEmpty {ProgressView().controlSize(.small)}
                        else {Text(d.error);Button("重新打开资料库"){d.load()}.glassControl()}
                    }
                }
                if d.removing {
                    HStack(spacing:10){
                        ProgressView().controlSize(.small)
                        Text("正在移除论文").font(.callout)
                    }.padding(.horizontal,20).padding(.vertical,13).crystal(22)
                }
                if !d.documentProgress.isEmpty {
                    VStack{
                        Spacer()
                        DocumentStatus().padding(.bottom,d.home ? 44:82)
                    }
                }
                if !d.toast.isEmpty {
                    VStack{
                        Spacer()
                        Text(d.toast).font(.system(size:13,weight:.medium)).padding(.horizontal,18).padding(.vertical,11).crystal(23)
                            .padding(.bottom,(d.home ? 44:85)+(d.documentProgress.isEmpty ? 0:50))
                    }.allowsHitTesting(false).transition(.opacity)
                }
            }
        }
        .ignoresSafeArea()
        .onDrop(of:[UTType.fileURL.identifier],isTargeted:nil,perform:d.dropPDF)

        .animation(reduced ? nil:.easeInOut(duration:0.16),value:d.toast)
        .sheet(item:$d.panel){panel in
            SheetPane(panel:panel).environmentObject(d)
        }
    }
}
struct Sidebar:View {
    @EnvironmentObject var d:Desk
    @Environment(\.colorScheme) var scheme
    @Environment(\.accessibilityReduceMotion) var reduced
    var body:some View{
        VStack(alignment:.leading,spacing:0){
            HStack{
                Spacer()
                Button{withAnimation(reduced ? nil:.snappy){d.sidebar=false}}label:{
                    Image(systemName:"sidebar.left").font(.system(size:16,weight:.medium)).frame(width:30,height:28)
                }.buttonStyle(QuietButton()).foregroundStyle(.secondary).help("隐藏侧栏").accessibilityLabel("隐藏侧栏")
            }.padding(.top,7).padding(.trailing,3)
            Button{d.go(.today,edit:true)}label:{HStack(spacing:10){
                Image(systemName:"house").font(.system(size:16,weight:.medium)).frame(width:20)
                Text("PaperDay").font(.system(size:18,weight:.semibold,design:.serif)).tracking(-0.4)
                Spacer()
            }.padding(.horizontal,12).frame(height:38).contentShape(Rectangle())}.buttonStyle(QuietButton(radius:19)).help("返回首页").accessibilityLabel("返回首页")
                .padding(.top,11).padding(.bottom,14)
            ForEach(Page.allCases,id:\.self){ page in
                let chosen=d.page==page && d.project==nil
                Button{d.go(page)}label:{
                    HStack(spacing:11){
                        Image(systemName:page.glyph).symbolRenderingMode(.hierarchical)
                            .font(.system(size:16,weight:.medium)).frame(width:20)
                            .foregroundStyle(chosen ? accent:.primary.opacity(0.75))
                        Text(page.rawValue).font(.system(size:14,weight:chosen ? .semibold:.regular))
                        Spacer(minLength:2)
                        if page == .saved && d.savedCount>0 {Text("\(d.savedCount)").font(.system(size:12)).foregroundStyle(.secondary)}
                    }.foregroundStyle(chosen ? accent:Color.primary)
                    .padding(.horizontal,12).frame(height:38).contentShape(Rectangle())
                    .background(chosen ? accent.opacity(scheme == .dark ? 0.21:0.115):.clear,in:Capsule())
                }.buttonStyle(QuietButton(radius:19)).padding(.bottom,3)
            }
            ScrollView{
              VStack(alignment:.leading,spacing:3){
                if !d.projects.isEmpty {
                    Text("项目").font(.system(size:12,weight:.semibold)).foregroundStyle(.secondary)
                        .padding(.leading,13).padding(.top,16).padding(.bottom,6)
                    ForEach(d.projects,id:\.self){name in ProjectLine(name:name)}
                    if d.lib.filed.contains(where:{($0.project ?? "").isEmpty}) {
                        ProjectLine(name:"")
                    }
                }
                HStack {
                Text("常用方案").font(.system(size:12,weight:.semibold)).foregroundStyle(.secondary)
                Spacer()
                Button{d.profile()}label:{Image(systemName:"plus").font(.system(size:12,weight:.semibold)).frame(width:26,height:26)}
                    .buttonStyle(QuietButton()).foregroundStyle(.secondary).help("保存当前方案").accessibilityLabel("保存当前方案")
                }.padding(.leading,13).padding(.trailing,5).padding(.top,16).padding(.bottom,2)
                    ForEach(Array(d.lib.profiles.enumerated()),id:\.offset){ idx,entry in
                        ProfileLine(idx:idx,p:entry)
                    }
                }.padding(.vertical,1)
            }.scrollIndicators(.hidden)
            Spacer(minLength:5)
            if d.isRunning {
                Button{d.go(.today)}label:{HStack{ProgressView().controlSize(.small);Text(d.stopping ? "正在停止":"正在生成推荐").font(.callout);Spacer()}.padding(10)}
                    .buttonStyle(QuietButton()).foregroundStyle(.blue)
            }
            if !d.status {
                Button{d.login()}label:{Label(d.loginLabel,systemImage:"person.crop.circle")}
                    .buttonStyle(.link).font(.callout).padding(.horizontal,13).padding(.bottom,12)
                    .disabled(d.signingIn || d.busy || d.saving)
            }
            Divider().padding(.horizontal,8)
            Button{d.panel = .settings}label:{
                HStack(spacing:11){
                    Image(systemName:"gearshape").font(.system(size:16)).frame(width:20)
                    Text("偏好设置").font(.system(size:14))
                    Spacer()
                }.padding(.horizontal,12).frame(height:38).contentShape(Rectangle())
            }.buttonStyle(QuietButton(radius:19)).padding(.top,9).padding(.bottom,13)
        }.padding(.horizontal,12)
        .frame(maxHeight:.infinity,alignment:.top)
        // Leave an uninterrupted surface behind the native title bar controls.
        .background(.regularMaterial)
        .overlay(alignment:.trailing){Divider()}
    }
}
private struct ProjectLine:View {
    @EnvironmentObject var d:Desk
    let name:String
    var body:some View {
        let chosen=d.project==name
        let title=name.isEmpty ? "未分组":name
        let count=d.lib.projectQueue(name).count
        Button {d.go(.library,project:name)} label:{
            HStack(spacing:7){
                Image(systemName:chosen ? "folder.fill":"folder").font(.system(size:14)).frame(width:18)
                    .foregroundStyle(name.isEmpty ? Color.secondary:accent)
                Text(title).font(.system(size:13,weight:chosen ? .semibold:.regular))
                    .lineLimit(1).truncationMode(.middle)
                Spacer(minLength:0)
                Text("\(count)").font(.caption.monospacedDigit()).foregroundStyle(.secondary)
            }.padding(.horizontal,10).frame(height:34).contentShape(Rectangle())
                .background(chosen ? accent.opacity(0.12):.clear,in:Capsule())
        }.buttonStyle(QuietButton(radius:17)).help("\(title) · \(count) 篇已翻译，尚未读完")
    }
}
struct ProfileLine:View{
    @EnvironmentObject var d:Desk
    let idx:Int
    let p:Setup
    @ViewState var hovered=false
    var body:some View{
        HStack(spacing:1){
            Button{d.apply(p)}label:{
                HStack(spacing:11){
                    Image(systemName:"tag.fill").font(.system(size:12)).foregroundStyle([Color.indigo,.pink,.orange,.teal][idx%4]).frame(width:20)
                    Text(p.name ?? p.title).font(.system(size:13.5)).lineLimit(1)
                    Spacer(minLength:0)
                }.padding(.leading,12).frame(height:33).contentShape(Rectangle())
            }
            Button{d.profile(idx)}label:{Image(systemName:"ellipsis").frame(width:24,height:26)}
                .opacity(hovered ? 1:0).accessibilityLabel("管理方案").help("管理方案")
        }.buttonStyle(.plain).padding(.trailing,4)
            .background(.primary.opacity(hovered ? 0.055:0),in:RoundedRectangle(cornerRadius:10))
            .onHover{hovered=$0}.contextMenu{Button("管理方案"){d.profile(idx)}}
    }
}
