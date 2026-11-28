//! Rewrite the origin of media URLs, so STRM files point at a proxy instead of the IPTV backend.
//!
//! Only the origin (scheme, host, port) is replaced; path, query and fragment are carried over
//! untouched, because the path is what the backend and the proxy use to identify the stream.

/// Split a URL into its origin ("scheme://authority") and everything after it.
///
/// The origin ends at the first "/", "?" or "#" after the "://". A URL without "://" has no
/// origin, which is the only thing this module treats as "not a URL".
fn split_origin(url: &str) -> Option<(&str, &str)> {
    let scheme_end = url.find("://")? + 3;
    let end = url[scheme_end..]
        .find(['/', '?', '#'])
        .map(|index| scheme_end + index)
        .unwrap_or(url.len());
    Some((&url[..end], &url[end..]))
}

/// The authority part of an origin: everything after the "://".
fn authority(origin: &str) -> &str {
    match origin.find("://") {
        Some(index) => &origin[index + 3..],
        None => origin,
    }
}

/// Point a URL at the origin of the base URL, keeping its path, query and fragment.
///
/// A URL without a scheme, a base without one, and a base with an empty authority all come back
/// unchanged: a misconfigured proxy must not be able to mangle the library.
pub fn rewrite_media_url(url: &str, base: &str) -> String {
    let Some((base_origin, _)) = split_origin(base) else {
        return url.to_string();
    };
    if authority(base_origin).is_empty() {
        return url.to_string();
    }
    let Some((_, rest)) = split_origin(url) else {
        return url.to_string();
    };
    format!("{}{rest}", base_origin.trim_end_matches('/'))
}

/// Rewrite the URL lines of a live TV entry (an #EXTINF line, then one or more URL lines).
///
/// The #EXTINF line is kept verbatim; anything not starting with "#" is treated as a URL.
pub fn rewrite_live_tv_entry(entry: &str, base: &str) -> String {
    entry
        .split('\n')
        .map(|line| {
            if line.starts_with('#') {
                line.to_string()
            } else {
                rewrite_media_url(line, base)
            }
        })
        .collect::<Vec<_>>()
        .join("\n")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_origin_is_replaced_and_the_path_kept() {
        assert_eq!(
            rewrite_media_url(
                "http://iptv.example:25461/movie/u/p/1.mp4",
                "http://iptv-proxy.br:8080"
            ),
            "http://iptv-proxy.br:8080/movie/u/p/1.mp4"
        );
    }

    #[test]
    fn path_query_and_fragment_survive() {
        assert_eq!(
            rewrite_media_url(
                "http://a.example/series/1.mkv?token=x#t=10",
                "http://b.example"
            ),
            "http://b.example/series/1.mkv?token=x#t=10"
        );
    }

    #[test]
    fn a_base_without_a_path_is_used_as_is() {
        assert_eq!(
            rewrite_media_url("https://a.example:8096/live/1.ts", "http://b.example:8080"),
            "http://b.example:8080/live/1.ts"
        );
    }

    #[test]
    fn a_trailing_slash_on_the_base_is_trimmed() {
        assert_eq!(
            rewrite_media_url("http://a.example/movie/1.mp4", "http://b.example:8080/"),
            "http://b.example:8080/movie/1.mp4"
        );
        assert_eq!(
            rewrite_media_url("http://a.example/", "http://b.example/"),
            "http://b.example/"
        );
    }

    #[test]
    fn a_url_without_a_scheme_is_left_alone() {
        assert_eq!(
            rewrite_media_url("/movie/1.mp4", "http://b.example"),
            "/movie/1.mp4"
        );
        assert_eq!(
            rewrite_media_url("movie/1.mp4", "http://b.example"),
            "movie/1.mp4"
        );
    }

    #[test]
    fn a_base_without_a_scheme_changes_nothing() {
        assert_eq!(
            rewrite_media_url("http://a.example/movie/1.mp4", "b.example:8080"),
            "http://a.example/movie/1.mp4"
        );
    }

    #[test]
    fn a_base_with_an_empty_authority_changes_nothing() {
        assert_eq!(
            rewrite_media_url("http://a.example/movie/1.mp4", "http://"),
            "http://a.example/movie/1.mp4"
        );
        assert_eq!(
            rewrite_media_url("http://a.example/movie/1.mp4", "http:///path"),
            "http://a.example/movie/1.mp4"
        );
    }

    #[test]
    fn a_live_entry_keeps_its_extinf_line() {
        let entry = "#EXTINF:-1 tvg-name=\"News\",News\nhttp://a.example/live/1.ts";
        assert_eq!(
            rewrite_live_tv_entry(entry, "http://b.example:8080"),
            "#EXTINF:-1 tvg-name=\"News\",News\nhttp://b.example:8080/live/1.ts"
        );
    }

    #[test]
    fn a_live_entry_may_carry_several_url_lines() {
        let entry =
            "#EXTINF:-1 tvg-name=\"News\",News\nhttp://a.example/1.ts\nhttp://a.example/2.ts";
        assert_eq!(
            rewrite_live_tv_entry(entry, "http://b.example"),
            "#EXTINF:-1 tvg-name=\"News\",News\nhttp://b.example/1.ts\nhttp://b.example/2.ts"
        );
    }
}
