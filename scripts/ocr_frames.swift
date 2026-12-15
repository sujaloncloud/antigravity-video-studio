import Foundation
import Vision
import AppKit

// Usage: swift scripts/ocr_frames.swift <frames_dir>
let args = CommandLine.arguments
guard args.count >= 2 else {
    fputs("Usage: swift ocr_frames.swift <frames_dir>\n", stderr)
    exit(1)
}

let framesDir = URL(fileURLWithPath: args[1], isDirectory: true)
let fm = FileManager.default
let files = (try? fm.contentsOfDirectory(at: framesDir, includingPropertiesForKeys: nil))?
    .filter { ["png", "jpg", "jpeg"].contains($0.pathExtension.lowercased()) }
    .sorted { $0.lastPathComponent < $1.lastPathComponent } ?? []

var results: [[String: Any]] = []

for fileURL in files {
    guard let image = NSImage(contentsOf: fileURL),
          let cgImage = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        continue
    }

    var frameTexts: [[String: Any]] = []
    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    let request = VNRecognizeTextRequest { req, _ in
        guard let observations = req.results as? [VNRecognizedTextObservation] else { return }
        let sorted = observations.sorted { $0.boundingBox.origin.y > $1.boundingBox.origin.y }
        for obs in sorted {
            if let top = obs.topCandidates(1).first {
                let box = obs.boundingBox
                let topY = 1.0 - box.origin.y - box.size.height
                frameTexts.append([
                    "text": top.string,
                    "confidence": round(Double(top.confidence) * 1000.0) / 1000.0,
                    "bbox": [
                        "x": round(Double(box.origin.x) * 1000.0) / 1000.0,
                        "y": round(Double(topY) * 1000.0) / 1000.0,
                        "w": round(Double(box.size.width) * 1000.0) / 1000.0,
                        "h": round(Double(box.size.height) * 1000.0) / 1000.0
                    ]
                ])
            }
        }
    }
    request.recognitionLevel = .accurate
    try? handler.perform([request])

    results.append([
        "frame": fileURL.lastPathComponent,
        "texts": frameTexts
    ])
}

if let data = try? JSONSerialization.data(withJSONObject: results, options: [.prettyPrinted]),
   let out = String(data: data, encoding: .utf8) {
    print(out)
}
