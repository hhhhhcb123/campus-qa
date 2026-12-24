# 部署：把 campus-qa 变成别人能打开的 app

## 结论：先做「网页版」，再做「手机桌面」

```
① 部署成网页（一个链接，同学点开就能用） ← 推荐第一步
② 手机浏览器里「添加到主屏幕」 → 看起来像 app（PWA）
③ 真要上架 App Store / 应用商店 ← 最后再说（贵、慢）
```

---

## 一、最省事：Streamlit Community Cloud（免费）

### 前提：把项目推到 GitHub

```powershell
cd "E:\360MoveData\Users\test\Documents\deepseek-harness\default-workspace\campus-qa"
git init
git add .
git commit -m "campus-qa: RAG campus Q&A baseline"
```

到 GitHub 新建一个仓库（比如 `campus-qa`），然后把本地推上去：

```powershell
git remote add origin https://github.com/<你的用户名>/campus-qa.git
git branch -M main
git push -u origin main
```

⚠️ 推之前确认 `.env` 没被提交（`.gitignore` 里已排除）：

```powershell
git status --short        # 不应出现 .env / .venv
```

### 在 Streamlit Cloud 部署

1. 打开 https://share.streamlit.io → 用 **GitHub 账号登录**
2. 点 **New app** → 选 **Deploy a public app from GitHub**
3. 填：Repository `你的用户名/campus-qa`；Branch `main`；**Main file path `app.py`**
4. 点 **Advanced settings** → **Secrets**，粘贴：

```toml
DEEPSEEK_API_KEY = "sk-你的key"
```

5. 点 **Deploy**。等 1~2 分钟 → 得到 `https://<name>.streamlit.app` 链接

**app.py 已支持从 `st.secrets` 读这三个 key**（本地仍读 `.env`）。

### 注意事项

- 免费版 **闲置一段时间会休眠**，下次打开要等十几秒、点一下“唤醒”；
- key 只放在平台的 Secrets 里，**不要写进 repo**；
- 公开链接 = 谁都能用你的 key → 先小范围，给链接前最好加个密码/限流；
- `requirements.txt` 已写好（streamlit / requests / beautifulsoup4 / pypdf）。

---

## 二、自己的云服务器（国内访问更稳）

1. 学生机（阿里云/腾讯云等）装 Python 3.12
2. 上传 `campus-qa` 目录（不含 `.venv`、`.env`）
3. 在服务器上：

```bash
pip install -r requirements.txt
# 写 .env（或 export DEEPSEEK_API_KEY=...）
streamlit run app.py --server.port 8501 --server.address 0.0.0.0 --server.headless true
```

4. 云控制台 **安全组/防火墙** 放行 8501 端口
5. 手机浏览器访问 `http://服务器IP:8501`

或者用 Docker（`Dockerfile` 已给）：

```bash
docker build -t campus-qa .
docker run -d --name campus-qa -p 8501:8501 --env-file .env campus-qa
```

- 用域名 + HTTPS 需要域名和 **ICP 备案**；
- 走 HTTPS 时用 nginx / caddy 反代到 8501。

---

## 三、看起来像 App（PWA）

部署成网页后：

```
iPhone（Safari）→ 分享 → 添加到主屏幕
Android（Chrome）→ 菜单 → 添加到主屏幕
```

桌面会出现图标、全屏打开 —— **不用过应用商店**。

---

## 四、真要“App”

- **Android APK**：用 Capacitor 或 React Native 的 WebView 包一层 URL → 需要**签名证书**；
- **iOS**：需要 Apple 开发者账号（$99/年）；
- **微信小程序**：要注册小程序 + 备案 + HTTPS 域名，`web-view` 还有限制；
- **成本/时间都不低**，学生项目不推荐作为第一步。

---

## 五、上线前的待办

- [ ] 加访问控制（密码 / 账号白名单），或至少限流
- [ ] 防滥用：单次问题限 token、限制并发；否则 key 会被刷爆
- [ ] 记录用量与成本
- [ ] 免责声明：回答仅供参考，以学校官方最新发布为准
- [ ] 数据只来自学校公开信息，不含个人信息
