//! Skip playlist titles that already exist in the Emby library as real media.
//!
//! `EMBY_NATIVE_PATHS` names the Emby folders that hold native media, outside the VOD
//! tree this converter writes STRM stubs into. When it is set, every pass bulk-scans
//! the Emby movie and series libraries once and then:
//!
//! - does not write a STRM stub for a title Emby already has natively, and
//! - removes the STRM stub (and the Emby library entry left over from it) for a title
//!   that was a stub before the native file arrived.
//!
//! Titles are matched by normalised name, with the release year when both sides have
//! one: stub folders always carry ` (YYYY)`, while Emby keeps the year in
//! `ProductionYear` and often leaves `Name` without it. A missing year on either side
//! matches any year — skipping one duplicate is cheaper than writing a second copy.

use std::collections::{BTreeMap, BTreeSet};

use crate::config::Config;
use crate::emby::{Emby, LibraryItem};
use crate::log;
use crate::naming;

/// Which Emby library a playlist category is compared against.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Library {
    Movies,
    Series,
}

impl Library {
    /// Singular noun used in per-item log lines.
    pub fn label(self) -> &'static str {
        match self {
            Library::Movies => "movie",
            Library::Series => "series",
        }
    }

    /// Plural noun used in scan summaries.
    pub fn plural(self) -> &'static str {
        match self {
            Library::Movies => "movies",
            Library::Series => "series",
        }
    }
}

/// Native titles (normalised name -> years seen) and the converter's own stub items,
/// per library.
pub struct Dedup {
    native: BTreeMap<Library, BTreeMap<String, BTreeSet<Option<i64>>>>,
    stubs: BTreeMap<Library, BTreeMap<String, Vec<String>>>,
}

impl Dedup {
    /// Scan the Emby movie and series libraries. `None` when dedup is off or the scan
    /// failed — writing STRMs must never depend on Emby being reachable.
    pub fn load(config: &Config, emby: &Emby) -> Option<Dedup> {
        if !config.dedup_enabled() {
            return None;
        }
        let mut dedup = Dedup {
            native: BTreeMap::new(),
            stubs: BTreeMap::new(),
        };
        let mut scanned = 0usize;
        for (library, item_type) in [(Library::Movies, "Movie"), (Library::Series, "Series")] {
            match emby.library_items(item_type) {
                Some(items) => {
                    scanned += 1;
                    dedup.index(library, &items, &config.emby_native_paths);
                }
                None => log::warning(format!(
                    "⚠️ Emby {} library scan failed; {} will not be deduplicated this pass",
                    library.label(),
                    library.plural()
                )),
            }
        }
        if scanned == 0 {
            log::warning("⚠️ Emby library scan failed; writing STRM files without deduplication");
            return None;
        }
        Some(dedup)
    }

    fn index(&mut self, library: Library, items: &[LibraryItem], native_paths: &[String]) {
        let mut native = 0usize;
        let mut stubs = 0usize;
        for item in items {
            if is_native_path(&item.path, native_paths) {
                let key = norm_title(&item.name);
                if key.is_empty() {
                    continue;
                }
                native += 1;
                self.native
                    .entry(library)
                    .or_default()
                    .entry(key)
                    .or_default()
                    .insert(item.year);
            } else {
                let Some(folder) = stub_folder(library, &item.path) else {
                    continue;
                };
                let key = norm_title(&folder);
                if key.is_empty() {
                    continue;
                }
                stubs += 1;
                self.stubs
                    .entry(library)
                    .or_default()
                    .entry(key)
                    .or_default()
                    .push(item.id.clone());
            }
        }
        log::info(format!(
            "Emby {} library scan: {native} native item(s), {stubs} STRM stub item(s)",
            library.label()
        ));
    }

    /// Whether Emby already holds this title as native media.
    pub fn matches(&self, library: Library, folder_name: &str) -> bool {
        let key = norm_title(folder_name);
        if key.is_empty() {
            return false;
        }
        let Some(years) = self
            .native
            .get(&library)
            .and_then(|titles| titles.get(&key))
        else {
            return false;
        };
        let (_, year) = naming::split_title_year(folder_name);
        years.iter().any(|known| match (known, year) {
            (Some(known), Some(year)) => *known == year,
            _ => true,
        })
    }

    /// Emby ids of the converter's stub items for a title, consuming them so repeated
    /// playlist entries for the same title only ask Emby to delete once.
    pub fn take_stub_ids(&mut self, library: Library, folder_name: &str) -> Vec<String> {
        let key = norm_title(folder_name);
        self.stubs
            .get_mut(&library)
            .and_then(|titles| titles.remove(&key))
            .unwrap_or_default()
    }
}

/// The match key: lower-cased, single-spaced, without leading dashes and without a
/// trailing release year (`(1999)` or bare `1999` — Emby and stub folders disagree on
/// whether the year is part of the name).
fn norm_title(name: &str) -> String {
    let mut tokens: Vec<String> = name
        .split_whitespace()
        .map(|token| token.to_lowercase())
        .collect();
    if let Some(first) = tokens.first_mut() {
        let trimmed = first.trim_start_matches('-').to_string();
        *first = trimmed;
        if first.is_empty() {
            tokens.remove(0);
        }
    }
    // A trailing year token is not part of the title — unless dropping it would leave
    // nothing (a movie called "2012").
    while tokens.len() > 1 && is_year_token(tokens.last().expect("non-empty")) {
        tokens.pop();
    }
    tokens.join(" ")
}

