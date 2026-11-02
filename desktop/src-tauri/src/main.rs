// Prevents additional console window on Windows in release
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::process::Command;
use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug)]
pub struct CommandOutput {
    pub success: bool,
    pub data: Option<serde_json::Value>,
    pub raw_text: String,
    pub error: Option<String>,
}

/// Helper to execute the local Python codeintel CLI and return parsed JSON
fn execute_codeintel(args: &[&str]) -> Result<serde_json::Value, String> {
    // Attempt running `codeintel` directly, fallback to `python -m codeintel`
    let output = Command::new("codeintel")
        .args(args)
        .output()
        .or_else(|_| {
            let mut py_args = vec!["-m", "codeintel"];
            py_args.extend_from_slice(args);
            Command::new("python").args(&py_args).output()
        })
        .map_err(|e| format!("Failed to execute codeintel CLI: {}. Ensure codeintel is installed in your Python environment.", e))?;

    let stdout_str = String::from_utf8_lossy(&output.stdout);
    let stderr_str = String::from_utf8_lossy(&output.stderr);

    if !output.status.success() && stdout_str.trim().is_empty() {
        return Err(format!("Command failed (status {}): {}", output.status, stderr_str));
    }

    match serde_json::from_str::<serde_json::Value>(&stdout_str) {
        Ok(json) => Ok(json),
        Err(_) => {
            // If output was not purely JSON, wrap it into a JSON string
            Ok(serde_json::json!({
                "raw_output": stdout_str.to_string(),
                "stderr": stderr_str.to_string()
            }))
        }
    }
}

#[tauri::command]
fn scan_repository(path: String) -> Result<serde_json::Value, String> {
    execute_codeintel(&["scan", &path, "--json"])
}

#[tauri::command]
fn analyze_repository(path: String) -> Result<serde_json::Value, String> {
    execute_codeintel(&["analyze", &path, "--json"])
}

#[tauri::command]
fn detect_zombies(path: String, min_score: Option<u32>) -> Result<serde_json::Value, String> {
    let score_str = min_score.unwrap_or(50).to_string();
    execute_codeintel(&["zombie", &path, "--min-score", &score_str, "--json"])
}

#[tauri::command]
fn check_quality(path: String, severity: Option<String>) -> Result<serde_json::Value, String> {
    let mut args = vec!["quality", path.as_str(), "--json"];
    if let Some(ref sev) = severity {
        args.push("--severity");
        args.push(sev.as_str());
    }
    execute_codeintel(&args)
}

#[tauri::command]
fn evaluate_risk(path: String) -> Result<serde_json::Value, String> {
    execute_codeintel(&["risk", &path, "--json"])
}

#[tauri::command]
fn get_git_status(path: String) -> Result<serde_json::Value, String> {
    execute_codeintel(&["git", &path, "--json"])
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            scan_repository,
            analyze_repository,
            detect_zombies,
            check_quality,
            evaluate_risk,
            get_git_status
        ])
        .run(tauri::generate_context!())
        .expect("error while running CodeIntel desktop application");
}

