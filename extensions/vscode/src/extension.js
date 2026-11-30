/**
 * CodeIntel VS Code Extension
 * Provides real-time static code intelligence, zombie code detection,
 * code quality diagnostics, and predictive commit risk analysis.
 *
 * 100% Local / Zero LLMs.
 */

const vscode = require('vscode');
const cp = require('child_process');
const path = require('path');
const fs = require('fs');
const os = require('os');

let diagnosticCollection;
let statusBarItem;
let latestAnalysis = null;
let latestHtmlReport = null;
let outputChannel;

/**
 * Extension entrypoint
 * @param {vscode.ExtensionContext} context
 */
function activate(context) {
    outputChannel = vscode.window.createOutputChannel('CodeIntel');
    context.subscriptions.push(outputChannel);
    outputChannel.appendLine('[CodeIntel] Activating CodeIntel Static Intelligence Extension...');

    diagnosticCollection = vscode.languages.createDiagnosticCollection('codeintel');
    context.subscriptions.push(diagnosticCollection);

    // 1. Status Bar Item
    statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
    statusBarItem.command = 'codeintel.openDashboard';
    statusBarItem.text = '$(shield) CodeIntel: Ready';
    statusBarItem.tooltip = 'Click to open CodeIntel Dashboard';
    statusBarItem.show();
    context.subscriptions.push(statusBarItem);

    // 2. Tree Data Providers for Sidebar Views
    const overviewProvider = new OverviewTreeProvider();
    const zombiesProvider = new ZombiesTreeProvider();
    const qualityProvider = new QualityTreeProvider();
    const riskProvider = new RiskTreeProvider();

    vscode.window.registerTreeDataProvider('codeintel.overviewView', overviewProvider);
    vscode.window.registerTreeDataProvider('codeintel.zombiesView', zombiesProvider);
    vscode.window.registerTreeDataProvider('codeintel.qualityView', qualityProvider);
    vscode.window.registerTreeDataProvider('codeintel.riskView', riskProvider);

    const allProviders = [overviewProvider, zombiesProvider, qualityProvider, riskProvider];

    // 3. Register Commands
    context.subscriptions.push(
        vscode.commands.registerCommand('codeintel.analyzeWorkspace', async () => {
            await runWorkspaceAnalysis(allProviders, false);
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('codeintel.openDashboard', () => {
            openWebviewDashboard(context);
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('codeintel.showRiskReport', () => {
            if (!latestAnalysis || !latestAnalysis.commit_risk) {
                vscode.window.showInformationMessage('No commit risk data available for this workspace.');
                return;
            }
            openWebviewDashboard(context);
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('codeintel.exportHtmlReport', async () => {
            if (!vscode.workspace.workspaceFolders || vscode.workspace.workspaceFolders.length === 0) {
                vscode.window.showErrorMessage('No active workspace folder to export report.');
                return;
            }
            const root = vscode.workspace.workspaceFolders[0].uri.fsPath;
            const dest = path.join(root, 'codeintel_report.html');

            vscode.window.withProgress({
                location: vscode.ProgressLocation.Notification,
                title: "CodeIntel: Exporting HTML Report...",
                cancellable: false
            }, async () => {
                if (latestHtmlReport && fs.existsSync(latestHtmlReport)) {
                    fs.copyFileSync(latestHtmlReport, dest);
                    showExportSuccess(dest);
                    return;
                }
                await runWorkspaceAnalysis(allProviders, true);
                if (latestHtmlReport && fs.existsSync(latestHtmlReport)) {
                    fs.copyFileSync(latestHtmlReport, dest);
                    showExportSuccess(dest);
                } else {
                    vscode.window.showErrorMessage('Failed to generate HTML report.');
                }
            });
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('codeintel.explainFinding', (symbol, type) => {
            if (!latestAnalysis) return;
            if (type === 'zombie' && latestAnalysis.zombies) {
                const cand = latestAnalysis.zombies.candidates.find(c => c.symbol === symbol);
                if (cand) {
                    const reasons = cand.reasons.join('\n• ');
                    vscode.window.showWarningMessage(
                        `[Zombie Code: ${cand.symbol}]\nSuspicion: ${cand.score.toFixed(1)}/100 (${cand.confidence})\n• ${reasons}\n\nCaution: Do NOT delete without verifying dynamic invocations.`,
                        'Open Dashboard'
                    ).then(sel => {
                        if (sel === 'Open Dashboard') openWebviewDashboard(context);
                    });
                }
            } else {
                vscode.window.showInformationMessage(`Symbol: ${symbol} (${type})`);
            }
        })
    );

    // 4. Register CodeLens Provider for Python, TypeScript, and JavaScript
    const docSelector = [
        { scheme: 'file', language: 'python' },
        { scheme: 'file', language: 'typescript' },
        { scheme: 'file', language: 'javascript' }
    ];

    context.subscriptions.push(
        vscode.languages.registerCodeLensProvider(docSelector, new CodeIntelCodeLensProvider())
    );

    // 5. Automatic Analysis on Save
    context.subscriptions.push(
        vscode.workspace.onDidSaveTextDocument(async (doc) => {
            const config = vscode.workspace.getConfiguration('codeintel');
            if (config.get('autoAnalyzeOnSave') && ['python', 'typescript', 'javascript'].includes(doc.languageId)) {
                await runWorkspaceAnalysis(allProviders, true);
            }
        })
    );

    // Run initial analysis automatically on launch
    setTimeout(() => {
        runWorkspaceAnalysis(allProviders, true);
    }, 500);
}

function showExportSuccess(dest) {
    const reportUri = vscode.Uri.file(dest);
    vscode.window.showInformationMessage(`Report generated: ${path.basename(dest)}`, 'Open Report').then(sel => {
        if (sel === 'Open Report') {
            vscode.env.openExternal(reportUri);
        }
    });
}

/**
 * Resolve the best Python binary to use
 */
function getPythonCommand() {
    const config = vscode.workspace.getConfiguration('codeintel');
    const configured = config.get('pythonPath');
    if (configured && configured !== 'python') {
        return configured;
    }
    // Check known Windows python paths if default
    const possiblePaths = [
        'python',
        'C:\\Users\\Hi\\AppData\\Local\\Programs\\Python\\Python314\\python.exe',
        'py'
    ];
    for (const p of possiblePaths) {
        if (p === 'python' || p === 'py' || fs.existsSync(p)) {
            return p;
        }
    }
    return 'python';
}

/**
 * Execute workspace static analysis using CodeIntel backend via safe runner.py
 */
async function runWorkspaceAnalysis(providers, isQuiet = false) {
    if (!vscode.workspace.workspaceFolders || vscode.workspace.workspaceFolders.length === 0) {
        statusBarItem.text = '$(shield) CodeIntel: No Folder';
        return;
    }

    const rootPath = vscode.workspace.workspaceFolders[0].uri.fsPath;
    const pythonBin = getPythonCommand();
    const runnerScript = path.join(__dirname, 'runner.py');

    statusBarItem.text = '$(sync~spin) CodeIntel: Analyzing...';
    outputChannel.appendLine(`[CodeIntel] Running analysis on: ${rootPath}`);

    const tempJson = path.join(os.tmpdir(), `codeintel_data_${Date.now()}.json`);
    const tempHtml = path.join(os.tmpdir(), `codeintel_report_${Date.now()}.html`);

    return new Promise((resolve) => {
        const args = [runnerScript, rootPath, tempJson, tempHtml];
        outputChannel.appendLine(`[CodeIntel] Executing: ${pythonBin} ${args.join(' ')}`);

        cp.execFile(pythonBin, args, { windowsHide: true }, (err, stdout, stderr) => {
            if (err) {
                outputChannel.appendLine(`[CodeIntel Error]: ${stderr || err.message}`);
                statusBarItem.text = '$(alert) CodeIntel: Error';
                if (!isQuiet) {
                    vscode.window.showErrorMessage(`CodeIntel analysis error. See 'CodeIntel' output channel for details.`);
                }
                resolve();
                return;
            }

            try {
                if (!fs.existsSync(tempJson)) {
                    throw new Error(`Output JSON file was not created: ${tempJson}`);
                }

                const rawJson = fs.readFileSync(tempJson, 'utf8');
                latestAnalysis = JSON.parse(rawJson);
                latestHtmlReport = tempHtml;

                updateDiagnostics(latestAnalysis);
                statusBarItem.text = `$(shield) CodeIntel: ${latestAnalysis.health_score.toFixed(1)}/100`;
                statusBarItem.tooltip = `Health: ${latestAnalysis.health_score}/100 | Zombies: ${latestAnalysis.zombies.potential_zombies_count} | Quality: ${latestAnalysis.quality.total_issues}`;

                // Refresh tree views
                for (const p of providers) {
                    p.refresh();
                }

                outputChannel.appendLine(`[CodeIntel Success] Analyzed ${latestAnalysis.scan.files.length} files. Health: ${latestAnalysis.health_score}/100.`);

                if (!isQuiet) {
                    vscode.window.showInformationMessage(`CodeIntel: Analyzed ${latestAnalysis.scan.files.length} files. Health: ${latestAnalysis.health_score}/100.`);
                }
            } catch (parseErr) {
                outputChannel.appendLine(`[CodeIntel Parse Error]: ${parseErr.message}`);
                statusBarItem.text = '$(alert) CodeIntel: Parse Error';
            } finally {
                try {
                    if (fs.existsSync(tempJson)) fs.unlinkSync(tempJson);
                } catch (e) {}
            }
            resolve();
        });
    });
}

/**
 * Update VS Code Diagnostics Collection with findings
 */
function updateDiagnostics(result) {
    diagnosticCollection.clear();
    if (!result || !vscode.workspace.workspaceFolders) return;

    const rootPath = vscode.workspace.workspaceFolders[0].uri.fsPath;
    const fileDiagnosticsMap = new Map();

    const getList = (filePath) => {
        const full = path.isAbsolute(filePath) ? filePath : path.join(rootPath, filePath);
        const uri = vscode.Uri.file(full);
        const key = uri.toString();
        if (!fileDiagnosticsMap.has(key)) {
            fileDiagnosticsMap.set(key, { uri, list: [] });
        }
        return fileDiagnosticsMap.get(key).list;
    };

    // 1. Zombie Diagnostics
    if (result.zombies && result.zombies.candidates) {
        for (const c of result.zombies.candidates) {
            const line = Math.max(0, (c.line_number || 1) - 1);
            const range = new vscode.Range(line, 0, line, 80);
            const severity = c.confidence === 'HIGH' ? vscode.DiagnosticSeverity.Warning : vscode.DiagnosticSeverity.Hint;
            const diag = new vscode.Diagnostic(
                range,
                `[CodeIntel] Potential Zombie Code: Symbol '${c.symbol}' has 0 callers/references (Suspicion: ${c.score.toFixed(1)}/100). Caution: Review before deleting.`,
                severity
            );
            diag.source = 'CodeIntel [Zombie]';
            diag.tags = [vscode.DiagnosticTag.Unnecessary];
            getList(c.file).push(diag);
        }
    }

    // 2. Quality Diagnostics
    if (result.quality && result.quality.issues) {
        for (const iss of result.quality.issues) {
            const line = Math.max(0, (iss.line || 1) - 1);
            const range = new vscode.Range(line, 0, line, 80);
            const severity = iss.severity === 'HIGH'
                ? vscode.DiagnosticSeverity.Error
                : iss.severity === 'MEDIUM'
                ? vscode.DiagnosticSeverity.Warning
                : vscode.DiagnosticSeverity.Information;

            const diag = new vscode.Diagnostic(
                range,
                `[${iss.rule_id}] ${iss.message}`,
                severity
            );
            diag.source = `CodeIntel [${iss.rule_id}]`;
            getList(iss.file).push(diag);
        }
    }

    // Apply to collection
    for (const { uri, list } of fileDiagnosticsMap.values()) {
        diagnosticCollection.set(uri, list);
    }
}

/**
 * Interactive Webview Dashboard
 */
function openWebviewDashboard(context) {
    const panel = vscode.window.createWebviewPanel(
        'codeintelDashboard',
        'CodeIntel Dashboard',
        vscode.ViewColumn.One,
        {
            enableScripts: true,
            retainContextWhenHidden: true
        }
    );

    if (latestHtmlReport && fs.existsSync(latestHtmlReport)) {
        panel.webview.html = fs.readFileSync(latestHtmlReport, 'utf8');
        return;
    }

    if (!latestAnalysis) {
        panel.webview.html = `<html><body style="background:#0f172a;color:#f8fafc;font-family:sans-serif;padding:30px;"><h2>No Analysis Data</h2><p>Please click 'CodeIntel: Analyze Workspace' to run analysis.</p></body></html>`;
        return;
    }

    panel.webview.html = `<html><body style="background:#0f172a;color:#f8fafc;font-family:sans-serif;padding:30px;"><h2>CodeIntel Analysis Summary</h2><p>Health Score: ${latestAnalysis.health_score}/100</p><p>Zombies: ${latestAnalysis.zombies.potential_zombies_count}</p><p>Issues: ${latestAnalysis.quality.total_issues}</p></body></html>`;
}

/**
 * CodeLens Provider
 */
class CodeIntelCodeLensProvider {
    provideCodeLenses(document) {
        if (!latestAnalysis) return [];
        const lenses = [];
        const filePath = document.uri.fsPath;

        // Zombie CodeLenses
        if (latestAnalysis.zombies && latestAnalysis.zombies.candidates) {
            for (const c of latestAnalysis.zombies.candidates) {
                if (filePath.endsWith(path.normalize(c.file)) || c.file.endsWith(path.basename(filePath))) {
                    const line = Math.max(0, (c.line_number || 1) - 1);
                    const range = new vscode.Range(line, 0, line, 0);
                    lenses.push(new vscode.CodeLens(range, {
                        title: `🧟 Zombie Code (${c.score.toFixed(0)}/100 suspicion) — Review Safety`,
                        command: 'codeintel.explainFinding',
                        arguments: [c.symbol, 'zombie']
                    }));
                }
            }
        }

        return lenses;
    }
}

/**
 * Tree View: Architecture Overview
 */
class OverviewTreeProvider {
    constructor() { this._onDidChangeTreeData = new vscode.EventEmitter(); this.onDidChangeTreeData = this._onDidChangeTreeData.event; }
    refresh() { this._onDidChangeTreeData.fire(); }
    getTreeItem(element) { return element; }
    getChildren() {
        if (!latestAnalysis) return [new vscode.TreeItem('Click Analyze Workspace to start')];
        const res = latestAnalysis;
        return [
            new vscode.TreeItem(`🏆 Health Score: ${res.health_score.toFixed(1)} / 100`, vscode.TreeItemCollapsibleState.None),
            new vscode.TreeItem(`📁 Files Scanned: ${res.scan.files.length} (${res.scan.repository.total_lines.toLocaleString()} LOC)`, vscode.TreeItemCollapsibleState.None),
            new vscode.TreeItem(`🧟 Potential Zombies: ${res.zombies.potential_zombies_count} (${res.zombies.high_confidence_count} high-conf)`, vscode.TreeItemCollapsibleState.None),
            new vscode.TreeItem(`🛡️ Quality Issues: ${res.quality.total_issues} (${res.quality.high_severity_count} high-sev)`, vscode.TreeItemCollapsibleState.None),
            new vscode.TreeItem(`🕸️ Graph Nodes: ${res.graph_summary.total_nodes} (${res.graph_summary.call_edges_count} call edges)`, vscode.TreeItemCollapsibleState.None),
            new vscode.TreeItem(`⚡ Git Status: ${res.is_git ? 'Active (' + (res.git_state ? res.git_state.commits.length : 0) + ' commits)' : 'Non-Git'}`, vscode.TreeItemCollapsibleState.None)
        ];
    }
}

/**
 * Tree View: Zombie Functions
 */
class ZombiesTreeProvider {
    constructor() { this._onDidChangeTreeData = new vscode.EventEmitter(); this.onDidChangeTreeData = this._onDidChangeTreeData.event; }
    refresh() { this._onDidChangeTreeData.fire(); }
    getTreeItem(element) { return element; }
    getChildren() {
        if (!latestAnalysis || !latestAnalysis.zombies || !latestAnalysis.zombies.candidates.length) {
            return [new vscode.TreeItem(latestAnalysis ? 'Zero zombie code detected 🎉' : 'Click Analyze Workspace to start')];
        }
        const rootPath = vscode.workspace.workspaceFolders[0].uri.fsPath;
        return latestAnalysis.zombies.candidates.map(c => {
            const item = new vscode.TreeItem(
                `${c.symbol} (${c.score.toFixed(0)} pts [${c.confidence}])`,
                vscode.TreeItemCollapsibleState.None
            );
            item.description = `${path.basename(c.file)}:${c.line_number || 1}`;
            item.tooltip = c.reasons.join('\n');
            item.iconPath = new vscode.ThemeIcon('trash');
            const fullPath = path.isAbsolute(c.file) ? c.file : path.join(rootPath, c.file);
            item.command = {
                command: 'vscode.open',
                title: 'Open File',
                arguments: [
                    vscode.Uri.file(fullPath),
                    { selection: new vscode.Range((c.line_number || 1) - 1, 0, (c.line_number || 1) - 1, 0) }
                ]
            };
            return item;
        });
    }
}

/**
 * Tree View: Quality Issues
 */
class QualityTreeProvider {
    constructor() { this._onDidChangeTreeData = new vscode.EventEmitter(); this.onDidChangeTreeData = this._onDidChangeTreeData.event; }
    refresh() { this._onDidChangeTreeData.fire(); }
    getTreeItem(element) { return element; }
    getChildren() {
        if (!latestAnalysis || !latestAnalysis.quality || !latestAnalysis.quality.issues.length) {
            return [new vscode.TreeItem(latestAnalysis ? 'Zero quality defects detected 🎉' : 'Click Analyze Workspace to start')];
        }
        const rootPath = vscode.workspace.workspaceFolders[0].uri.fsPath;
        return latestAnalysis.quality.issues.map(iss => {
            const item = new vscode.TreeItem(
                `[${iss.rule_id}] ${iss.message}`,
                vscode.TreeItemCollapsibleState.None
            );
            item.description = `${path.basename(iss.file)}:${iss.line}`;
            item.iconPath = iss.severity === 'HIGH'
                ? new vscode.ThemeIcon('error')
                : iss.severity === 'MEDIUM'
                ? new vscode.ThemeIcon('warning')
                : new vscode.ThemeIcon('info');

            const fullPath = path.isAbsolute(iss.file) ? iss.file : path.join(rootPath, iss.file);
            item.command = {
                command: 'vscode.open',
                title: 'Open File',
                arguments: [
                    vscode.Uri.file(fullPath),
                    { selection: new vscode.Range((iss.line || 1) - 1, 0, (iss.line || 1) - 1, 0) }
                ]
            };
            return item;
        });
    }
}

/**
 * Tree View: Commit Risk
 */
class RiskTreeProvider {
    constructor() { this._onDidChangeTreeData = new vscode.EventEmitter(); this.onDidChangeTreeData = this._onDidChangeTreeData.event; }
    refresh() { this._onDidChangeTreeData.fire(); }
    getTreeItem(element) { return element; }
    getChildren() {
        if (!latestAnalysis || !latestAnalysis.commit_risk || !latestAnalysis.commit_risk.commits.length) {
            return [new vscode.TreeItem(latestAnalysis ? 'Git risk not applicable (Non-Git repo)' : 'Click Analyze Workspace to start')];
        }
        return latestAnalysis.commit_risk.commits.map(c => {
            const item = new vscode.TreeItem(
                `${c.commit_hash.slice(0, 8)}: ${c.risk_score.toFixed(1)}/100 [${c.risk_tier}]`,
                vscode.TreeItemCollapsibleState.None
            );
            item.description = c.commit_message.slice(0, 40);
            item.tooltip = `Author: ${c.author}\nBlast Radius: ${c.blast_radius_metrics ? c.blast_radius_metrics.impact_radius || 0 : 0}\nFactors: ${(c.top_risk_factors || []).map(f => f.name).join(', ')}`;
            item.iconPath = c.risk_tier === 'CRITICAL' || c.risk_tier === 'HIGH'
                ? new vscode.ThemeIcon('flame')
                : new vscode.ThemeIcon('git-commit');
            return item;
        });
    }
}

function deactivate() {
    if (diagnosticCollection) diagnosticCollection.clear();
}

module.exports = {
    activate,
    deactivate
};
