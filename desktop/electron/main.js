"use strict";

const { app, BrowserWindow, Menu, Tray, nativeImage, globalShortcut, dialog, ipcMain, net, shell } = require("electron");
const path = require("path");
const fs = require("fs");
const tools = require("./local-tools");
const documents = require("./documents");
const agent = require("./agent");
const { createUpdateService } = require("./update-service");
const installer = require("./installer");
const protocol = require("./protocol");
const { isAppOrigin } = require("./navigation");

const APP_URL = process.env.DREAMAI_URL || "https://liguijiang.com";
const PRODUCT = "Dream AI";

let updateService = null;
let updatePromptOpen = false;

let mainWindow = null;
let pendingOrganize = null;
let pendingRename = null;
let tray = null;
let isQuitting = false;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 980,
    minHeight: 640,
    show: false,
    frame: false,
    backgroundColor: "#08090d",
    title: PRODUCT,
    icon: path.join(__dirname, "..", "build", "icon.ico"),
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webviewTag: false,
      spellcheck: false,
    },
  });

  mainWindow.loadURL(APP_URL);
  mainWindow.once("ready-to-show", () => mainWindow.show());

  // Never let the app navigate away from the official site.
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  mainWindow.webContents.on("will-navigate", (event, url) => {
    if (!isAppOrigin(url, APP_URL)) {
      event.preventDefault();
      if (/^https?:\/\//i.test(url)) shell.openExternal(url);
    }
  });
  mainWindow.webContents.on("will-attach-webview", (event) => event.preventDefault());

  mainWindow.on("close", (event) => {
    if (!isQuitting) {
      event.preventDefault();
      mainWindow.hide();
    }
  });
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
  mainWindow.on("maximize", () => mainWindow?.webContents.send("win:maximized", true));
  mainWindow.on("unmaximize", () => mainWindow?.webContents.send("win:maximized", false));
}

async function confirmAction(message, detail) {
  if (process.env.DREAMAI_DEV_AUTO_CONFIRM === "1") return true;
  if (!mainWindow) return false;
  const { response } = await dialog.showMessageBox(mainWindow, {
    type: "warning",
    buttons: ["取消", "确认执行"],
    defaultId: 0,
    cancelId: 0,
    noLink: true,
    title: `${PRODUCT} · 确认操作`,
    message,
    detail: String(detail || "").slice(0, 3000),
  });
  return response === 1;
}

function wrap(handler) {
  return async (...args) => {
    try {
      return await handler(...args);
    } catch (error) {
      throw new Error(error && error.message ? error.message : "操作失败");
    }
  };
}

