// Run with tests/project-queue.zsh. No real library, file operations or network.
import AppKit

@main
struct ProjectQueueTests {
    static func paper(_ id:String, _ finished:Int64=0, translated:Bool=true,
                      project:String="A", feedback:String?=nil, saved:Int64=0,
                      archived:Int64=0) -> Paper {
        Paper(uid:id,issue:1,saved:saved,finished:finished,archived:archived,
              hasPDF:true,hasTranslation:translated,project:project,feedback:feedback,
              title:id,venue:"KDD",year:"2026",url:"",authors:"",abstract:"",
              original:"",pdf:"",published:"",zh:id,why:"",method:"",result:"",evidence:"",tag:"")
    }

    @MainActor
    static func main() async throws {
        setenv("PAPERDAY_HOME","/tmp/PaperDayTests",0)
        _=NSApplication.shared
        let desk=Desk()
        precondition(Vault.preferences==nil && desk.vault.isEmpty && !desk.autoNotes)
        let env=["PAPERDAY_RUNTIME":"/example/PDF tools"]
        let available:(String)->Bool={_ in true}
        precondition(DocumentRuntime.python(for:"document",env:env,executable:available).path=="/example/PDF tools/python/bin/python")
        precondition(DocumentRuntime.python(for:"import",env:env,executable:{_ in false}).path=="/usr/bin/python3")
        precondition(DocumentRuntime.python(for:"state",env:env,executable:available).path=="/usr/bin/python3")
        precondition(DocumentRuntime.python(for:"document",env:[:],executable:available).path.hasSuffix("/PaperDay/runtime/python/bin/python"))
        let resources=URL(fileURLWithPath:"/Test Directory/PaperDay.app/Contents/Resources")
        let core="/Test Directory/PaperDay.app/Contents/Helpers/PaperDayCore"
        let args=["-I","-B",resources.appendingPathComponent("launch.py").path]
        for op in ["document","import","state","saveGenerate","remove","login"] {
            let full=DocumentRuntime.command(for:op,resources:resources,env:env,
                                               exists:{$0.hasSuffix("/Resources/tools/runtime.json")},executable:available)
            precondition(!full.browserOnly && full.program.path==core && full.arguments.isEmpty)
            let built=DocumentRuntime.command(for:op,resources:resources,env:env,executable:{$0 == core})
            precondition(built.browserOnly && built.program.path==core && built.arguments.isEmpty)
            let source=DocumentRuntime.command(for:op,resources:resources,env:env,executable:{_ in false})
            precondition(!source.browserOnly && source.program.path=="/usr/bin/python3" && source.arguments==args)
            let installed=DocumentRuntime.command(for:op,resources:resources,env:env,executable:available)
            if op=="document" || op=="import" {
                precondition(!installed.browserOnly && installed.program.path=="/example/PDF tools/python/bin/python" && installed.arguments==args)
            } else {
                precondition(installed.program.path==core && installed.arguments.isEmpty)
            }
        }
        let legacy=DocumentRuntime.command(for:"document",resources:resources,env:[:],
                                           executable:{$0==core || $0.contains("CodexResearchSkills")})
        precondition(legacy.program.path.hasSuffix("/CodexResearchSkills/python/bin/python") && legacy.arguments==args)
        let account=Desk()
        var requests=[String]()
        account.transmit={msg in requests.append(msg["cmd"] as! String)}
        account.load()
        precondition(requests==["state"] && !account.signingIn)
        account.ready=true
        account.login()
        account.login()
        precondition(requests==["state","login"] && account.signingIn)
        account.receive(["event":"error","message":"登录超时"],cmd:"login")
        precondition(!account.signingIn && !account.status && account.loginError=="登录超时")
        account.login()
        account.receive(["event":"login","connected":true],cmd:"login")
        precondition(account.status && !account.signingIn && account.loginError.isEmpty)
        await checkReaders()
        desk.lib.papers=[
            paper("plain",translated:false,saved:1),paper("newest"),
            paper("finished",25),paper("hidden",feedback:"dislike"),paper("reading",-1),
            paper("other",project:"B"),paper("archived",archived:35),
            paper("older"),paper("legacy-seen",feedback:"seen")
        ]
        desk.reindex()
        desk.go(.library,project:"A")
        func check(_ ids:[String], _ selected:String?) {
            precondition(desk.visible.map(\.uid)==ids,"Unexpected order: \(desk.visible.map(\.uid))")
            if desk.current?.uid != selected || desk.selected != selected {
                print("Unexpected selection for \(ids): \(desk.selected ?? "-"), expected \(selected ?? "-")")
                exit(1)
            }
        }
        func mark(_ uid:String,_ finished:Int64) {
            desk.receive(["event":"marked","field":"finished","uid":uid,"value":finished],cmd:"mark")
        }
        check(["reading","newest","archived","older"],"reading")
        precondition(desk.lib.projectQueue("A").count==desk.collectionCount)
        desk.query="hidden"
        check([],nil)
        desk.clearFilters()
        desk.openProject("A",from:desk.lib.papers[0])
        check(["reading","newest","archived","older"],"reading")
        desk.selected="newest"
        mark("newest",102)
        check(["reading","archived","older"],"archived")
        precondition(desk.lib.projectQueue("A").count==3)
        desk.readFilter = .unread
        check(["archived","older"],"archived")
        desk.clearFilters()
        desk.go(.library)
        desk.readFilter = .read
        check(["newest","finished"],"newest")
        mark("newest",0)
        desk.go(.library,project:"A")
        check(["reading","newest","archived","older"],"reading")
        desk.acceptDocument(DocumentUpdate(uid:"plain",task:"translate",path:"",notice:"",recordPath:"",
                           archived:0,hasPDF:true,hasTranslation:true,hasReview:false,legacyTranslation:false,
                           notePath:nil,hasReport:false))
        check(["reading","plain","newest","archived","older"],"reading")
        desk.go(.library,project:"B")
        desk.focus=true
        mark("other",888)
        check([],nil)
        precondition(!desk.focus && desk.collectionCount==0)
        desk.go(.archive)
        check(["archived"],"archived")
        desk.go(.saved)
        check(["plain"],"plain")
        desk.go(.library,project:"A")
        desk.receive(["event":"marked","field":"finished","uid":"reading","value":Int64(444),
                      "archived":Int64(444),"recordPath":"/tmp/已归档/A/文献记录/reading.md"],cmd:"mark")
        check(["plain","newest","archived","older"],"plain")
        desk.lib.papers.append(paper("finished-b",55,project:"B",archived:555))
        desk.lib.papers.append(paper("ungrouped",66,project:"",archived:666))
        desk.reindex()
        desk.go(.archive)
        precondition(desk.archiveProjects==["A","B",""])
        check(["reading","archived","finished-b","ungrouped"],"reading")
        desk.archiveProject="A"
        check(["reading","archived"],"reading")
        precondition(desk.archiveFolder?.path=="/tmp/已归档/A")
        desk.archiveProject="B"
        check(["finished-b"],"finished-b")
        desk.receive(["event":"marked","field":"finished","uid":"finished-b","value":Int64(0),
                      "archived":Int64(0),"recordPath":""],cmd:"mark")
        precondition(desk.archiveProject==nil)
        check(["reading","archived","ungrouped"],"reading")
        desk.archiveProject=""
        check(["ungrouped"],"ungrouped")
        desk.go(.library)
        precondition(desk.archiveProject==nil && !desk.visible.contains(where:{$0.uid=="reading"}))
        print("Project queue, status, translation, selection, search, archive, reader and note checks passed.")
    }

