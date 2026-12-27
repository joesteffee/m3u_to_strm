# Ported crate APIs (cheat sheet for runner and app)

Use this instead of rereading the crates. Paths are `PathBuf`, passed as `&PathBuf`; Emby takes
`String` paths; logging goes through a `&Logger` argument (`logger.info("...")`).

```
pub struct Config {
    pub m3u_url: Option<String>,
    pub emby_server_url: Option<String>,
    pub emby_api_key: Option<String>,
    pub movies_dir: String,
    pub series_dir: String,
    pub livetv_dir: String,
    pub tmp_playlist: String,
    pub remove_files: bool,
    pub remove_orphaned: bool,
    pub max_orphan_percent: u64,
    pub interval_seconds: i64,
    pub max_items_per_run: i64,
    pub m3u_cache_hours: i64,
    pub emby_movies_path: Option<String>,
    pub emby_series_path: Option<String>,
    pub emby_livetv_path: Option<String>,
    pub media_url_base: Option<String>,
    pub playlist_read_timeout_seconds: Option<u64>,
    pub include_country_codes: Vec<String>,
    pub filter_country_codes: Vec<String>,
}
pub enum CountryRule {
    Off,
    Include(Vec<String>),
    Exclude(Vec<String>),
}
pub struct Item {
    pub tvg_name: String,
    pub url: String,
}
pub struct Playlist {
    pub movies: Vec<Item>,
    pub series: Vec<Item>,
    pub live_tv: Vec<String>,
    pub extinf_count: usize,
    pub no_tvg_name_count: usize,
    pub filtered_live_count: usize,
}
pub struct Entry {
    pub name: String,
    pub is_dir: bool,
}
pub struct Outcome {
    pub path: PathBuf,
    pub is_new: bool,
    pub url_changed: bool,
}

## config
pub const DEFAULT_MOVIES_DIR: &str = "/usr/src/app/movies";
pub const DEFAULT_SERIES_DIR: &str = "/usr/src/app/series";
pub const DEFAULT_LIVETV_DIR: &str = "/usr/src/app/livetv";
pub const DEFAULT_TMP_PLAYLIST: &str = "/tmp/playlist.m3u";
pub const DEFAULT_M3U_CACHE_HOURS: i64 = 8;
pub const DEFAULT_MAX_ORPHAN_PERCENT: u64 = 5;
pub enum CountryRule
pub fn filtered_by_country(tvg_name: &str, rule: &CountryRule) -> bool
pub struct Named
pub fn config_keys() -> Vec<String>
pub fn env_from_process() -> Vec<Named>
pub struct Config
pub fn default_config() -> Config
pub fn build_in(env: &Vec<Named>) -> Result<Config, String>
pub fn build() -> Result<Config, String>
    pub fn country_rule(&self) -> CountryRule
    pub fn emby_enabled(&self) -> bool
pub fn env_of(pairs: &[(&str, &str)]) -> Vec<Named>
pub fn contains_code(codes: &Vec<String>, code: &str) -> bool
## emby
pub const NETWORK_WORKERS: usize = 4;
pub fn is_connection_failure(error: &str) -> bool
pub struct Emby<'a>
    pub fn new(config: &'a Config, logger: &'a Logger) -> Emby<'a>
    pub fn enabled(&self) -> bool
    pub fn item_id_by_path(&self, container_path: &str) -> Option<String>
    pub fn refresh_item(&self, item_id: &str, update_type: &str) -> bool
    pub fn refresh_library(&self, container_path: &str) -> bool
    pub fn delete_item(&self, item_id: &str) -> bool
    pub fn notify_updated(&self, container_path: &str)
    pub fn batch_refresh(&self, directories: &Vec<String>)
    pub fn notify_all_updated(&self, paths: &Vec<String>)
    pub fn delete_all(&self, paths: &Vec<String>) -> usize
    pub enum Parsed
    pub fn first_item_id(body: &str) -> Option<Parsed>
## fsx
pub struct Entry
pub struct Fs
    pub fn new() -> Fs
    pub fn forget_all(&mut self)
    pub fn read_lossy(&mut self, path: &PathBuf) -> Option<String>
    pub fn directory_reads(&self) -> usize
    pub fn children(&mut self, dir: &PathBuf) -> Option<Children>
    pub fn exists(&mut self, path: &PathBuf) -> bool
    pub fn is_dir(&mut self, path: &PathBuf) -> bool
    pub fn lookup(&mut self, path: &PathBuf) -> Option<Entry>
    pub fn entries(&mut self, dir: &PathBuf) -> Vec<Entry>
    pub fn read_stripped(&mut self, path: &PathBuf) -> Option<String>
    pub fn create_dir_all(&mut self, dir: &PathBuf) -> io::Result<()>
    pub fn write_file(&mut self, path: &PathBuf, contents: &str) -> io::Result<()>
    pub fn remove_file(&mut self, path: &PathBuf) -> io::Result<()>
    pub fn remove_dir_all(&mut self, dir: &PathBuf) -> io::Result<()>
    pub fn is_symlink(&self, path: &PathBuf) -> bool
    pub fn has_strm_under(&mut self, dir: &PathBuf) -> bool
    pub fn walk_strm(&mut self, base: &PathBuf) -> Vec<PathBuf>
## http
pub fn query_string(params: &[(&str, &str)]) -> String
pub fn reason(status: u16) -> &'static str
pub const TIMEOUT_SECONDS: u64 = 10;
pub const PLAYLIST_READ_TIMEOUT_SECONDS: u64 = 3600;
pub const MAX_REDIRECTS: usize = 5;
pub fn error_text(code: u16, url: &str) -> String
pub fn io_text(err: &io::Error) -> String
pub fn get_text(url: &str, timeout_secs: u64) -> Result<String, String>
pub fn fetch_to_file(url: &str, path: &PathBuf, read_timeout: Option<u64>) -> Result<(), String>
## log
pub struct Logger
    pub fn new() -> Logger
    pub fn new_with_tz(tz: Option<TzData>) -> Logger
    pub fn init_from_env(&self)
    pub fn set_level(&self, level: Level) -> Level
    pub fn debug(&self, msg: &str)
    pub fn info(&self, msg: &str)
    pub fn warning(&self, msg: &str)
    pub fn error(&self, msg: &str)
    pub fn start_capture(&self) -> Level
    pub fn clear_capture(&self)
    pub fn lines(&self) -> std::vec::Vec<String>
    pub fn lines_at(&self, level: Level) -> std::vec::Vec<String>
    pub fn end_capture(&self, previous: Level)
## media_url
pub fn rewrite_media_url(url: &str, base: &str) -> String
pub fn rewrite_live_tv_entry(entry: &str, base: &str) -> String
## playlist
pub struct Item
pub struct Playlist
    pub fn is_empty(&self) -> bool
pub fn parse(playlist_text: &str, rule: &CountryRule) -> Playlist
pub fn movie_target(tvg_name: &str) -> String
pub fn series_target(tvg_name: &str) -> (String, String)
## policy
pub const MAX_BACKOFF_SECONDS: u64 = 24 * 3600;
pub const ORPHANS_ALWAYS_ALLOWED: usize = 50;
pub fn next_wait(interval: u64, failures: u32) -> u64
    ensures { (interval ≤ result) × (result ≤ max interval 86400) }
{
pub fn too_many_orphans(orphans: usize, total: usize, max_percent: u64) -> bool
    ensures { ((50 < orphans) × (total * max_percent < orphans * 100)) → result ≡ true }
{
## strm
pub struct Outcome
pub fn write(
    fs: &mut Fs,
    logger: &Logger,
    directory: &PathBuf,
    filename: &str,
    url: &str,
    content_id: Option<&str>,
) -> Result<Outcome, String>
## naming
pub fn safe_filename(name: &str) -> String
pub fn parse_movie_name(tvg_name: &str) -> String
pub fn strip_season_episode_tail(name: &str) -> String
pub fn parse_series_name(tvg_name: &str) -> String
pub fn extract_season_episode(tvg_name: &str) -> (String, String)
pub fn extract_content_id(url: &str) -> Option<String>
pub fn extract_country_code(tvg_name: &str) -> Option<&str>
```

Available in this std (Rust dialect): `BTreeSet`, `HashMap`, `HashSet`, `format!`, `println!`,
`eprintln!`, `matches!`. For exact import lines and test style copy the top of
`rattle/strm/src/lib.rt`; for a binary copy `/tmp/iptvsrc/app/BUILD.bazel` (`rattle_binary`).