function registerIpc() {
  ipcMain.handle("desktop:version", () => app.getVersion());

  ipcMain.handle("desktop:update-state", () => (updateService ? updateService.getState() : null));

  ipcMain.handle(
    "desktop:update-check",
    async () => (updateService ? updateService.checkNow({ manual: true }) : null),
  );

  ipcMain.handle(
    "local:pick-folder",
    wrap(async () => {
      if (!mainWindow) throw new Error("窗口尚未准备好");
      const result = await dialog.showOpenDialog(mainWindow, {
        title: "选择 Dream AI 的工作文件夹",
        buttonLabel: "使用这个文件夹",
        properties: ["openDirectory", "createDirectory"],
      });
      if (result.canceled || !result.filePaths.length) return { canceled: true };
      const workspace = tools.setWorkspace(result.filePaths[0]);
      return { canceled: false, workspace, scan: tools.scan() };
    }),
  );

  ipcMain.handle(
    "local:workspace",
    wrap(async () => {
      const workspace = tools.getWorkspace();
      if (!workspace) return { workspace: null, exists: false };
      return { workspace, exists: fs.existsSync(workspace) };
    }),
  );

  ipcMain.handle("local:scan", wrap(async () => tools.scan()));

  ipcMain.handle(
    "local:plan-organize",
    wrap(async () => {
      const plan = tools.planOrganize();
      pendingOrganize = plan;
      return plan;
    }),
  );

  ipcMain.handle(
    "local:apply-organize",
    wrap(async () => {
      if (!pendingOrganize || !pendingOrganize.total) return { moved: 0, errors: [] };
      const sample = pendingOrganize.moves
        .slice(0, 12)
        .map((move) => `${move.from}  →  ${move.to}`)
        .join("\n");
      const more =
        pendingOrganize.total > 12 ? `\n…… 还有 ${pendingOrganize.total - 12} 个文件` : "";
      const ok = await confirmAction(
        `将 ${pendingOrganize.total} 个文件按类型移动到子文件夹？`,
        `${sample}${more}\n\n位置：${pendingOrganize.workspace}`,
      );
      if (!ok) return { canceled: true };
      const result = tools.applyOrganize();
      pendingOrganize = null;
      return result;
    }),
  );

  ipcMain.handle(
    "local:plan-rename",
    wrap(async (_event, prefix) => {
      const plan = tools.planRename(prefix);
      pendingRename = plan;
      return plan;
    }),
  );

  ipcMain.handle(
    "local:apply-rename",
    wrap(async () => {
      if (!pendingRename || !pendingRename.total) return { renamed: 0, errors: [] };
      const sample = pendingRename.changes
        .slice(0, 12)
        .map((change) => `${change.from}  →  ${change.to}`)
        .join("\n");
      const more =
        pendingRename.total > 12 ? `\n…… 还有 ${pendingRename.total - 12} 个文件` : "";
      const ok = await confirmAction(
        `将重命名 ${pendingRename.total} 个文件？`,
        `${sample}${more}\n\n前缀：${pendingRename.prefix}`,
      );
      if (!ok) return { canceled: true };
      const result = tools.applyRename();
      pendingRename = null;
      return result;
    }),
  );

  ipcMain.handle(
    "local:save-text",
    wrap(async (_event, name, content) => {
      const text = String(content || "");
      const ok = await confirmAction(
        `把内容保存到工作文件夹？`,
        `文件名：${name}\n大小：${(Buffer.byteLength(text, "utf8") / 1024).toFixed(1)} KB\n位置：${tools.getWorkspace()}`,
      );
      if (!ok) return { canceled: true };
      return tools.saveText(name, text);
    }),
  );

  ipcMain.handle(
    "local:open-workspace",
    wrap(async () => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      await shell.openPath(workspace);
      return { ok: true };
    }),
  );
}

