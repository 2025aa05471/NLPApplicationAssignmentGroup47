// Read independent JSON test cases on stdin and report macOS proofreading diagnostics.
import AppKit
import Foundation

struct TestCase: Decodable {
    let id: String
    let original: String
}

let input = FileHandle.standardInput.readDataToEndOfFile()
let cases = try JSONDecoder().decode([TestCase].self, from: input)
let checker = NSSpellChecker.shared
let language = "en_US"

let report = cases.map { test -> [String: Any] in
    let tag = NSSpellChecker.uniqueSpellDocumentTag()
    defer { checker.closeSpellDocument(withTag: tag) }
    let source = test.original as NSString
    var output: [[String: Any]] = []
    var offset = 0
    while offset < source.length {
        let range = checker.checkSpelling(of: test.original, startingAt: offset,
            language: language, wrap: false, inSpellDocumentWithTag: tag, wordCount: nil)
        if range.location == NSNotFound || range.length == 0 { break }
        let guesses = checker.guesses(forWordRange: range, in: test.original, language: language,
            inSpellDocumentWithTag: tag) ?? []
        output.append(["start_utf16": range.location, "length_utf16": range.length,
                       "flagged": source.substring(with: range), "type": "spelling",
                       "suggestions": Array(guesses.prefix(5))])
        offset = NSMaxRange(range)
    }

    offset = 0
    while offset < source.length {
        var details: NSArray?
        let range = checker.checkGrammar(of: test.original, startingAt: offset,
            language: language, wrap: false, inSpellDocumentWithTag: tag, details: &details)
        if range.location == NSNotFound || range.length == 0 { break }
        let entries = (details as? [[String: Any]] ?? []).map { detail in
            var entry: [String: Any] = [:]
            for (key, value) in detail {
                if let rangeValue = value as? NSValue, key == NSGrammarRange {
                    let detailRange = rangeValue.rangeValue
                    entry[key] = ["location": detailRange.location, "length": detailRange.length]
                } else if JSONSerialization.isValidJSONObject([value]) {
                    entry[key] = value
                }
            }
            return entry
        }
        output.append(["start_utf16": range.location, "length_utf16": range.length,
                       "flagged": source.substring(with: range), "type": "grammar",
                       "details": entries])
        offset = NSMaxRange(range)
    }
    return ["id": test.id, "findings": output]
}

let json = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
FileHandle.standardOutput.write(json)
