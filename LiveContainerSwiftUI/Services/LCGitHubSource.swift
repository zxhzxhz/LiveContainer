//
//  LCGitHubSource.swift
//  LiveContainerSwiftUI
//

import Foundation
import CryptoKit
import Security

/// Keep the credential separate from source URLs, caches and shared preferences.
enum LCGitHubToken {
    private static var query: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: (Bundle.main.bundleIdentifier ?? "LiveContainer") + ".GitHubSources",
         kSecAttrAccount as String: "api.github.com"]
    }

    static func read() throws -> String {
        var lookup = query
        lookup[kSecReturnData as String] = true
        lookup[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        let status = SecItemCopyMatching(lookup as CFDictionary, &result)
        if status == errSecItemNotFound { return "" }
        guard status == errSecSuccess, let data = result as? Data,
              let token = String(data: data, encoding: .utf8) else {
            throw NSError(domain: NSOSStatusErrorDomain, code: Int(status == errSecSuccess ? errSecDecode : status))
        }
        return token
    }

    static func save(_ value: String) throws {
        let token = value.trimmingCharacters(in: .whitespacesAndNewlines)
        var status: OSStatus
        if token.isEmpty {
            status = SecItemDelete(query as CFDictionary)
            if status == errSecItemNotFound { return }
        } else {
            let attributes: [String: Any] = [kSecValueData as String: Data(token.utf8),
                                             kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlockedThisDeviceOnly]
            status = SecItemUpdate(query as CFDictionary, attributes as CFDictionary)
            if status == errSecItemNotFound {
                let item = query.merging(attributes) { _, new in new }
                status = SecItemAdd(item as CFDictionary, nil)
            }
        }
        guard status == errSecSuccess else {
            throw NSError(domain: NSOSStatusErrorDomain, code: Int(status))
        }
    }
}

/// Converts the latest stable GitHub release into the JSON consumed by AltStoreSourceLoader.
/// These source identifiers describe release assets, not the bundle identifiers inside their IPAs.
enum LCGitHubSource {
    static func repositoryURL(from rawValue: String) -> URL? {
        let value = rawValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty else { return nil }

        let candidate: String
        if value.contains("://") {
            candidate = value
        } else if value.lowercased().hasPrefix("github.com/") || value.lowercased().hasPrefix("api.github.com/") {
            candidate = "https://" + value
        } else {
            // A bare repository has exactly two components; file paths and other hosts stay JSON URLs.
            let components = value.split(separator: "/", omittingEmptySubsequences: false)
            guard components.count == 2,
                  validOwner(String(components[0])), validRepository(String(components[1])) else { return nil }
            candidate = "https://github.com/" + value
        }

        guard let components = URLComponents(string: candidate),
              let scheme = components.scheme?.lowercased(), ["https", "http"].contains(scheme),
              let host = components.host?.lowercased(),
              components.user == nil, components.password == nil,
              components.port == nil || (scheme == "https" && components.port == 443) || (scheme == "http" && components.port == 80) else { return nil }

        // Keep interior empty components so malformed paths never become valid by collapsing slashes.
        var path = components.path.split(separator: "/", omittingEmptySubsequences: false).map(String.init)
        if path.first == "" { path.removeFirst() }
        if path.last == "" { path.removeLast() }
        let owner: String
        var repository: String
        switch host {
        case "github.com", "githubrelease.lc":
            guard path.count >= 2 else { return nil }
            if host == "githubrelease.lc" {
                guard path.count == 2 else { return nil }
            } else {
                let suffix = Array(path.dropFirst(2))
                guard suffix.isEmpty || suffix == ["releases"] || suffix == ["releases", "latest"] ||
                        (suffix.count >= 3 && suffix[0] == "releases" && suffix[1] == "tag" && !suffix.dropFirst(2).contains("")) else { return nil }
            }
            owner = path[0]
            repository = path[1]
        case "api.github.com":
            guard path.count == 5, path[0] == "repos", path[3] == "releases", path[4] == "latest" else { return nil }
            owner = path[1]
            repository = path[2]
        default:
            return nil
        }
        if repository.lowercased().hasSuffix(".git") { repository.removeLast(4) }
        guard validOwner(owner), validRepository(repository) else { return nil }
        return URL(string: "https://github.com/\(owner.lowercased())/\(repository.lowercased())")
    }