fn is_year_token(token: &str) -> bool {
    let digits = token
        .strip_prefix('(')
        .and_then(|rest| rest.strip_suffix(')'))
        .unwrap_or(token);
    digits.len() == 4 && digits.chars().all(|c| c.is_ascii_digit())
}

/// Boundary-safe prefix: `/media/Movies` covers `/media/Movies/...` but not `/media/Movies2`.
fn is_native_path(path: &str, native_paths: &[String]) -> bool {
    native_paths.iter().any(|prefix| {
        let prefix = prefix.trim_end_matches('/');
        !prefix.is_empty()
            && (path == prefix
                || path
                    .strip_prefix(prefix)
                    .is_some_and(|rest| rest.starts_with('/')))
    })
}

/// The title folder an Emby item's path lives in: for a movie stub
/// (`<VOD>/Movie_VOD/<title>/<file>.strm`) that is the parent folder; a series stub's
/// item path *is* the series folder.
fn stub_folder(library: Library, path: &str) -> Option<String> {
    let path = path.trim_end_matches('/');
    let component = match library {
        Library::Movies => path.rsplit_once('/')?.0,
        Library::Series => path,
    };
    component
        .rsplit('/')
        .next()
        .filter(|name| !name.is_empty())
        .map(str::to_string)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn native(id: &str, name: &str, year: Option<i64>) -> LibraryItem {
        LibraryItem {
            id: id.into(),
            name: name.into(),
            path: format!("/media/Movies/{name}/file.mkv"),
            year,
        }
    }

    fn stub(id: &str, folder: &str) -> LibraryItem {
        LibraryItem {
            id: id.into(),
            name: folder.into(),
            path: format!("/config/VOD/Movie_VOD/{folder}/file.strm"),
            year: None,
        }
    }

    fn dedup_with(pairs: &[(Library, &[LibraryItem])]) -> Dedup {
        let native_paths = vec!["/media/Movies".to_string(), "/media/TV Shows".to_string()];
        let mut dedup = Dedup {
            native: BTreeMap::new(),
            stubs: BTreeMap::new(),
        };
        for (library, items) in pairs {
            dedup.index(*library, items, &native_paths);
        }
        dedup
    }

    #[test]
    fn normalised_titles_ignore_case_spacing_dashes_and_years() {
        assert_eq!(norm_title("The Matrix (1999)"), "the matrix");
        assert_eq!(norm_title("the  matrix"), "the matrix");
        assert_eq!(norm_title("The Matrix 1999"), "the matrix");
        assert_eq!(norm_title("-Cherries Wild (2021)"), "cherries wild");
        assert_eq!(norm_title("2012"), "2012");
        assert_eq!(norm_title("The 100 (2014)"), "the 100");
    }

    #[test]
    fn native_paths_match_on_folder_boundaries() {
        let paths = vec!["/media/Movies".to_string(), "/media/TV Shows/".to_string()];
        assert!(is_native_path(
            "/media/Movies/The Matrix (1999)/m.mkv",
            &paths
        ));
        assert!(!is_native_path("/media/Movies2/x.mkv", &paths));
        assert!(!is_native_path(
            "/config/VOD/Movie_VOD/The Matrix (1999)/m.strm",
            &paths
        ));
        assert!(is_native_path("/media/TV Shows/Severance", &paths));
    }

    #[test]
    fn stub_folders_are_read_from_the_path_shape() {
        assert_eq!(
            stub_folder(
                Library::Movies,
                "/config/VOD/Movie_VOD/The Matrix (1999)/The Matrix (1999).strm"
            )
            .as_deref(),
            Some("The Matrix (1999)")
        );
        assert_eq!(
            stub_folder(Library::Series, "/config/VOD/TV_VOD/Severance").as_deref(),
            Some("Severance")
        );
    }

    #[test]
    fn titles_match_on_name_and_year() {
        let mut dedup = dedup_with(&[(
            Library::Movies,
            &[
                native("n1", "The Matrix", Some(1999)),
                native("n2", "Dune", Some(1984)),
                stub("s1", "The Matrix (1999)"),
            ],
        )]);
        // Playlist folder with a year matches only that year.
        assert!(dedup.matches(Library::Movies, "The Matrix (1999)"));
        assert!(!dedup.matches(Library::Movies, "The Matrix (2021)"));
        assert!(!dedup.matches(Library::Movies, "Dune (2021)"));
        assert!(dedup.matches(Library::Movies, "Dune (1984)"));
        // A folder without a year matches any native year.
        assert!(dedup.matches(Library::Movies, "The Matrix"));
        // Stub ids are handed out once.
        assert_eq!(
            dedup.take_stub_ids(Library::Movies, "The Matrix (1999)"),
            vec!["s1".to_string()]
        );
        assert!(dedup
            .take_stub_ids(Library::Movies, "The Matrix (1999)")
            .is_empty());
    }
}
