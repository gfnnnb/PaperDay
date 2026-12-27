import SwiftUI
import AppKit

@main struct MakeIcon {
    @MainActor static func main() throws {
        _=NSApplication.shared
        let dir=URL(fileURLWithPath:CommandLine.arguments[1])
        let plate=RoundedRectangle(cornerRadius:186,style:.continuous)
        let content=ZStack{
            plate.fill(LinearGradient(colors:[Color(red:1,green:0.975,blue:0.946),
                Color(red:1,green:0.87,blue:0.85),Color(red:0.86,green:0.88,blue:0.96)],
                startPoint:.topLeading,endPoint:.bottomTrailing))
                .overlay(plate.strokeBorder(.white.opacity(0.65),lineWidth:6))
                .frame(width:822,height:822)
                .shadow(color:Color.black.opacity(0.19),radius:18,y:13)
            PaperMark().frame(width:638,height:532).offset(y:10)
        }.frame(width:1024,height:1024).environment(\.colorScheme,.light)
        let renderer=ImageRenderer(content:content)
        for side in [16,32,128,256,512] {
            for density in [1,2] {
                renderer.scale=CGFloat(side*density)/1024
                guard let image=renderer.cgImage,
                      let data=NSBitmapImageRep(cgImage:image).representation(using:.png,properties:[:])
                else {throw CocoaError(.fileWriteUnknown)}
                let file="icon_\(side)x\(side)"+(density==1 ? "":"@2x")+".png"
                try data.write(to:dir.appendingPathComponent(file))
            }
        }
    }
}
