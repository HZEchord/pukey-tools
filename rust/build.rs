// Embed the window / exe icon when rust/assets/icon.ico exists (made by scripts/make_icon.py).
fn main() {
    println!("cargo:rerun-if-changed=assets/icon.ico");
    if std::path::Path::new("assets/icon.ico").exists() {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("assets/icon.ico");
        res.set("ProductName", "Pukey 牌底");
        res.set("FileDescription", "Pukey 牌底（唯讀輔助小視窗）");
        let _ = res.compile();
    }
}
