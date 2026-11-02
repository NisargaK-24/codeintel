# CodeIntel Desktop Application (Tauri)

Lightweight, blazing-fast native desktop UI for **CodeIntel** powered by [Tauri](https://tauri.app/) (Rust + OS WebView) and zero external cloud LLMs.

---

## Architecture

- **Desktop Host**: Tauri v2 (`src-tauri/`) compiled with Rust for native desktop window management, fast IPC, and minimal memory footprint (~15 MB RAM).
- **Desktop UI**: Glassmorphic dark-mode frontend (`ui/`) with interactive dashboards, zombie code tables, quality issue filters, and dependency graph canvas.
- **Intelligence Engine**: Local Python `codeintel` CLI communicating with Tauri IPC or local REST API.

---

## Directory Structure

```
desktop/
├── package.json          # Node / Tauri scripts
├── README.md             # Desktop documentation
├── ui/                   # Frontend assets
│   ├── index.html        # Main app shell & layouts
│   ├── style.css         # Glassmorphic dark theme
│   └── app.js            # Tauri IPC bridge & reactive UI
└── src-tauri/            # Rust native desktop backend
    ├── Cargo.toml        # Rust dependencies (tauri, serde)
    ├── tauri.conf.json   # Tauri window & bundle configuration
    ├── build.rs          # Tauri build script
    └── src/
        └── main.rs       # Native desktop command handler & CLI invoker
```

---

## How to Run & Build

### Prerequisites
1. **Python 3.10+** with `codeintel` installed:
   ```bash
   pip install -e .
   ```
2. **Node.js** (v18+) and **Rust** (`rustup` / `cargo`):
   ```bash
   # If Rust is not yet installed:
   # Visit https://rustup.rs/ or install via winget:
   winget install Rustlang.Rustup
   ```

### Running in Development Mode
```bash
# Enter the desktop directory
cd desktop

# Install Tauri CLI
npm install

# Run Desktop App in live hot-reload mode
npm run dev
# or directly via cargo:
cargo tauri dev
```

### Building the Standalone `.exe` Installer
```bash
cd desktop
npm run build
# or:
cargo tauri build
```
The compiled installer will be located at:
`desktop/src-tauri/target/release/bundle/msi/` or `.exe`.

---

## Instant Browser Preview (No Rust Required)
You can also launch the web view immediately using CodeIntel's built-in web portal:
```bash
codeintel web <path-to-repo>
```
And open `http://127.0.0.1:8000` in your browser.

