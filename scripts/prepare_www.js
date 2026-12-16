const fs = require("fs");
const path = require("path");

const srcDir = path.join(__dirname, "..", "frontend");
const outDir = path.join(__dirname, "..", "www");

fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(outDir, { recursive: true });

for (const file of fs.readdirSync(srcDir)) {
  const srcPath = path.join(srcDir, file);
  const dstPath = path.join(outDir, file);
  if (file === "index.html") {
    let html = fs.readFileSync(srcPath, "utf8");
    // Convert FastAPI /static/ paths to relative paths for Capacitor WebView
    html = html.replace(/\/static\//g, "./");
    fs.writeFileSync(dstPath, html, "utf8");
  } else if (fs.statSync(srcPath).isFile()) {
    fs.copyFileSync(srcPath, dstPath);
  }
}
console.log("Prepared www/ for Capacitor Android build.");
