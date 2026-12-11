// Pasa cada página de un PDF a una imagen, con PDFKit de macOS.
// Uso: swift pdf_a_imagenes.swift archivo.pdf carpeta_salida escala formato(png|jpg)
import PDFKit
import AppKit

let args = CommandLine.arguments
guard args.count >= 3, let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else {
  FileHandle.standardError.write("Uso: swift pdf_a_imagenes.swift archivo.pdf carpeta [escala] [png|jpg]\n".data(using: .utf8)!)
  exit(1)
}
let carpeta = args[2]
let escala: CGFloat = args.count > 3 ? CGFloat(Double(args[3]) ?? 3.0) : 3.0
let formato = args.count > 4 ? args[4] : "png"

for i in 0..<doc.pageCount {
  let pagina = doc.page(at: i)!
  let r = pagina.bounds(for: .mediaBox)
  let w = Int(r.width * escala), h = Int(r.height * escala)
  let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h,
                             bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                             colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  NSGraphicsContext.saveGraphicsState()
  let ctx = NSGraphicsContext(bitmapImageRep: rep)!
  NSGraphicsContext.current = ctx
  ctx.cgContext.setFillColor(NSColor.white.cgColor)
  ctx.cgContext.fill(CGRect(x: 0, y: 0, width: w, height: h))
  ctx.cgContext.scaleBy(x: escala, y: escala)
  pagina.draw(with: .mediaBox, to: ctx.cgContext)
  NSGraphicsContext.restoreGraphicsState()
  let datos: Data
  if formato == "jpg" {
    datos = rep.representation(using: .jpeg, properties: [.compressionFactor: 0.9])!
  } else {
    datos = rep.representation(using: .png, properties: [:])!
  }
  try! datos.write(to: URL(fileURLWithPath: String(format: "%@/p%02d.%@", carpeta, i + 1, formato)))
}
print(doc.pageCount)
