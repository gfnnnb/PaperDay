import SwiftUI

let accent=Color(nsColor:NSColor(name:nil){ appearance in
    if appearance.bestMatch(from:[.aqua,.darkAqua]) == .darkAqua {
        return NSColor(red:0.69,green:0.76,blue:1,alpha:1)
    }
    return NSColor(red:0.26,green:0.32,blue:0.55,alpha:1)
})

struct PaperMark:View {
    var body:some View {
        Canvas { g, size in
            g.scaleBy(x:size.width/120,y:size.height/100)
            func leaf(_ points:[CGPoint], _ colors:[Color],_ start:CGPoint,_ end:CGPoint){
                var p=Path()
                p.move(to:points[0])
                var j=1
                while j+2<points.count {
                    p.addCurve(to:points[j+2],control1:points[j],control2:points[j+1]);j+=3
                }
                p.closeSubpath()
                g.fill(p,with:.linearGradient(Gradient(colors:colors),startPoint:start,endPoint:end))
                g.stroke(p,with:.color(.white.opacity(0.65)),lineWidth:0.9)
            }
            func pt(_ x:CGFloat,_ y:CGFloat)->CGPoint {CGPoint(x:x,y:y)}
            let blue=Color(red:0.21,green:0.31,blue:0.56)
            let ocean=Color(red:0.50,green:0.67,blue:0.84)
            let lilac=Color(red:0.71,green:0.48,blue:0.59)
            let ice=Color(red:0.99,green:0.88,blue:0.86)
            var shadow=Path()
            shadow.addEllipse(in:CGRect(x:17,y:81,width:87,height:7))
            g.drawLayer{ctx in
                ctx.addFilter(.blur(radius:6))
                ctx.fill(shadow,with:.color(blue.opacity(0.35)))
            }
            leaf([pt(60,92),pt(37,82),pt(21,85),pt(9,86),pt(6,86),pt(5,84),pt(5,81),pt(4,67),pt(4,48),pt(4,39),pt(4,35),pt(6,33),pt(10,33),pt(32,34),pt(51,43),pt(60,57),pt(72,42),pt(89,35),pt(110,33),pt(114,32),pt(116,35),pt(116,39),pt(116,58),pt(115,69),pt(115,82),pt(115,85),pt(113,86),pt(110,86),pt(93,84),pt(76,85),pt(60,92)],[ocean,blue,.indigo],pt(13,38),pt(87,92))
            leaf([pt(60,91),pt(48,82),pt(29,78),pt(16,76),pt(13,76),pt(12,74),pt(12,71),pt(11,56),pt(11,39),pt(11,25),pt(11,21),pt(13,19),pt(17,20),pt(40,26),pt(51,34),pt(60,48),pt(61,61),pt(61,75),pt(60,91)],[ice,ocean.opacity(0.9),blue.opacity(0.8)],pt(9,18),pt(49,88))
            leaf([pt(60,91),pt(70,80),pt(89,77),pt(103,75),pt(107,75),pt(108,73),pt(108,69),pt(108,57),pt(108,46),pt(108,35),pt(108,31),pt(106,30),pt(102,31),pt(82,33),pt(70,40),pt(60,50),pt(60,60),pt(60,75),pt(60,91)],[lilac,.indigo.opacity(0.68),blue],pt(106,23),pt(54,87))
            leaf([pt(60,90),pt(54,77),pt(40,69),pt(29,64),pt(26,63),pt(25,60),pt(25,57),pt(25,41),pt(25,25),pt(25,14),pt(25,10),pt(28,9),pt(31,11),pt(44,18),pt(55,29),pt(60,44),pt(61,55),pt(61,74),pt(60,90)],[ice,Color(red:0.48,green:0.69,blue:0.92).opacity(0.84),blue.opacity(0.88)],pt(24,11),pt(63,88))
            leaf([pt(60,90),pt(67,76),pt(78,70),pt(89,65),pt(94,63),pt(95,60),pt(95,57),pt(95,51),pt(95,47),pt(95,41),pt(84,41),pt(78,36),pt(77,22),pt(67,28),pt(63,37),pt(60,44),pt(59,59),pt(59,76),pt(60,90)],[Color(red:1,green:0.8,blue:0.68),lilac.opacity(0.88),blue],pt(87,24),pt(64,87))
            let star=pt(94,19)
            var sparkle=Path()
            sparkle.move(to:pt(94,0))
            sparkle.addCurve(to:pt(113,19),control1:pt(97,15),control2:pt(98,16))
            sparkle.addCurve(to:pt(94,38),control1:pt(98,22),control2:pt(97,24))
            sparkle.addCurve(to:pt(75,19),control1:pt(91,24),control2:pt(90,22))
            sparkle.addCurve(to:pt(94,0),control1:pt(90,16),control2:pt(91,15))
            g.fill(sparkle,with:.linearGradient(Gradient(colors:[.pink,Color(red:0.86,green:0.33,blue:0.31),lilac]),startPoint:pt(80,9),endPoint:pt(star.x+16,34)))
        }
        .aspectRatio(1.2,contentMode:.fit)
        .accessibilityHidden(true)
    }
}