    static func releaseRequest(for repositoryURL: URL, token: String, ignoreCache: Bool) throws -> URLRequest {
        guard let repositoryURL = Self.repositoryURL(from: repositoryURL.absoluteString) else {
            throw SourceError.invalidRepository
        }
        let path = repositoryURL.path.split(separator: "/").map(String.init)
        let owner = path[0]
        let repository = path[1]
        // Construct the API URL ourselves. User input and asset download URLs never receive the token.
        let apiURL = URL(string: "https://api.github.com/repos/\(owner)/\(repository)/releases/latest")!
        var request = URLRequest(url: apiURL)
        request.timeoutInterval = 30
        request.cachePolicy = ignoreCache ? .reloadIgnoringLocalCacheData : .useProtocolCachePolicy
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        request.setValue("LiveContainer-GitHubSource/1.0", forHTTPHeaderField: "User-Agent")
        request.setValue("2022-11-28", forHTTPHeaderField: "X-GitHub-Api-Version")
        let token = token.trimmingCharacters(in: .whitespacesAndNewlines)
        if !token.isEmpty {
            request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        return request
    }

    static func load(from repositoryURL: URL, ignoreCache: Bool) async throws -> Data {
        let request = try releaseRequest(for: repositoryURL, token: LCGitHubToken.read(), ignoreCache: ignoreCache)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.httpShouldSetCookies = false
        let session = URLSession(configuration: configuration, delegate: APIRedirectDelegate(), delegateQueue: nil)
        defer { session.finishTasksAndInvalidate() }
        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: request)
        } catch {
            if error is CancellationError || (error as? URLError)?.code == .cancelled { throw error }
            throw SourceError.network(error.localizedDescription)
        }
        guard let httpResponse = response as? HTTPURLResponse else { throw SourceError.malformed }
        guard (200...299).contains(httpResponse.statusCode) else {
            // Never retry anonymously after an authenticated request fails.
            throw SourceError.http(httpResponse.statusCode)
        }
        return try sourceData(from: data, repositoryURL: repositoryURL)
    }

    static func sourceData(from data: Data, repositoryURL: URL) throws -> Data {
        guard let repositoryURL = Self.repositoryURL(from: repositoryURL.absoluteString) else {
            throw SourceError.invalidRepository
        }
        let path = repositoryURL.path.split(separator: "/").map(String.init)
        let owner = path[0], repository = path[1]
        let release: Release
        do {
            release = try JSONDecoder().decode(Release.self, from: data)
        } catch {
            throw SourceError.malformed
        }
        guard !release.draft, !release.prerelease,
              !release.tag_name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw SourceError.malformed
        }
        let assets = release.assets.filter {
            let name = $0.name.lowercased()
            return name.hasSuffix(".ipa") || name.hasSuffix(".tipa")
        }
        guard !assets.isEmpty else { throw SourceError.noAssets(release.tag_name) }
        return try sourceData(release: release, assets: assets, owner: owner, repository: repository, repositoryURL: repositoryURL)
    }

    private static func validOwner(_ value: String) -> Bool {
        value.range(of: #"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$"#, options: .regularExpression) != nil
    }

    private static func validRepository(_ value: String) -> Bool {
        value != "." && value != ".." &&
            value.range(of: #"^[A-Za-z0-9._-]{1,100}$"#, options: .regularExpression) != nil
    }

    private static func sourceData(release: Release, assets: [Asset], owner: String, repository: String, repositoryURL: URL) throws -> Data {
        let repositoryIdentity = "\(owner)/\(repository)".lowercased()
        let identities = assets.map { assetIdentity(filename: $0.name, tag: release.tag_name) }
        let identityCounts = Dictionary(grouping: identities, by: { $0 }).mapValues(\.count)
        let iconURL = release.author?.avatar_url ?? "https://github.githubassets.com/images/modules/logos_page/GitHub-Mark.png"
        let notes = release.body ?? ""
        var apps: [[String: Any]] = []
        for (index, asset) in assets.enumerated() {
            guard let downloadURL = URL(string: asset.browser_download_url),
                  downloadURL.scheme?.lowercased() == "https", downloadURL.host != nil,
                  downloadURL.user == nil, downloadURL.password == nil else { throw SourceError.malformed }
            var identity = identities[index]
            if identityCounts[identity, default: 0] > 1 {
                // Ambiguous normalized names stay separate and independent of API ordering.
                // Without inspecting the IPA, no cross-release match is certain in this rare case.
                identity += "\n" + asset.name
            }
            let bundleIdentifier = "lc.githubrelease.app.\(slug(identities[index])).\(digest(repositoryIdentity + "\n" + identity))"
            var version: [String: Any] = [
                "version": release.tag_name,
                "buildNumber": String(asset.id),
                "downloadURL": downloadURL.absoluteString,
                "size": asset.size,
                "localizedDescription": notes
            ]
            if let date = release.published_at { version["date"] = date }
            var app: [String: Any] = [
                "name": asset.name,
                "bundleIdentifier": bundleIdentifier,
                "developerName": owner,
                "localizedDescription": notes,
                "iconURL": iconURL,
                "tintColor": "24292e",
                "screenshotURLs": [String](),
                "beta": false,
                "versions": [version],
                "version": release.tag_name,
                "versionDescription": notes,
                "downloadURL": downloadURL.absoluteString,
                "size": asset.size
            ]
            if let date = release.published_at { app["versionDate"] = date }
            apps.append(app)
        }
        let source: [String: Any] = [
            "name": "\(owner)/\(repository) GitHub Release",
            "identifier": "lc.githubrelease.\(slug(owner)).\(slug(repository)).\(digest(repositoryIdentity))",
            "description": notes,
            "iconURL": iconURL,
            "tintColor": "24292e",
            "website": repositoryURL.absoluteString,
            "apps": apps,
            "news": [String]()
        ]
        return try JSONSerialization.data(withJSONObject: source, options: [.sortedKeys])
    }

    private static func assetIdentity(filename: String, tag: String) -> String {
        let filename = filename.lowercased()
        let file = filename as NSString
        let fileExtension = file.pathExtension
        var stem = file.deletingPathExtension
        let versionTag = tag.lowercased()
        // Strip complete dotted versions first: tag "1.0" must not partially strip "1.0.1".
        // Known prerelease suffixes are versions; architecture/channel labels stay part of identity.
        stem = removingVersionMatches(
            #"(?:v[0-9]+(?:[._-][0-9]+)*|[0-9]+(?:[._][0-9]+)+)(?:[-+](?:alpha|beta|rc|pre|preview|dev|nightly|build)[._-]?[0-9]*)?(?:\+[a-z0-9]+(?:[.-][a-z0-9]+)*)?"#,
            from: stem
        )
        // Remove exact numeric tags as well (for example v123 or 2025-01-02). Textual tags
        // such as "app" or "stable" never erase filename text. Boundaries preserve app2/arm64.
        if versionTag.range(of: #"^v?[0-9]+(?:[._-][0-9]+)*(?:[-+](?:alpha|beta|rc|pre|preview|dev|nightly|build)[._-]?[0-9]*)?$"#, options: .regularExpression) != nil {
            var candidates = [versionTag]
            if versionTag.hasPrefix("v") { candidates.append(String(versionTag.dropFirst())) }
            for candidate in candidates {
                stem = removingVersionMatches(NSRegularExpression.escapedPattern(for: candidate), from: stem)
            }
        }
        return (stem.isEmpty ? "asset" : stem) + "." + fileExtension
    }

    private static func removingVersionMatches(_ versionPattern: String, from value: String) -> String {
        let pattern = #"(^|[ ._\-(\[])((?:"# + versionPattern + #"))(?=$|[ ._\-)\]])"#
        guard let regex = try? NSRegularExpression(pattern: pattern) else { return value }
        let separators = CharacterSet(charactersIn: " ._-()[]")
        var result = value
        let matches = regex.matches(in: value, range: NSRange(value.startIndex..., in: value))
        for match in matches.reversed() {
            guard let range = Range(match.range(at: 2), in: result) else { continue }
            let prefix = String(result[..<range.lowerBound])
            let suffix = String(result[range.upperBound...])
            var left = prefix
            var right = suffix
            while let character = left.unicodeScalars.last, separators.contains(character) { left.removeLast() }
            while let character = right.unicodeScalars.first, separators.contains(character) { right.removeFirst() }
            if left.isEmpty {
                result = right
            } else if right.isEmpty {
                result = left
            } else {
                // Consume separators on both sides of the removed version so that
                // App-1.0-arm64, App-2.0-arm64 and App-arm64 all share an identity.
                let separator = prefix.last.map(String.init) ?? "-"
                result = left + ([".", "_", "-"].contains(separator) ? separator : "-") + right
            }
        }
        return result.trimmingCharacters(in: separators)
    }

    private static func slug(_ value: String) -> String {
        let value = value.lowercased().replacingOccurrences(of: #"[^a-z0-9]+"#, with: "-", options: .regularExpression)
            .trimmingCharacters(in: CharacterSet(charactersIn: "-"))
        return String((value.isEmpty ? "asset" : value).prefix(40))
    }

    private static func digest(_ value: String) -> String {
        SHA256.hash(data: Data(value.utf8)).prefix(16).map { String(format: "%02x", $0) }.joined()
    }

    private struct Release: Decodable {
        let tag_name: String
        let published_at: String?
        let body: String?
        let draft: Bool
        let prerelease: Bool
        let author: Author?
        let assets: [Asset]
    }

    private struct Author: Decodable {
        let avatar_url: String?
    }

    private struct Asset: Decodable {
        let id: Int64
        let name: String
        let size: Int64
        let browser_download_url: String
    }

    private enum SourceError: LocalizedError {
        case invalidRepository
        case malformed
        case noAssets(String)
        case network(String)
        case http(Int)

        var errorDescription: String? {
            switch self {
            case .invalidRepository:
                return "lc.sources.github.error.invalidRepository".loc
            case .malformed:
                return "lc.sources.github.error.malformed".loc
            case .noAssets(let tag):
                return "lc.sources.github.error.noAssets %@".localizeWithFormat(tag)
            case .network(let detail):
                return "lc.sources.github.error.network %@".localizeWithFormat(detail)
            case .http(401):
                return "lc.sources.github.error.authentication".loc
            case .http(403):
                return "lc.sources.github.error.forbidden".loc
            case .http(404):
                return "lc.sources.github.error.notFound".loc
            case .http(429):
                return "lc.sources.github.error.rateLimited".loc
            case .http(let status):
                return "lc.sources.github.error.http %@".localizeWithFormat(String(status))
            }
        }
    }

    private final class APIRedirectDelegate: NSObject, URLSessionTaskDelegate {
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                        newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
            // Even a server redirect must never carry the API token to another domain or HTTP.
            guard let url = request.url, url.scheme?.lowercased() == "https", url.host?.lowercased() == "api.github.com",
                  url.port == nil || url.port == 443, url.user == nil, url.password == nil else {
                completionHandler(nil)
                return
            }
            completionHandler(request)
        }
    }
}
