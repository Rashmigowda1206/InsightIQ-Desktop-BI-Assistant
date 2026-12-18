use std::net::TcpListener;
use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::Mutex;
use tauri::{AppHandle, Manager, RunEvent, State};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

struct BackendState {
    port: Mutex<u16>,
    child: Mutex<Option<Child>>,
    data_dir: PathBuf,
}

impl Drop for BackendState {
    fn drop(&mut self) {
        if let Ok(mut guard) = self.child.lock() {
            if let Some(mut proc) = guard.take() {
                let _ = proc.kill();
                let _ = proc.wait();
            }
        }
    }
}

fn find_available_port() -> u16 {
    if let Ok(listener) = TcpListener::bind("127.0.0.1:8765") {
        drop(listener);
        return 8765;
    }
    if let Ok(listener) = TcpListener::bind("127.0.0.1:0") {
        if let Ok(addr) = listener.local_addr() {
            return addr.port();
        }
    }
    8765
}

fn resolve_data_dir(app: &AppHandle) -> PathBuf {
    if let Ok(env_dir) = std::env::var("INSIGHTIQ_DATA_DIR") {
        let trimmed = env_dir.trim();
        if !trimmed.is_empty() {
            let p = PathBuf::from(trimmed);
            let _ = std::fs::create_dir_all(&p);
            return p;
        }
    }
    if let Ok(dir) = app.path().app_local_data_dir() {
        let _ = std::fs::create_dir_all(&dir);
        return dir;
    }
    let fallback = std::env::temp_dir().join("InsightIQ");
    let _ = std::fs::create_dir_all(&fallback);
    fallback
}

fn spawn_backend_process(app: &AppHandle, port: u16, data_dir: &PathBuf) -> Option<Child> {
    let exe_dir = std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()));

    let port_str = port.to_string();
    let data_str = data_dir.to_string_lossy().to_string();

    // 1. Prefer bundled standalone CPython runtime inside Tauri resources (backend/python/python.exe + backend/main.py)
    let mut backend_roots: Vec<PathBuf> = Vec::new();
    if let Ok(res_dir) = app.path().resource_dir() {
        backend_roots.push(res_dir.join("backend"));
    }
    if let Some(ref dir) = exe_dir {
        backend_roots.push(dir.join("backend"));
    }
    if let Ok(cwd) = std::env::current_dir() {
        backend_roots.push(cwd.join("resources").join("backend"));
        backend_roots.push(cwd.join("src-tauri").join("resources").join("backend"));
    }

    for broot in backend_roots {
        let py = broot.join("python").join("python.exe");
        let main_py = broot.join("main.py");
        if py.exists() && main_py.exists() {
            let mut cmd = Command::new(&py);
            cmd.arg(&main_py)
                .args(["--host", "127.0.0.1", "--port", &port_str, "--data-dir", &data_str])
                .current_dir(&broot)
                .env_remove("PYTHONPATH")
                .env_remove("VIRTUAL_ENV")
                .env_remove("PYTHONHOME")
                .env("PYTHONNOUSERSITE", "1")
                .env("PYTHONDONTWRITEBYTECODE", "1");
            #[cfg(target_os = "windows")]
            cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW
            if let Ok(child) = cmd.spawn() {
                return Some(child);
            }
        }
    }

    // 2. Standalone frozen executable fallback if present
    let mut candidate_bins: Vec<PathBuf> = Vec::new();
    if let Ok(res_dir) = app.path().resource_dir() {
        candidate_bins.push(res_dir.join("backend").join("insightiq-backend.exe"));
        candidate_bins.push(res_dir.join("backend").join("insightiq-backend"));
    }
    if let Some(ref dir) = exe_dir {
        candidate_bins.push(dir.join("backend").join("insightiq-backend.exe"));
        candidate_bins.push(dir.join("backend").join("insightiq-backend"));
        candidate_bins.push(dir.join("insightiq-backend.exe"));
        candidate_bins.push(dir.join("insightiq-backend"));
        candidate_bins.push(dir.join("binaries").join("insightiq-backend-x86_64-pc-windows-gnu.exe"));
        candidate_bins.push(dir.join("binaries").join("insightiq-backend-x86_64-pc-windows-msvc.exe"));
    }

    for bin in candidate_bins {
        if bin.exists() {
            let mut cmd = Command::new(&bin);
            cmd.args(["--host", "127.0.0.1", "--port", &port_str, "--data-dir", &data_str]);
            #[cfg(target_os = "windows")]
            cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW
            if let Ok(child) = cmd.spawn() {
                return Some(child);
            }
        }
    }

    // 3. Development fallback: backend/.venv/Scripts/python.exe backend/main.py
    let dev_roots = [
        std::env::current_dir().ok(),
        std::env::current_dir().ok().and_then(|d| d.parent().map(|p| p.to_path_buf())),
    ];
    for root_opt in dev_roots.into_iter().flatten() {
        let py = root_opt.join("backend").join(".venv").join("Scripts").join("python.exe");
        let main_py = root_opt.join("backend").join("main.py");
        if py.exists() && main_py.exists() {
            let mut cmd = Command::new(&py);
            cmd.arg(&main_py)
                .args(["--host", "127.0.0.1", "--port", &port_str, "--data-dir", &data_str]);
            #[cfg(target_os = "windows")]
            cmd.creation_flags(0x08000000);
            if let Ok(child) = cmd.spawn() {
                return Some(child);
            }
        }
    }

    None
}

#[tauri::command]
fn get_backend_port(state: State<'_, BackendState>) -> u16 {
    *state.port.lock().unwrap()
}

#[tauri::command]
fn restart_backend(app: AppHandle, state: State<'_, BackendState>) -> u16 {
    if let Ok(mut guard) = state.child.lock() {
        if let Some(mut old) = guard.take() {
            let _ = old.kill();
            let _ = old.wait();
        }
        let new_port = find_available_port();
        *state.port.lock().unwrap() = new_port;
        *guard = spawn_backend_process(&app, new_port, &state.data_dir);
        return new_port;
    }
    *state.port.lock().unwrap()
}

fn shutdown_backend(app: &AppHandle) {
    if let Some(state) = app.try_state::<BackendState>() {
        if let Ok(mut guard) = state.child.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let data_dir = resolve_data_dir(app.handle());
            let port = find_available_port();
            let child = spawn_backend_process(app.handle(), port, &data_dir);
            app.manage(BackendState {
                port: Mutex::new(port),
                child: Mutex::new(child),
                data_dir,
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_backend_port, restart_backend])
        .build(tauri::generate_context!())
        .expect("error while building InsightIQ desktop application");

    app.run(|app_handle, event| {
        if let RunEvent::Exit | RunEvent::ExitRequested { .. } = event {
            shutdown_backend(app_handle);
        }
    });
}