async function printPdf(html, target) {
  const pdfWindow = new BrowserWindow({
    show: false,
    width: 900,
    height: 1200,
    webPreferences: {
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
      javascript: false,
    },
  });
  try {
    await pdfWindow.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(html)}`);
    const buffer = await pdfWindow.webContents.printToPDF({
      printBackground: true,
      pageSize: "A4",
      margins: { marginType: "none" },
    });
    fs.writeFileSync(target, buffer);
  } finally {
    if (!pdfWindow.isDestroyed()) pdfWindow.destroy();
  }
}

function documentDirectory() {
  const workspace = tools.getWorkspace();
  if (!workspace) throw new Error("请先选择工作文件夹");
  return path.join(workspace, documents.DOC_DIR);
}

function assertDocumentPath(candidate) {
  const dir = documentDirectory();
  const target = path.resolve(String(candidate || ""));
  if (!target.startsWith(dir + path.sep)) throw new Error("文件不在 Dream AI 文档目录中");
  if (!fs.existsSync(target)) throw new Error("文件已不存在");
  return target;
}

function registerExtraIpc() {
  ipcMain.handle("win:minimize", () => {
    mainWindow?.minimize();
  });
  ipcMain.handle("win:toggle-maximize", () => {
    if (!mainWindow) return false;
    if (mainWindow.isMaximized()) mainWindow.unmaximize();
    else mainWindow.maximize();
    return mainWindow.isMaximized();
  });
  ipcMain.handle("win:close", () => {
    mainWindow?.close();
  });
  ipcMain.handle("win:is-maximized", () => Boolean(mainWindow?.isMaximized()));

  ipcMain.handle(
    "code:list-projects",
    wrap(async () => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      return agent.listProjects(workspace);
    }),
  );
  ipcMain.handle("code:stop-all", wrap(async () => agent.stopAllServers()));
  ipcMain.handle(
    "code:create-project",
    wrap(async (_event, name) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      return agent.createProject(workspace, name);
    }),
  );
  ipcMain.handle(
    "code:write-files",
    wrap(async (_event, payload) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      return agent.writeFiles(workspace, payload?.root, payload?.files);
    }),
  );
  ipcMain.handle(
    "code:run-command",
    wrap(async (_event, payload) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      const project = agent.assertProject(workspace, payload?.root);
      const cmd = String(payload?.cmd || "").trim();
      if (!cmd) return { code: 0, stdout: "", stderr: "" };
      if (agent.needsApproval(cmd, Boolean(payload?.auto))) {
        const ok = await confirmAction(
          `Dream AI 想执行这条命令`,
          `${cmd}\n\n目录：${project}\n\n命令会记录在项目的 dreamai-commands.log 里。`,
        );
        if (!ok) return { blocked: true };
      }
      return agent.runCommand(project, cmd, { timeoutMs: Number(payload?.timeoutMs) || 180000 });
    }),
  );
  ipcMain.handle(
    "code:start-server",
    wrap(async (_event, payload) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      const project = agent.assertProject(workspace, payload?.root);
      const cmd = String(payload?.cmd || "").trim();
      if (!cmd) throw new Error("没有可用的启动命令");
      if (agent.needsApproval(cmd, true)) {
        const ok = await confirmAction(`Dream AI 想启动服务`, `${cmd}\n\n目录：${project}`);
        if (!ok) return { blocked: true };
      }
      return agent.startServer(project, cmd);
    }),
  );
  ipcMain.handle(
    "code:scaffold",
    wrap(async (_event, payload) => agent.scaffoldFiles(payload?.kind, payload?.port)),
  );
  ipcMain.handle("code:server-output", wrap(async (_event, id) => agent.serverOutput(id)));
  ipcMain.handle("code:stop-server", wrap(async (_event, id) => agent.stopServer(id)));
  ipcMain.handle("code:kill-current", wrap(async () => agent.killCurrentCommand()));
  ipcMain.handle(
    "code:list-dir",
    wrap(async (_event, payload) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      return agent.listDir(workspace, payload?.root, payload?.rel);
    }),
  );
  ipcMain.handle(
    "code:read-file",
    wrap(async (_event, payload) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      return agent.readFile(workspace, payload?.root, payload?.rel, Number(payload?.max) || 80000);
    }),
  );
  ipcMain.handle(
    "code:open-folder",
    wrap(async (_event, root) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先选择工作文件夹");
      const project = agent.assertProject(workspace, root);
      const error = await shell.openPath(project);
      if (error) throw new Error(error);
      return { ok: true };
    }),
  );
  ipcMain.handle(
    "code:open-url",
    wrap(async (_event, url) => {
      const target = String(url || "");
      if (!/^https?:\/\//i.test(target)) throw new Error("链接无效");
      await shell.openExternal(target);
      return { ok: true };
    }),
  );
  ipcMain.handle(
    "doc:create",
    wrap(async (_event, spec) => {
      const workspace = tools.getWorkspace();
      if (!workspace) throw new Error("请先在「本地工作台」选择文件夹");
      return documents.createDocument(spec, workspace, { printPdf });
    }),
  );
  ipcMain.handle(
    "doc:list",
    wrap(async () => documents.listDocuments(tools.getWorkspace())),
  );
  ipcMain.handle(
    "doc:open",
    wrap(async (_event, target) => {
      const file = assertDocumentPath(target);
      const error = await shell.openPath(file);
      if (error) throw new Error(error);
      return { ok: true };
    }),
  );
  ipcMain.handle(
    "doc:reveal",
    wrap(async (_event, target) => {
      shell.showItemInFolder(assertDocumentPath(target));
      return { ok: true };
    }),
  );
}

function showMainWindow() {
  if (!mainWindow) {
    createWindow();
    return;
  }
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
}

function createTray() {
  try {
    const icon = nativeImage.createFromPath(path.join(__dirname, "..", "build", "icon.ico"));
    if (icon.isEmpty()) return;
    tray = new Tray(icon);
    tray.setToolTip("Dream AI");
    tray.setContextMenu(
      Menu.buildFromTemplate([
        { label: "打开 Dream AI", click: showMainWindow },
        { type: "separator" },
        {
          label: "退出",
          click: () => {
            isQuitting = true;
            app.quit();
          },
        },
      ]),
    );
    tray.on("click", showMainWindow);
  } catch (error) {
    console.error("tray failed", error);
  }
}

function setupShortcuts() {
  try {
    globalShortcut.register("CommandOrControl+Alt+D", showMainWindow);
  } catch (error) {
    console.error("shortcut failed", error);
  }
}

/**
 * Ask the user, once per version, whether to install the update. The download
 * itself runs in the main process with streams, so the window keeps painting;
 * progress is forwarded to the renderer for the in-app dialog.
 */
async function offerUpdate(state) {
  if (updatePromptOpen || !state?.manifest || state.manifest.pending) return;
  updatePromptOpen = true;
  try {
    const { response } = await dialog.showMessageBox({
      type: "info",
      buttons: ["稍后", "立即更新"],
      defaultId: 1,
      cancelId: 0,
      title: "Dream AI 有新版本",
      message: `发现 v${state.manifest.version}，当前 v${state.currentVersion}。`,
      detail: [
        state.manifest.notes || "",
        `安装包 ${(state.manifest.size / (1024 * 1024)).toFixed(1)} MB，下载后会自动校验 SHA-256。`,
      ]
        .filter(Boolean)
        .join("\n"),
    });
    if (response !== 1) return;

    const dir = await fs.promises.mkdtemp(path.join(app.getPath("temp"), "dreamai-update-"));
    const destination = path.join(dir, state.manifest.file);
    const send = (payload) => {
      if (mainWindow && !mainWindow.isDestroyed()) {
        mainWindow.webContents.send("desktop:update-progress", payload);
      }
    };
    send({ phase: "download", percent: 0 });
    const file = await installer.downloadInstaller(state.manifest, {
      destination,
      onProgress: send,
    });
    send({ phase: "installing", percent: 100 });
    const child = require("child_process").spawn(file, ["/S"], {
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    });
    child.unref();
    setTimeout(() => app.quit(), 1200);
  } catch (error) {
    dialog.showMessageBox({
      type: "error",
      buttons: ["知道了"],
      title: "更新失败",
      message: error?.message || "更新失败，请稍后重试",
      detail: "可以稍后再试，或前往官网下载最新安装包。",
    });
  } finally {
    updatePromptOpen = false;
  }
}

/** dreamai://probe answers the download page; dreamai://update forces a check. */
function handleDeepLink(raw) {
  const link = protocol.parseDeepLink(raw);
  if (link.action === "invalid") return;
  if (link.action === "probe") {
    const latest = updateService ? updateService.getState().manifest : null;
    shell.openExternal(
      protocol.probeRedirect(link.returnUrl, {
        version: app.getVersion(),
        latest: latest ? latest.version : null,
      }),
    );
    return;
  }
  if (mainWindow) {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.focus();
  }
  if (updateService) updateService.checkNow({ manual: true }).catch(() => {});
}

function setupAutoUpdate() {
  updateService = createUpdateService({
    currentVersion: app.getVersion(),
    isOnline: () => net.isOnline(),
  });
  updateService.on("state", (state) => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send("desktop:update-state", state);
    }
    if (state.phase === "available") offerUpdate(state).catch(() => {});
  });
  updateService.start();
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("open-url", (event, url) => {
    event.preventDefault();
    if (url) handleDeepLink(url);
  });

  app.on("online", () => {
    if (updateService) updateService.handleOnline();
  });

  app.on("second-instance", (_event, argv) => {
    const link = protocol.findDeepLink(argv || []);
    if (link) handleDeepLink(link);
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.show();
      mainWindow.focus();
    }
  });

  app.whenReady().then(() => {
    Menu.setApplicationMenu(null);
    app.setAppUserModelId("com.dreamai.desktop");
    const devWorkspace = process.env.DREAMAI_DEV_WORKSPACE;
    if (devWorkspace) {
      fs.mkdirSync(devWorkspace, { recursive: true });
      tools.setWorkspace(devWorkspace);
    }
    if (process.defaultApp) {
      if (process.argv.length >= 2) {
        app.setAsDefaultProtocolClient("dreamai", process.execPath, [path.resolve(process.argv[1])]);
      }
    } else {
      app.setAsDefaultProtocolClient("dreamai");
    }

    registerIpc();
    registerExtraIpc();
    createWindow();
    createTray();
    setupShortcuts();
    setupAutoUpdate();

    const startupLink = protocol.findDeepLink(process.argv.slice(1));
    if (startupLink) handleDeepLink(startupLink);

    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
  });

  app.on("will-quit", () => {
    isQuitting = true;
    try {
      globalShortcut.unregisterAll();
      tray?.destroy();
    } catch {
      /* ignore */
    }
    agent.stopAll();
  });

  app.on("window-all-closed", () => {
    if (process.platform !== "darwin") app.quit();
  });
}
