import { invoke } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { open as openDialog, save as saveDialog } from "@tauri-apps/plugin-dialog";
import { writeFile as tauriWriteFile } from "@tauri-apps/plugin-fs";
import {
  isPermissionGranted,
  requestPermission,
  sendNotification,
} from "@tauri-apps/plugin-notification";

export function isTauriRuntime(): boolean {
  return typeof window !== "undefined" && ("__TAURI_INTERNALS__" in window || "__TAURI__" in window);
}

export async function getBackendPortFromTauri(): Promise<number> {
  if (!isTauriRuntime()) return 8765;
  try {
    const port = await invoke<number>("get_backend_port");
    return port || 8765;
  } catch {
    return 8765;
  }
}

export async function restartBackendFromTauri(): Promise<number | null> {
  if (!isTauriRuntime()) return null;
  try {
    return await invoke<number>("restart_backend");
  } catch {
    return null;
  }
}

export async function windowMinimize(): Promise<void> {
  if (!isTauriRuntime()) return;
  await getCurrentWindow().minimize();
}

export async function windowToggleMaximize(): Promise<void> {
  if (!isTauriRuntime()) return;
  await getCurrentWindow().toggleMaximize();
}

export async function windowClose(): Promise<void> {
  if (!isTauriRuntime()) return;
  await getCurrentWindow().close();
}

export async function pickDatasetFile(): Promise<string | null> {
  if (!isTauriRuntime()) return null;
  const selected = await openDialog({
    multiple: false,
    title: "Select Business Dataset",
    filters: [
      {
        name: "Analytics Datasets",
        extensions: ["csv", "xlsx", "xls", "parquet"],
      },
    ],
  });
  return typeof selected === "string" ? selected : null;
}

export async function saveBinaryReport(
  defaultFilename: string,
  bytes: Uint8Array,
  ext: string
): Promise<boolean> {
  if (isTauriRuntime()) {
    try {
      const dest = await saveDialog({
        defaultPath: defaultFilename,
        title: "Save InsightIQ Report",
        filters: [{ name: `${ext.toUpperCase()} Report`, extensions: [ext] }],
      });
      if (!dest) return false;
      await tauriWriteFile(dest, bytes);
      return true;
    } catch {
      // Fallback to browser download blob if dialog cancelled or restricted
    }
  }
  const blob = new Blob([bytes.buffer as ArrayBuffer]);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = defaultFilename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  return true;
}

export async function notifyDesktop(title: string, body: string): Promise<void> {
  if (!isTauriRuntime()) return;
  try {
    let granted = await isPermissionGranted();
    if (!granted) {
      const perm = await requestPermission();
      granted = perm === "granted";
    }
    if (granted) {
      sendNotification({ title, body });
    }
  } catch {
    // Notifications optional on unsupported hosts
  }
}
