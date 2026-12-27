import SwiftUI

struct SheetPane:View{
    @EnvironmentObject var d:Desk
    let panel:Panel
    var body:some View{
        VStack(spacing:0){
            switch panel {
            case .sources: Sources()
            case .profiles: Profiles()
            case .settings: Settings()
            case .profile(let idx): ProfileEdit(idx:idx)
            case .issue: IssueInfo()
            case .add: ImportPane()
            case .labels(let uid): LabelsPane(uid:uid)
            case .notes: NoteSettings()
            }
        }
        .frame(width:520)
        .padding(24)
        .background(.regularMaterial)
    }
}

struct SheetTitle:View{
    @EnvironmentObject var d:Desk
    let text:String
    init(_ text:String){self.text=text}
    var body:some View{
        HStack{
            Text(text).font(.system(size:21,weight:.semibold))
            Spacer()
            Button{d.panel=nil}label:{Image(systemName:"xmark").font(.system(size:12,weight:.semibold)).frame(width:23,height:23)}
                .buttonBorderShape(.circle).glassControl().keyboardShortcut(.cancelAction).accessibilityLabel("关闭")
        }.padding(.bottom,20)
    }
}
struct SectionTitle:View{
    let text:String
    init(_ text:String){self.text=text}
    var body:some View{
        Text(text).font(.system(size:13,weight:.semibold)).foregroundStyle(.secondary)
            .frame(maxWidth:.infinity,alignment:.leading).padding(.bottom,9)
    }
}
struct Sources:View{
    @EnvironmentObject var d:Desk
    @ViewState private var year="latest"
    @ViewState private var count=5
    @ViewState private var topic=""
    @ViewState private var project=""
    @ViewState private var chosen:[String]=[]
    @ViewState private var journal=""
    @ViewState private var message=""
    var known:[String]{d.lib.conferences+["arXiv"]+d.lib.journals}
    var body:some View{

        SheetTitle("推荐条件")
        VStack(alignment:.leading,spacing:9){
            ProjectField(name:$project)
            TextField("输入研究方向，留空不限方向",text:$topic,axis:.vertical).lineLimit(1...2)
                .font(.system(size:16,weight:.medium)).textFieldStyle(.roundedBorder).controlSize(.large)
            HStack{
                Text("多个关键词用逗号分隔").font(.callout).foregroundStyle(.secondary)
                Spacer()
                Picker("年份",selection:$year){
                    ForEach(d.years,id:\.self){item in
                        Text(item=="latest" ? (chosen.allSatisfy{d.lib.conferences.contains($0)} ? "最新一届":"近期论文"):item+" 年").tag(item)
                    }
                }.labelsHidden().fixedSize().help("论文年份")
                Picker("篇数",selection:$count){
                    ForEach(1...10,id:\.self){n in Text("\(n) 篇").tag(n)}
                }.labelsHidden().fixedSize().help("手动推荐篇数，定时推荐每天一篇")
            }
        }.padding(.bottom,17)


        ScrollView {
            SectionTitle(d.manual ? "会议与预印本":"每日推荐 · 仅限顶会")
            chips(d.lib.conferences+(d.manual ? ["arXiv"]:[])).padding(.bottom,16)
            if d.manual {
                SectionTitle("学术期刊")
                chips(d.lib.journals+chosen.filter{!known.contains($0)})
            }
        }.frame(height:d.manual ? min(255,max(120,(NSApp.mainWindow?.frame.height ?? 770)-425)):120)
        if d.manual {
        HStack(spacing:10){
                TextField("其他期刊的完整英文名或 ISSN",text:$journal)
                    .textFieldStyle(.roundedBorder).controlSize(.large).onSubmit{_=add()}
                Button("添加"){_=add()}.disabled(journal.trim.isEmpty).glassControl()
            }.padding(.top,14).padding(.bottom,4)
        }else{
            Text("保存后，每天 \(d.lib.config.at ?? "09:00") 推荐 1 篇，自动放入所选项目。")
                .font(.callout).foregroundStyle(.secondary).frame(maxWidth:.infinity,alignment:.leading)
        }
        HStack{
            Text(message.isEmpty ? "已选 \(chosen.count) / 10 个来源":message)
                .foregroundStyle(message.isEmpty ? Color.secondary:Color.orange).font(.callout)
            Spacer()
            Button("取消"){d.panel=nil}.glassControl()
            Button("保存设置"){
                guard add(),!chosen.isEmpty else{return}
                guard topic.count<=200 else {message="研究方向最多 200 个字符";return}
                var value=d.draft
                value.project=project.trim.isEmpty ? nil:project.trim
                value.venues=chosen;value.year=year;value.count=count;value.topic=topic.trim
                d.save(value)
            }.keyboardShortcut(.defaultAction).glassControl(primary:true).disabled(d.saving || (chosen.isEmpty && journal.trim.isEmpty))
        }.controlSize(.large).padding(.top,18)
        .onAppear{
            chosen=d.draft.venues.filter{d.manual || d.lib.conferences.contains($0)}
            project=d.draft.project ?? "";topic=d.draft.topic;count=d.draft.count;year=d.draft.year
        }
    }
    func chips(_ names:[String])->some View{
        Flow(gap:8){
            ForEach(names,id:\.self){item in
                let picked=chosen.contains(item)
                Button{
                    message=""
                    if picked {chosen.removeAll{$0==item}}
                    else if chosen.count<10 {chosen.append(item)}
                    else {message="最多可选 10 个来源"}
                }label:{
                    HStack(spacing:5){
                        Image(systemName:picked ? "checkmark":"plus").font(.system(size:11,weight:.semibold))
                        Text(item).lineLimit(1).truncationMode(.tail)
                    }
                    .font(.system(size:13,weight:.medium))
                    .padding(.horizontal,13).frame(height:31)
                    .background(picked ? accent.opacity(0.135):.primary.opacity(0.055),in:Capsule())
                    .foregroundStyle(picked ? accent:Color.primary)
                }.buttonStyle(.plain).help(item)
            }
        }
    }
    func add()->Bool {
        let input=journal.trim
        if input.isEmpty{return true}
        if input.count>120{message="请改用期刊 ISSN";return false}
        if !chosen.contains(where:{$0.lowercased()==input.lowercased()}){
            if chosen.count>=10{message="最多可选 10 个来源";return false}
            chosen.append(known.first{$0.lowercased()==input.lowercased()} ?? input)
        }
        journal="";message="";return true
    }
}
extension String{
    var trim:String{trimmingCharacters(in:.whitespacesAndNewlines)}
}
struct ProfileEdit:View{
    @EnvironmentObject var d:Desk
    let idx:Int?
    @ViewState private var name=""
    @ViewState private var replace=false
    @ViewState private var confirm=false
    var source:Setup{
        if let i=idx,d.lib.profiles.indices.contains(i),!replace{return d.lib.profiles[i]}
        return d.draft
    }
    var duplicated:Bool {d.lib.profiles.enumerated().contains{$0.offset != idx && $0.element.name==name.trim}}
    var body:some View{
        SheetTitle(idx==nil ? "保存为常用方案":"管理方案")
        SectionTitle("方案名称")
        TextField("方案名称",text:$name).controlSize(.large).textFieldStyle(.roundedBorder)
        VStack(alignment:.leading,spacing:8){
            if let name=source.project {Label(name,systemImage:"folder")}
            Text(source.title).font(.headline).lineLimit(2)
            Text(source.venues.joined(separator:"  ·  ")).lineLimit(3)
            Text((source.year=="latest" ? "最新一届或近期论文":source.year)+"  ·  \(source.count) 篇").foregroundStyle(.secondary)
        }.padding(16).frame(maxWidth:.infinity,alignment:.leading)
            .background(.primary.opacity(0.045),in:RoundedRectangle(cornerRadius:14)).padding(.vertical,16)
        if let idx,d.lib.profiles.indices.contains(idx),d.lib.profiles[idx].cleanProfile != d.draft.cleanProfile {
            Toggle("用当前筛选条件更新此方案",isOn:$replace).frame(maxWidth:.infinity,alignment:.leading)
        }
        if duplicated || name.trim.count>32 {Text(duplicated ? "方案名称已存在":"名称最长为 32 个字").font(.callout).foregroundStyle(.orange)}
        HStack{
            if let idx {
                Button("删除方案",role:.destructive){confirm=true}
                    .confirmationDialog("删除此方案？已保存的论文会保留。",isPresented:$confirm,titleVisibility:.visible){
                        Button("删除",role:.destructive){var next=d.lib.profiles;next.remove(at:idx);d.saveProfiles(next)}
                        Button("取消",role:.cancel){}
                    }
            }
            Spacer()
            Button("取消"){d.panel=nil}.glassControl()
            Button("保存"){
                var next=d.lib.profiles,c=source.cleanProfile;c.name=name.trim
                if let idx {next[idx]=c}else{next.append(c)}
                d.saveProfiles(next)
            }.keyboardShortcut(.defaultAction).glassControl(primary:true)
                .disabled(d.saving || duplicated || name.trim.isEmpty || name.trim.count>32 || source.venues.isEmpty)
        }.controlSize(.large).padding(.top,20)
        .onAppear{
            if let idx,d.lib.profiles.indices.contains(idx) {name=d.lib.profiles[idx].name ?? "";return}
            let suggestion=String((d.draft.project ?? d.draft.title).prefix(28));name=suggestion
            var n=2
            while d.lib.profiles.contains(where:{$0.name==name}){name=suggestion+" \(n)";n+=1}
        }
    }
}
struct Settings:View{
    @EnvironmentObject var d:Desk
    @ViewState var enabled=false
    @ViewState var time=Date()
    @ViewState var size=15
    var body:some View{
        SheetTitle("偏好设置")
        HStack{
            Circle().fill(d.status ? Color.green:Color.orange).frame(width:7,height:7)
            if d.status {Text("Codex 已连接")}
            else {Button(d.loginLabel){d.login()}.buttonStyle(.link).disabled(d.signingIn || d.busy || d.saving)}
            Spacer()
            Button("推荐条件"){d.panel = .sources}.buttonStyle(.link).disabled(d.isRunning)
        }.padding(.bottom,16)
        if !d.status && !d.loginError.isEmpty {
            Text(d.loginError).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
        }
        VStack(spacing:0){
            Toggle(isOn:$enabled){
                VStack(alignment:.leading,spacing:5){
                    Text("每天推荐一篇").fontWeight(.medium)
                    Text("使用已保存的方向和来源，当天已有推荐则跳过").font(.callout).foregroundStyle(.secondary)
                }.frame(maxWidth:.infinity,alignment:.leading)
            }.toggleStyle(.switch).padding(16).disabled(d.busy)
            Divider().padding(.leading,16)
            DatePicker("推荐时间",selection:$time,displayedComponents:.hourAndMinute)
                .padding(16).disabled(d.busy)
                .help("可以先保存时间，只有开启每天推荐一篇后才会运行")
            Divider().padding(.leading,16)
            HStack{
                Text("正文字号");Spacer()
                Text("\(size) pt").foregroundStyle(.secondary).monospacedDigit()
                Stepper("字号",value:$size,in:14...19).labelsHidden()
            }.padding(16)
        }.background(.primary.opacity(0.045),in:RoundedRectangle(cornerRadius:16))
        VStack(alignment:.leading,spacing:6){
            if let name=d.lib.config.project {Label(name,systemImage:"folder").fontWeight(.medium)}
            Text(d.lib.config.title+"  ·  "+d.lib.config.venues.joined(separator:" / ")).lineLimit(2)
            Text("定时推荐需要 Mac 已登录并联网，使用 Codex 订阅额度。翻译和精读由你手动启动。PDF 优先用 WPS 打开，不可用时使用系统默认阅读器。").fixedSize(horizontal:false,vertical:true)
        }.font(.callout).foregroundStyle(.secondary).lineSpacing(3).frame(maxWidth:.infinity,alignment:.leading).padding(.vertical,17)
        HStack{
            Button("Obsidian 笔记…"){d.panel = .notes}.buttonStyle(.link)
            Spacer()
            Button("取消"){d.panel=nil}.glassControl()
            Button("保存"){
                d.size=size;UserDefaults.standard.set(size,forKey:"readingSize")
                var c=d.lib.config
                let parts=Calendar.current.dateComponents([.hour,.minute],from:time)
                c.auto=enabled;c.at=String(format:"%02d:%02d",parts.hour ?? 8,parts.minute ?? 0)
                if !d.isRunning && c != d.lib.config {d.save(c)}
                else {d.panel=nil;d.say("偏好已保存")}
            }.keyboardShortcut(.defaultAction).glassControl(primary:true).disabled(d.saving)
        }.controlSize(.large)
        .onAppear{
            size=d.size;enabled = !d.manual
            let hm=(d.lib.config.at ?? "08:00").split(separator:":").compactMap{Int($0)}
            if hm.count==2 {time=Calendar.current.date(bySettingHour:hm[0],minute:hm[1],second:0,of:Date()) ?? Date()}
        }
    }
}
struct IssueInfo:View{
    @EnvironmentObject var d:Desk
    var body:some View{
        SheetTitle("筛选记录")
        if let issue=d.issue{
            ScrollView{
            HStack{Text(issue.day+"   "+issue.time);Spacer();Text(issue.automatic ? "自动生成":"手动生成")}.foregroundStyle(.secondary)
            ForEach(issue.volumes.indices,id:\.self){j in
                let v=issue.volumes[j]
                HStack{Text(v.name+" "+v.year);Spacer();Text("\(v.count) 条")}.padding(.vertical,9)
                Divider()
            }
            Text("共读取 \(issue.total) 条记录，匹配 \(issue.matched) 篇未推荐论文。Codex 比较了 \(issue.candidates) 篇候选，其中 \(issue.abstracts) 篇有摘要。").lineSpacing(4).frame(maxWidth:.infinity,alignment:.leading).padding(.top,16)
            ForEach(issue.notes.indices,id:\.self){j in Text(issue.notes[j]).foregroundStyle(.secondary).padding(.top,8)}
            }.frame(height:min(390,145+CGFloat(issue.volumes.count+issue.notes.count)*39))
        }
    }
}

