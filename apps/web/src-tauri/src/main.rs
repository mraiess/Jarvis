#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{
    io::{Read, Write},
    net::{Ipv4Addr, TcpStream},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    time::Duration,
};
use tauri::{
    menu::{CheckMenuItem, Menu, MenuItem, PredefinedMenuItem},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    webview::{DownloadEvent, NewWindowResponse},
    AppHandle, Manager, Url, WebviewUrl, WebviewWindowBuilder, WindowEvent,
};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

fn reveal(app: &AppHandle) {
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.unminimize();
        let _ = win.show();
        let _ = win.set_focus();
    }
}

fn permitted(url: &Url, backend: &Url) -> bool {
    url.username().is_empty()
        && url.password().is_none()
        && (url.origin() == backend.origin()
            || (url.scheme() == "tauri" && url.host_str() == Some("localhost"))
            || (url.scheme() == "http"
                && url.host_str() == Some("tauri.localhost")
                && url.port().is_none()))
}

// Fixed window actions only. Never interpret page text as an argument or URL.
fn auxiliary(app: &AppHandle, backend: &Url, capture: bool) {
    let label = if capture { "capture" } else { "reminders" };
    if let Some(win) = app.get_webview_window(label) {
        if capture {
            let _ = win.set_focus();
        }
        return;
    }
    let origin = backend.origin();
    let mut page = backend.clone();
    page.set_query(Some(if capture {
        "mini=capture"
    } else {
        "mini=inbox"
    }));
    let _ = WebviewWindowBuilder::new(app, label, WebviewUrl::External(page))
        .title(if capture {
            "JARVIS · Quick capture"
        } else {
            "JARVIS · Reminders"
        })
        .inner_size(530., if capture { 235. } else { 200. })
        .always_on_top(true)
        .focused(capture)
        .center()
        .theme(Some(tauri::Theme::Dark))
        .on_navigation(move |url| url.origin() == origin && url.path() == "/")
        .on_new_window(|_, _| NewWindowResponse::Deny)
        .on_download(|_, _| false)
        .on_document_title_changed(|win, title| {
            if title == "JARVIS_OPEN" {
                reveal(win.app_handle());
                if let Some(main) = win.app_handle().get_webview_window("main") {
                    let _ = main.eval("location.hash='inbox'");
                }
            }
            if title == "JARVIS_DISMISS" || title == "JARVIS_OPEN" {
                let _ = win.destroy();
            }
        })
        .build();
}

