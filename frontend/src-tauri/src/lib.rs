use std::io::{Read, Write};
use std::net::{Ipv4Addr, SocketAddrV4, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;

use tauri::{Manager, RunEvent};

const SIDECAR: &str = "ai-researcher-api";
const PORT: u16 = 8787;

struct SidecarProcess(Mutex<Option<Child>>);

fn service_is_up() -> bool {
    let address = SocketAddrV4::new(Ipv4Addr::LOCALHOST, PORT);
    let Ok(mut stream) = TcpStream::connect_timeout(&address.into(), Duration::from_millis(350))
    else {
        return false;
    };
    let _ = stream.set_read_timeout(Some(Duration::from_millis(800)));
    let request =
        b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n";
    if stream.write_all(request).is_err() {
        return false;
    }
    let mut response = String::new();
    if stream.read_to_string(&mut response).is_err() {
        return false;
    }
    response.contains("\"status\":\"ok\"") && response.contains("\"localMode\":true")
}

fn sidecar_executable(app: &tauri::AppHandle) -> Option<PathBuf> {
    let executable = if cfg!(windows) {
        format!("{SIDECAR}.exe")
    } else {
        SIDECAR.to_string()
    };

    let mut candidates = Vec::new();
    if let Ok(resources) = app.path().resource_dir() {
        candidates.push(resources.join("sidecar").join(&executable));
    }
    // `tauri dev` runs from target/debug; the packaged folder lives in the source tree.
    #[cfg(debug_assertions)]
    candidates.push(
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("sidecar")
            .join(&executable),
    );

    candidates.into_iter().find(|path| path.is_file())
}

fn start_sidecar(app: &tauri::AppHandle) {
    if service_is_up() {
        // A developer backend from `npm run dev:backend` is already listening.
        return;
    }

    let Some(executable) = sidecar_executable(app) else {
        eprintln!("desktop sidecar unavailable; expecting a local API on {PORT}");
        return;
    };

    let data_dir = match app.path().app_data_dir() {
        Ok(path) => path,
        Err(error) => {
            eprintln!("could not resolve the app data directory: {error}");
            return;
        }
    };
    if let Err(error) = std::fs::create_dir_all(&data_dir) {
        eprintln!("could not create the app data directory: {error}");
        return;
    }

    let mut command = Command::new(&executable);
    command
        .env("LOCAL_MODE", "true")
        .env("ENVIRONMENT", "production")
        .env("HOST", "127.0.0.1")
        .env("PORT", PORT.to_string())
        .env("DATA_DIR", data_dir.to_string_lossy().to_string())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    if let Some(parent) = executable.parent() {
        command.current_dir(parent);
    }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }

    match command.spawn() {
        Ok(child) => {
            app.manage(SidecarProcess(Mutex::new(Some(child))));
            println!("started bundled research service on 127.0.0.1:{PORT}");
        }
        Err(error) => {
            eprintln!("could not start the bundled research service: {error}");
        }
    }
}

fn stop_sidecar(app: &tauri::AppHandle) {
    if let Some(state) = app.try_state::<SidecarProcess>() {
        if let Ok(mut guard) = state.0.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let mut context = tauri::generate_context!();
    // Lets portable builds and tests keep app data outside the user profile.
    if let Ok(data_dir) = std::env::var("AI_RESEARCHER_DATA_DIR") {
        context.config_mut().app.app_directories_override =
            Some(tauri::utils::config::AppDirectoriesOverride::Root(data_dir.into()));
    }

    let app = tauri::Builder::default()
        .setup(|app| {
            start_sidecar(app.handle());

            #[cfg(debug_assertions)]
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.show();
            }

            // The release window starts hidden so the first paint does not race
            // the sidecar. Show it as soon as the local API answers.
            #[cfg(not(debug_assertions))]
            {
                let handle = app.handle().clone();
                std::thread::spawn(move || {
                    let attempts = 60;
                    for _ in 0..attempts {
                        if service_is_up() {
                            break;
                        }
                        std::thread::sleep(Duration::from_millis(250));
                    }
                    if let Some(window) = handle.get_webview_window("main") {
                        let _ = window.show();
                    }
                });
            }

            Ok(())
        })
        .build(context)
        .expect("error while building the AI Researcher desktop application");

    app.run(|handle, event| {
        if matches!(event, RunEvent::ExitRequested { .. } | RunEvent::Exit) {
            stop_sidecar(handle);
        }
    });
}