    @MainActor
    static func checkReaders() async {
        var linked=paper("link")
        linked.pdf="https://arxiv.org/pdf/2601.12345"
        linked.original="https://arxiv.org/abs/2601.12345"
        linked.url="https://iclr.cc/virtual/2026/poster/123"
        precondition(linked.browserOriginal(browserOnly:true)==nil)
        linked.hasPDF=false
        precondition(linked.browserOriginal(browserOnly:false)==nil)
        precondition(linked.browserOriginal(browserOnly:true)?.absoluteString==linked.pdf)
        linked.pdf="file:///tmp/a.pdf"
        precondition(linked.browserOriginal(browserOnly:true)?.absoluteString==linked.original)
        linked.original="https://arxiv.org.evil.invalid"
        precondition(linked.browserOriginal(browserOnly:true)?.absoluteString==linked.url)
        linked.url="https://arxiv.org:1234/"
        precondition(linked.browserOriginal(browserOnly:true)==nil)
        let desk=Desk()
        desk.lib.papers=[paper("new"),paper("read",25)]
        let wps=URL(fileURLWithPath:"/WPS.app",isDirectory:true)
        let other=URL(fileURLWithPath:"/Other.app",isDirectory:true)
        var marks=[String]()
        desk.transmit={msg in
            precondition(msg["cmd"] as? String == "mark" && msg["onOpen"] as? Bool == true && msg["reading"] as? Bool == true)
            marks.append(msg["uid"] as! String)
        }
        func check(_ preferred:URL?,_ fallback:URL?,_ success:URL?,_ attempts:[URL],
                   id:String?="new",marked:Bool) async {
            var tried=[URL]()
            marks.removeAll()
            let result=await desk.tryPDFReaders(wps:preferred,fallback:fallback,readID:id){reader in
                tried.append(reader)
                return reader==success
            }
            precondition(tried==attempts && result==(success != nil))
            precondition(marks==(marked ? ["new"]:[]))
        }
        await check(wps,other,wps,[wps],marked:true)
        await check(nil,other,other,[other],marked:true)
        await check(wps,other,other,[wps,other],marked:true)
        await check(wps,other,nil,[wps,other],marked:false)
        await check(wps,wps,nil,[wps],marked:false)
        await check(nil,nil,nil,[],marked:false)
        await check(wps,other,wps,[wps],id:"read",marked:false)
        await check(wps,other,wps,[wps],id:nil,marked:false)
    }
}
