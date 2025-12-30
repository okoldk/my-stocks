# 部署指南

本文档指导您如何将项目部署到 GitHub 并配置自动化数据抓取。

## 📋 前置条件

- [x] GitHub 账号
- [x] Supabase 项目已创建并有数据
- [x] 本地代码已准备好

---

## 🚀 第一步：创建 GitHub 仓库

1. 登录 [GitHub](https://github.com)
2. 点击右上角 **+** → **New repository**
3. 填写仓库信息：
   - Repository name: `my-stocks`（或其他名称）
   - **选择 Public**（公开仓库可以免费使用更多 Actions额度，建议选择 Public。如果是 Private，请确保你有足够的 Actions 分钟数）
   - 不要勾选 "Add a README file"
4. 点击 **Create repository**

---

## 🔐 第二步：配置 GitHub Secrets（保护敏感信息）

这是**最重要的安全步骤**！你的 Supabase 密钥将被安全存储在 GitHub Secrets 中，不会出现在代码里。

1. 进入你的 GitHub 仓库页面
2. 点击 **Settings** → **Secrets and variables** → **Actions**
3. 点击 **New repository secret**
4. 添加以下三个 Secret：

| Name | Description | Value（从 Supabase Settings -> API 获取） |
|------|-------------|--------------------------|
| `SUPABASE_URL` | 项目链接 | 你的项目 URL，如 `https://xxxxx.supabase.co` |
| `SUPABASE_KEY` | **后端专用** | **service_role key** (用于后端脚本写入数据，拥有最高权限，**绝对不要**暴露给前端) |
| `SUPABASE_ANON_KEY` | **前端专用** | **anon key** (用于前端网页读取数据) |

> ⚠️ **注意**：
> - 后端脚本 (`daily_fetch.yml`) 使用 `SUPABASE_KEY` (Service Role)。
> - 前端构建 (`deploy_web.yml`) 使用 `SUPABASE_ANON_KEY` (Anon)。

---

## 📤 第三步：推送代码到 GitHub

在项目根目录打开终端，执行以下命令：

```bash
# 初始化 git 仓库（如果还没有）
git init

# 添加所有文件
git add .

# 提交
git commit -m "Initial commit"

# 添加远程仓库（替换为你的仓库地址）
git remote add origin https://github.com/你的用户名/my-stocks.git

# 推送到 GitHub
git push -u origin main
```

---

## ✅ 第四步：部署前端到 Vercel

1. 登录 [Vercel](https://vercel.com)
2. 点击 **Add New...** → **Project**
3. 在 **Import Git Repository** 中选择你的 `my-stocks` 仓库
4. 在配置页面：
   - **Framework Preset**: 选择 `Vite`
   - **Root Directory**: 点击 Edit，选择 `frontend` 目录
5. **Environment Variables** (环境变量)：
   - 展开环境变量设置，添加以下变量：

| Name | Value |
|------|-------|
| `VITE_SUPABASE_URL` | 你的 Supabase URL |
| `VITE_SUPABASE_ANON_KEY` | 你的 Supabase **anon key** |

6. 点击 **Deploy**
7. 部署完成后，Vercel 会分配一个域名（如 `my-stocks.vercel.app`），这就是你的访问地址。

---

## ✅ 第五步：验证数据抓取（部署后端）

1. 进入 GitHub 仓库 → **Actions** 标签页
2. 你应该能看到 "Daily Stock Data Fetch" 工作流
3. 点击 **Run workflow** 手动触发一次测试
4. 等待运行完成，查看是否有错误

### 定时运行说明

后端工作流配置为：
- **运行时间**：每周一到周五，北京时间 18:00（UTC 10:00）
- **触发条件**：A股收盘后约 3 小时运行

---

## 📁 文件结构说明

```
my-stocks/
├── .github/
│   └── workflows/
│       └── daily_fetch.yml    # 后端：每日数据抓取
├── backend/
│   ├── main_fetcher.py        # 数据抓取主脚本
│   ├── db_client.py           # 数据库连接
│   └── requirements.txt       # Python 依赖
├── frontend/
│   └── ...                    # Vue 前端代码
├── .env                       # 本地环境变量（被 .gitignore 忽略）
└── .gitignore                 # Git 忽略文件配置
```

---

## ❓ 常见问题

### Q: Actions 运行失败，显示找不到 SUPABASE_URL？
A: 请确保在 GitHub Secrets 中正确配置了 `SUPABASE_URL`、`SUPABASE_KEY` 和 `SUPABASE_ANON_KEY`。

### Q: 数据没有更新？
A: 检查 Actions "Daily Stock Data Fetch" 的运行日志，看是否有报错。可能是数据源暂时不可用。

### Q: 页面显示空白或 404？
A: 检查 Vercel 部署日志。确认 Root Directory 设置为 `frontend`，且环境变量配置正确。

### Q: 如何修改定时运行时间？
A: 编辑 `.github/workflows/daily_fetch.yml` 中的 `cron` 表达式。