struct Profiles:View {
    @EnvironmentObject var d:Desk
    var body:some View{
        SheetTitle("常用方案")
        if d.lib.profiles.isEmpty {
            Text("保存常用的研究方向和来源，下次可直接套用。").foregroundStyle(.secondary).padding(.vertical,30)
        }else{
            ScrollView{
                VStack(spacing:5){
                    ForEach(Array(d.lib.profiles.enumerated()),id:\.offset){idx,p in
                        HStack{
                            Button{
                                d.apply(p);d.panel=nil
                            }label:{
                                HStack(spacing:12){
                                    Image(systemName:"tag.fill").foregroundStyle([Color.indigo,.pink,.orange,.teal][idx%4])
                                    VStack(alignment:.leading,spacing:6){
                                        Text(p.name ?? p.title).font(.system(size:15,weight:.semibold))
                                        Text(p.venues.joined(separator:"  ·  ")+"  ·  \(p.count) 篇").foregroundStyle(.secondary).lineLimit(1)
                                    }
                                    Spacer()
                                    if p.cleanProfile==d.draft.cleanProfile {Image(systemName:"checkmark").foregroundStyle(.blue)}
                                }.padding(10).contentShape(Rectangle())
                            }.buttonStyle(QuietButton())
                            Button{d.profile(idx)}label:{Image(systemName:"ellipsis").frame(width:30,height:28)}
                                .accessibilityLabel("管理方案").buttonStyle(QuietButton())
                        }
                    }
                }
            }.frame(height:min(306,CGFloat(d.lib.profiles.count)*67))
        }
        HStack{
            Button("编辑推荐条件"){d.panel = .sources}.glassControl().disabled(d.isRunning)
            Spacer()
            Button("保存当前方案"){d.profile()}.glassControl(primary:true).disabled(d.isRunning)
        }.controlSize(.large).padding(.top,18)
    }
}