extension View {
    @ViewBuilder func crystal(_ radius:CGFloat=24,clear:Bool=false)->some View {
        if #available(macOS 26.0,*) {
            self.glassEffect(clear ? .clear:.regular,in:RoundedRectangle(cornerRadius:radius,style:.continuous))
        }else{
            self.background(.regularMaterial,in:RoundedRectangle(cornerRadius:radius,style:.continuous))
        }
    }
    @ViewBuilder func glassControl(primary:Bool=false)->some View {
        if #available(macOS 26.0,*) {
            if primary {self.buttonStyle(.glassProminent).tint(Color(red:0.27,green:0.32,blue:0.50))}
            else {self.buttonStyle(.glass)}
        }else{
            if primary {self.buttonStyle(.borderedProminent).tint(accent)}
            else {self.buttonStyle(.bordered)}
        }
    }
    @ViewBuilder func hideScrollSurface()->some View {
        self.scrollContentBackground(.hidden).background(.clear)
    }
}
struct Tool:View {
    var glyph:String
    var name:String
    var active:Bool
    var bodyAction:()->Void
    init(_ symbol:String,_ title:String,active:Bool=false,action:@escaping ()->Void) {
        glyph=symbol;name=title;self.active=active;self.bodyAction=action
    }
    var body:some View{
        Button(action:bodyAction){
            Image(systemName:glyph).font(.system(size:15,weight:.medium))
                .foregroundStyle(active ? accent:Color.primary)
                .frame(width:26,height:26).contentShape(Circle())
        }
        .buttonBorderShape(.circle).glassControl().controlSize(.large)
        .accessibilityLabel(name).help(name)
    }
}
struct QuietButton:ButtonStyle {
    var radius:CGFloat=9
    func makeBody(configuration:Configuration)->some View{
        QuietBody(label:configuration.label,down:configuration.isPressed,r:radius)
    }
    struct QuietBody<T:View>:View{
        var label:T
        var down:Bool
        var r:CGFloat
        @ViewState private var hovering=false
        var body:some View{
            label.background(.primary.opacity(down ? 0.12:hovering ? 0.055:0),in:RoundedRectangle(cornerRadius:r))
                .contentShape(Rectangle()).onHover{hovering=$0}
        }
    }
}
struct Flow:Layout{
    var gap:CGFloat=8
    func arrange(_ width:CGFloat,_ views:Subviews)->([CGPoint],CGFloat){
        var points=[CGPoint]()
        var x:CGFloat=0,y:CGFloat=0,h:CGFloat=0
        for v in views{
            let sz=v.sizeThatFits(.unspecified)
            if x>0 && x+sz.width>width {x=0;y+=h+gap;h=0}
            points.append(CGPoint(x:x,y:y))
            h=max(h,sz.height);x+=min(width,sz.width)+gap
        }
        return (points,y+h)
    }
    func sizeThatFits(proposal:ProposedViewSize,subviews:Subviews,cache:inout ())->CGSize {
        let w=proposal.width ?? 500
        return .init(width:w,height:arrange(w,subviews).1)
    }
    func placeSubviews(in bounds:CGRect,proposal:ProposedViewSize,subviews:Subviews,cache:inout ()){
        let points=arrange(bounds.width,subviews).0
        for (i,v) in subviews.enumerated(){
            let p=points[i];let w=min(bounds.width,v.sizeThatFits(.unspecified).width)
            v.place(at:CGPoint(x:bounds.minX+p.x,y:bounds.minY+p.y),anchor:.topLeading,proposal:.init(width:w,height:nil))
        }
    }
}
struct Wall:View {
    @Environment(\.colorScheme) var scheme
    static let day=NSImage(contentsOf:Bundle.main.url(forResource:"Day",withExtension:"png")!)!
    static let night=NSImage(contentsOf:Bundle.main.url(forResource:"Night",withExtension:"png")!)!
    var body:some View{
        GeometryReader { g in
            Image(nsImage:scheme == .light ? Self.day:Self.night)
                .resizable().interpolation(.high).scaledToFill()
                .frame(width:g.size.width,height:g.size.height).clipped().accessibilityHidden(true)
        }.ignoresSafeArea().allowsHitTesting(false)
    }
}

// Refer to the property wrapper explicitly when building with Command Line Tools.
typealias ViewState<Value> = SwiftUI.State<Value>

// Keep the frequent actions readable without placing a separate glass disc under every icon.
struct QuietIcon:View {
    let name:String
    let glyph:String
    let size:CGFloat
    let active:Bool
    let action:()->Void
    @Environment(\.isEnabled) private var enabled
    init(_ glyph:String,_ name:String,size:CGFloat=16,active:Bool=false,action:@escaping ()->Void){
        self.glyph=glyph;self.name=name;self.size=size;self.active=active;self.action=action
    }
    var body:some View{
        Button(action:action){
            Image(systemName:glyph).font(.system(size:size,weight:.medium))
                .foregroundStyle(active ? accent:Color.primary.opacity(0.82))
                .frame(width:34,height:34).contentShape(Circle())
        }
        .buttonStyle(QuietButton(radius:17)).opacity(enabled ? 1:0.30)
        .accessibilityLabel(name).help(name)
    }
}