// Only probe IPv4 loopback. No proxy, redirects, credentials or IPC to the server.
fn ready(port: u16) -> bool {
    fn probe(port: u16) -> std::io::Result<bool> {
        let timeout = Duration::from_secs(1);
        let mut stream = TcpStream::connect_timeout(&(Ipv4Addr::LOCALHOST, port).into(), timeout)?;
        stream.set_read_timeout(Some(timeout))?;
        stream.set_write_timeout(Some(timeout))?;
        write!(
            stream,
            "GET /health/live HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n"
        )?;
        let mut reply = String::new();
        stream.take(4096).read_to_string(&mut reply)?;
        Ok(reply.starts_with("HTTP/1.1 200 ") && reply.ends_with(r#"{"status":"ok"}"#))
    }
    probe(port).unwrap_or(false)
}

// Never let a webview pick the process working directory or a server-provided
// filename for plaintext owner data. The browser keeps its own download UI.
fn export_path(downloads: &Path) -> Option<PathBuf> {
    if !downloads.is_absolute() || !downloads.is_dir() {
        return None;
    }
    let folder = downloads.join("JARVIS");
    let builder = std::fs::DirBuilder::new();
    #[cfg(unix)]
    let builder = {
        use std::os::unix::fs::DirBuilderExt;
        let mut builder = builder;
        builder.mode(0o700);
        builder
    };
    if let Err(e) = builder.create(&folder) {
        if e.kind() != std::io::ErrorKind::AlreadyExists {
            return None;
        }
    }
    let metadata = folder.symlink_metadata().ok()?;
    if !metadata.is_dir() {
        return None;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if metadata.permissions().mode() & 0o077 != 0 {
            return None;
        }
    }
    let id = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .ok()?
        .as_nanos();
    let path = folder.join(format!("jarvis-memory-{id}.json"));
    (!path.try_exists().ok()?).then_some(path)
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| reveal(app)))
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .setup(|app| {
            let port: u16 = std::env::var("JARVIS_PORT")
                .unwrap_or_else(|_| "18743".into())
                .parse()?;
            if port == 0 {
                return Err("JARVIS_PORT must be a valid loopback port".into());
            }
            let backend = Url::parse(&format!("http://127.0.0.1:{port}/"))?;
            let allowed = backend.clone();
            let export = backend.join("api/v1/memory/export")?;
            let downloads = app
                .path()
                .download_dir()
                .ok()
                .or_else(|| app.path().home_dir().ok().map(|p| p.join("Downloads")));
            let alerts = backend.clone();
            let window =
                WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                    .title("JARVIS")
                    .theme(Some(tauri::Theme::Dark))
                    .inner_size(1280., 820.)
                    .min_inner_size(680., 490.)
                    .center()
                    .background_color(tauri::window::Color(16, 19, 22, 255))
                    .on_navigation(move |url| permitted(url, &allowed))
                    .on_document_title_changed(move |window, title| {
                        if title == "JARVIS_ALERT" {
                            auxiliary(window.app_handle(), &alerts, false);
                        }
                    })
                    .on_download(move |view, event| {
                        let success = match event {
                            DownloadEvent::Requested { url, destination } if url == export => {
                                if let Some(path) = downloads.as_deref().and_then(export_path) {
                                    *destination = path;
                                    return true;
                                }
                                false
                            }
                            DownloadEvent::Finished { url, success, .. } if url == export => {
                                success
                            }
                            _ => return false,
                        };
                        let _ = view.eval(if success {
                            "window.dispatchEvent(new Event('jarvis-export-saved'))"
                        } else {
                            "window.dispatchEvent(new Event('jarvis-export-failed'))"
                        });
                        success
                    })
                    .on_new_window(|_, _| NewWindowResponse::Deny)
                    .build()?;
            // Closing quits by default. Hide only on explicit opt-in with a usable tray.
            let keep = Arc::new(AtomicBool::new(false));
            let hide = keep.clone();
            let main = window.clone();
            window.on_window_event(move |e| {
                if let WindowEvent::CloseRequested { api, .. } = e {
                    if hide.load(Ordering::Relaxed) && main.hide().is_ok() {
                        api.prevent_close();
                    } else {
                        main.app_handle().exit(0);
                    }
                }
            });
            let key = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::ALT), Code::KeyJ);
            let shortcut_ok = app
                .global_shortcut()
                .on_shortcut(key, |app, _, e| {
                    if e.state() == ShortcutState::Pressed {
                        reveal(app);
                    }
                })
                .is_ok();
            let capture_backend = backend.clone();
            let keys =
                std::env::var("JARVIS_CAPTURE_KEY").unwrap_or_else(|_| "Ctrl+Alt+Space".into());
            if let Ok(hotkey) = keys.parse::<Shortcut>() {
                let _ = app.global_shortcut().on_shortcut(hotkey, move |app, _, e| {
                    if e.state() == ShortcutState::Pressed {
                        auxiliary(app, &capture_backend, true);
                    }
                });
            }
            let show = MenuItem::with_id(
                app,
                "show",
                if shortcut_ok {
                    "Show JARVIS   Ctrl+Alt+J"
                } else {
                    "Show JARVIS (shortcut unavailable)"
                },
                true,
                None::<&str>,
            )?;
            let quick = MenuItem::with_id(app, "capture", "Quick capture", true, None::<&str>)?;
            let tab = backend.clone();
            let settings = MenuItem::with_id(app, "settings", "Settings", true, None::<&str>)?;
            let background = CheckMenuItem::with_id(
                app,
                "background",
                "Close to tray",
                true,
                false,
                None::<&str>,
            )?;
            let separator = PredefinedMenuItem::separator(app)?;
            let quit = MenuItem::with_id(app, "quit", "Quit desktop app", true, None::<&str>)?;
            let menu = Menu::with_items(
                app,
                &[&show, &quick, &settings, &background, &separator, &quit],
            )?;
            let tray = TrayIconBuilder::new()
                .icon(tauri::image::Image::from_bytes(include_bytes!(
                    "../icons/icon.png"
                ))?)
                .tooltip("JARVIS")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(move |app, e| match e.id.as_ref() {
                    "show" => reveal(app),
                    "capture" => auxiliary(app, &tab, true),
                    "settings" => {
                        reveal(app);
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.eval("location.hash='settings'");
                        }
                    }
                    "background" => {
                        keep.store(background.is_checked().unwrap_or(false), Ordering::Relaxed)
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        reveal(tray.app_handle());
                    }
                })
                .build(app);
            if tray.is_err() {
                eprintln!("Tray unavailable. Closing the window quits JARVIS.");
            }
            std::thread::spawn(move || loop {
                if ready(port) {
                    if window.navigate(backend.clone()).is_err() {
                        std::thread::sleep(Duration::from_secs(2));
                        continue;
                    }
                    break;
                }
                std::thread::sleep(Duration::from_secs(2));
            });
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Cannot start the JARVIS desktop shell");
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exports_require_a_real_download_directory_and_unique_names() {
        assert!(export_path(Path::new(".")).is_none());
        let root = std::env::temp_dir().join(format!("jarvis-test-export-{}", std::process::id()));
        std::fs::create_dir(&root).unwrap();
        assert!(export_path(&root.join("missing")).is_none());
        let first = export_path(&root).unwrap();
        assert!(first.starts_with(root.join("JARVIS")));
        std::fs::write(&first, b"[]").unwrap();
        assert_ne!(first, export_path(&root).unwrap());
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn allow_only_the_configured_origin_and_the_bundled_page() {
        let backend = Url::parse("http://127.0.0.1:18743").unwrap();
        for ok in [
            "http://127.0.0.1:18743/#chat",
            "tauri://localhost/index.html",
            "http://tauri.localhost/",
        ] {
            assert!(permitted(&Url::parse(ok).unwrap(), &backend));
        }
        for blocked in [
            "https://example.com",
            "http://127.0.0.1:18744",
            "http://127.0.0.1.evil.test:18743",
            "file:///tmp/something",
            "http://guest@127.0.0.1:18743",
            "javascript:alert(1)",
        ] {
            assert!(!permitted(&Url::parse(blocked).unwrap(), &backend));
        }
    }
}
